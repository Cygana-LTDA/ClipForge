using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using static ClipForge.Api.Services.VisualAssets.VisualAssetValidation;

namespace ClipForge.Api.Services.VisualAssets;

public sealed class VisualAssetService(IDbContextFactory<AppDbContext> dbFactory, VisualAssetStorage storage,
    VisualAssetProviderService providers, TimeProvider clock)
{
    public Task<VisualAssetState> GetAsync(Guid id, CancellationToken ct) =>
        ReadSnapshotAsync(async (db, token) =>
        {
            var project = await FindProjectAsync(db, id, token);
            var library = await db.Set<VisualAsset>().AsNoTracking().Where(row => row.ProductionProjectId == id).ToListAsync(token);
            var scenes = await GetScenesAsync(db, project, token);
            var operations = await db.Set<VisualAssetOperation>().AsNoTracking().Where(row => row.ProductionProjectId == id).ToListAsync(token);
            return new VisualAssetState(id, scenes.RevisionId, scenes.Items,
                library.OrderByDescending(row => row.CreatedAt).ThenBy(row => row.Id).Select(View).ToArray(),
                providers.ListProviders(), new VisualAssetCapabilities(scenes.RevisionId is not null, project.Status == "active"),
                scenes.Blocker is null ? [] : [scenes.Blocker],
                operations.OrderBy(row => row.CreatedAt).ThenBy(row => row.IdempotencyKey).Select(row => new VisualAssetAudit(
                    row.Action, row.AssetId, row.SelectionId, row.RequestId, row.AgentRunId, row.Skill, row.SkillVersion, row.CreatedAt)).ToArray());
        }, ct);

    public Task<VisualAssetCredits> GetCreditsAsync(Guid id, CancellationToken ct) =>
        ReadSnapshotAsync(async (db, token) =>
        {
            var project = await FindProjectAsync(db, id, token);
            var scenes = await GetScenesAsync(db, project, token);
            var sceneGroups = scenes.Items.Where(scene => scene.Selection?.AssetId is not null)
                .GroupBy(scene => scene.Selection!.AssetId!.Value).ToDictionary(group => group.Key, group => group.Select(scene => scene.Id).ToArray());
            var creditIds = sceneGroups.Keys.ToArray();
            var assets = await db.Set<VisualAsset>().AsNoTracking().Where(row => creditIds.Contains(row.Id) && row.ProductionProjectId == id)
                .OrderBy(row => row.Title).ThenBy(row => row.Id).ToListAsync(token);
            return new VisualAssetCredits(id, scenes.RevisionId, assets.Select(asset => new VisualAssetCredit(asset.Id, asset.Title,
                asset.Provider, asset.Creator, asset.SourceUrl, asset.License, asset.LicenseUrl, asset.AccessedAt, asset.Sha256,
                asset.Authorization, asset.Restrictions, ReadFlags(asset), sceneGroups[asset.Id])).ToArray());
        }, ct);

    public async Task<VisualAssetSearchResult> SearchAsync(Guid id, VisualAssetSearchQuery input, CancellationToken ct)
    {
        await CheckActiveAsync(id, ct);
        return await providers.SearchAsync(input, ct);
    }

    public async Task<VisualAssetContent> GetContentAsync(Guid id, Guid assetId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var asset = await FindAssetAsync(db, id, assetId, ct);
        var path = RequireStored(asset);
        return new VisualAssetContent(path, VisualAssetStorage.ContentType(asset.Extension));
    }

    public async Task<VisualAssetMutation> ImportLocalAsync(Guid id, LocalVisualAssetInput input, Stream file, string key, CancellationToken ct)
    {
        RequireKey(key);
        ValidateLocal(input, clock.GetUtcNow());
        await CheckActiveAsync(id, ct);
        using var staged = await storage.StageAsync(file, ct);
        var fingerprint = Fingerprint(new { version = 1, id, action = "import_local_asset", staged.Sha256,
            input.Title, input.Creator, input.SourceUrl, input.License, input.LicenseUrl, input.AccessedAt,
            input.Authorization, input.Restrictions, input.ReviewFlags });
        return await SaveAssetAsync(id, key, fingerprint, "import_local_asset", staged,
            new AssetProvenance(input.Title!, Local, input.Creator!, input.SourceUrl, input.License!, input.LicenseUrl,
                input.AccessedAt, input.Authorization!, input.Restrictions, input.ReviewFlags ?? []), input.Actor, ct);
    }

    public async Task<VisualAssetMutation> DownloadAsync(Guid id, DownloadVisualAssetInput input, string key, CancellationToken ct)
    {
        RequireKey(key);
        ConfirmAcquisition(input.Authorized, input.Authorization, input.Actor, input.Restrictions, input.ReviewFlags);
        var provider = VisualAssetProviderService.ValidateProvider(input.Provider);
        if (string.IsNullOrWhiteSpace(input.ResultId) || input.ResultId.Length > 100)
            throw Error(400, "invalid_asset_result", "Informe o ID do resultado do provedor.");

        var fingerprint = Fingerprint(new { version = 1, id, action = "download_asset", provider, input.ResultId,
            input.Authorization, input.Restrictions, input.ReviewFlags });
        await using (var db = await dbFactory.CreateDbContextAsync(ct))
        {
            if (await ReceiptAsync(db, key, fingerprint, ct) is { } receipt)
                return new VisualAssetMutation(View(await FindAssetAsync(db, id, receipt.AssetId!.Value, ct)), true);
            EnsureActive(await FindProjectAsync(db, id, ct));
        }
        var candidate = await providers.FindCandidateAsync(provider, input.ResultId, ct);
        using var staged = await providers.DownloadAsync(candidate, storage.StageAsync, ct);
        if (staged.Media.Kind != candidate.Item.Kind)
            throw Error(502, "asset_provider_content_changed", "O arquivo retornado pelo provedor tem tipo diferente do resultado pesquisado.");

        var item = candidate.Item;
        return await SaveAssetAsync(id, key, fingerprint, "download_asset", staged,
            new AssetProvenance(item.Title, provider, item.Creator, item.SourceUrl, item.License, item.LicenseUrl,
                DateOnly.FromDateTime(clock.GetUtcNow().UtcDateTime), input.Authorization!, input.Restrictions, input.ReviewFlags ?? []),
            input.Actor, ct);
    }

    public async Task<VisualSelectionMutation> SelectAsync(Guid id, Guid sceneId, SelectVisualAssetInput input, string key,
        CancellationToken ct)
    {
        RequireKey(key);
        ProductionProjectService.ValidateActor(input.Actor);
        ProductionProjectService.ValidateConfirmation(input.Confirmed, input.Reason);
        if (input.Actor?.IsAgent == true)
            throw Error(403, "human_review_required", "Uma pessoa deve confirmar os assets da cena.");
        if (input.ExpectedScriptRevisionId == Guid.Empty || input.ExpectedSelectionId == Guid.Empty || input.AssetId == Guid.Empty)
            throw Error(400, "invalid_scene_selection", "Confira os IDs da revisão de roteiro, da seleção esperada e do asset.");

        var fingerprint = Fingerprint(new { version = 1, id, sceneId, action = "select_scene_asset", input.ExpectedScriptRevisionId,
            input.ExpectedSelectionId, input.AssetId, input.Reason });
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        // The source revision and current selection must remain fixed across authorization and insertion.
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        if (await ReceiptAsync(db, key, fingerprint, ct) is { } receipt)
        {
            var prior = await db.Set<VisualSceneSelection>().AsNoTracking().SingleAsync(row => row.Id == receipt.SelectionId, ct);
            return new VisualSelectionMutation(View(prior), true);
        }

        var script = await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, id, input.ExpectedScriptRevisionId, ct);
        if (!script.Document.Sections.SelectMany(section => section.Paragraphs).Any(paragraph => paragraph.Id == sceneId))
            throw Error(404, "scene_not_found", "A cena não pertence à revisão de roteiro informada.");
        var previous = await db.Set<VisualSceneSelection>().AsNoTracking()
            .Where(row => row.ScriptRevisionId == script.Id && row.SceneId == sceneId)
            .OrderByDescending(row => row.Number).FirstOrDefaultAsync(ct);
        if (previous?.Id != input.ExpectedSelectionId)
            throw Error(409, "stale_scene_selection", "A seleção da cena mudou. Releia a cena e confirme novamente.");
        if (previous?.AssetId == input.AssetId)
            throw Error(409, "unchanged_scene_selection", "A cena já possui essa seleção.");

        if (input.AssetId is { } assetId)
        {
            var asset = await FindAssetAsync(db, id, assetId, ct);
            RequireStored(asset);
            if (ReadFlags(asset).Count > 0 && string.IsNullOrWhiteSpace(input.Reason))
                throw Error(400, "asset_review_reason_required", "Registre como revisou os alertas marcados para este asset.");
        }

        var now = clock.GetUtcNow();
        var selection = new VisualSceneSelection
        {
            Id = Guid.NewGuid(), ScriptRevisionId = script.Id, SceneId = sceneId, AssetId = input.AssetId,
            Number = (previous?.Number ?? 0) + 1, SelectedAt = now, Reason = input.Reason,
        };
        db.Set<VisualSceneSelection>().Add(selection);
        AddReceipt(db, key, fingerprint, id, input.AssetId is null ? "clear_scene_asset" : "select_scene_asset",
            now, input.Actor, input.AssetId, selection.Id);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return new VisualSelectionMutation(View(selection), false);
    }

    private async Task<VisualAssetMutation> SaveAssetAsync(Guid id, string key, string fingerprint, string action, StagedVisualAsset staged,
        AssetProvenance provenance, ProductionActor? actor, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: false);
        await db.Database.UseTransactionAsync(transaction, ct);
        if (await ReceiptAsync(db, key, fingerprint, ct) is { } receipt)
            return new VisualAssetMutation(View(await FindAssetAsync(db, id, receipt.AssetId!.Value, ct)), true);
        EnsureActive(await FindProjectAsync(db, id, ct));
        await storage.PublishAsync(staged, ct);
        var now = clock.GetUtcNow();
        var asset = new VisualAsset
        {
            Id = Guid.NewGuid(), ProductionProjectId = id, Kind = staged.Media.Kind, Title = provenance.Title,
            Provider = provenance.Provider, Creator = provenance.Creator, SourceUrl = provenance.SourceUrl,
            License = provenance.License, LicenseUrl = provenance.LicenseUrl, AccessedAt = provenance.AccessedAt,
            Authorization = provenance.Authorization, Restrictions = provenance.Restrictions,
            ReviewFlagsJson = JsonSerializer.Serialize(provenance.Flags, ProductionJson.Options), Sha256 = staged.Sha256,
            Extension = staged.Media.Extension, ByteLength = staged.ByteLength, Width = staged.Media.Width, Height = staged.Media.Height,
            DurationSeconds = staged.Media.DurationSeconds, CreatedAt = now,
        };
        db.Set<VisualAsset>().Add(asset);
        AddReceipt(db, key, fingerprint, id, action, now, actor, asset.Id, null);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return new VisualAssetMutation(View(asset), false);
    }

    private async Task CheckActiveAsync(Guid id, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        EnsureActive(await FindProjectAsync(db, id, ct));
    }

    private static async Task<SceneSet> GetScenesAsync(AppDbContext db, ProductionProject project, CancellationToken ct)
    {
        if (project.Status != "active")
            return new SceneSet(null, [], "A produção está cancelada.");
        var scriptId = await db.Set<EnglishScriptRevision>().AsNoTracking().Where(row => row.ProductionProjectId == project.Id)
            .OrderByDescending(row => row.Number).Select(row => (Guid?)row.Id).FirstOrDefaultAsync(ct);
        if (scriptId is null)
            return new SceneSet(null, [], "A curadoria de cenas exige o roteiro atual aprovado.");

        EnglishScriptRevisionDetail script;
        try { script = await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, project.Id, scriptId.Value, ct); }
        catch (ProductionRequestException exception) when (exception.StatusCode == 409)
        {
            return new SceneSet(null, [], exception.Message);
        }
        var rows = await db.Set<VisualSceneSelection>().AsNoTracking().Where(selection => selection.ScriptRevisionId == script.Id)
            .ToListAsync(ct);
        var latest = rows.GroupBy(selection => selection.SceneId)
            .ToDictionary(group => group.Key, group => group.MaxBy(selection => selection.Number)!);
        var scenes = script.Document.Sections.SelectMany(section => section.Paragraphs.Select(paragraph =>
            new VisualScene(paragraph.Id, section.Id, section.Title, paragraph.Text, Keywords(section.Title, paragraph.Text),
                latest.TryGetValue(paragraph.Id, out var selection) ? View(selection) : null))).ToArray();
        return new SceneSet(script.Id, scenes, null);
    }

    private string RequireStored(VisualAsset asset)
    {
        var path = storage.PathFor(asset.Sha256, asset.Extension);
        var file = new FileInfo(path);
        if (!file.Exists || file.Length != asset.ByteLength)
            throw Error(409, "visual_blob_unavailable", "O arquivo local do asset está ausente ou alterado. Restaure-o ou escolha outro asset.");
        return path;
    }

    private static async Task<ProductionProject> FindProjectAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        await db.ProductionProjects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == id, ct)
        ?? throw Error(404, "project_not_found", "Produção narrativa não encontrada.");

    private static async Task<VisualAsset> FindAssetAsync(AppDbContext db, Guid id, Guid assetId, CancellationToken ct) =>
        await db.Set<VisualAsset>().AsNoTracking().SingleOrDefaultAsync(row => row.ProductionProjectId == id && row.Id == assetId, ct)
        ?? throw Error(404, "visual_asset_not_found", "Asset não encontrado nesta produção.");

    private static void EnsureActive(ProductionProject project)
    {
        if (project.Status != "active")
            throw Error(409, "project_cancelled", "A produção está cancelada.");
    }

    private static async Task<VisualAssetOperation?> ReceiptAsync(AppDbContext db, string key, string fingerprint, CancellationToken ct)
    {
        var receipt = await db.Set<VisualAssetOperation>().AsNoTracking().SingleOrDefaultAsync(row => row.IdempotencyKey == key, ct);
        if (receipt is not null && receipt.Fingerprint != fingerprint)
            throw Error(409, "idempotency_conflict", "A chave já foi usada para outra intenção.");
        return receipt;
    }

    private static void AddReceipt(AppDbContext db, string key, string fingerprint, Guid id, string action, DateTimeOffset now,
        ProductionActor? actor, Guid? assetId, Guid? selectionId) => db.Set<VisualAssetOperation>().Add(new VisualAssetOperation
        {
            IdempotencyKey = key, Fingerprint = fingerprint, ProductionProjectId = id, AssetId = assetId, SelectionId = selectionId,
            Action = action, RequestId = actor?.RequestId ?? key, AgentRunId = actor?.AgentRunId, Skill = actor?.Skill,
            SkillVersion = actor?.SkillVersion, CreatedAt = now,
        });

    private async Task<T> ReadSnapshotAsync<T>(Func<AppDbContext, CancellationToken, Task<T>> read, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        await db.Database.OpenConnectionAsync(ct);
        await using var transaction = ((SqliteConnection)db.Database.GetDbConnection()).BeginTransaction(deferred: true);
        await db.Database.UseTransactionAsync(transaction, ct);
        return await read(db, ct);
    }

    private static IReadOnlyList<string> ReadFlags(VisualAsset row) =>
        JsonSerializer.Deserialize<string[]>(row.ReviewFlagsJson, ProductionJson.Options) ?? [];

    private static VisualAssetView View(VisualAsset row) => new(row.Id, row.Kind, row.Title, row.Provider, row.Creator,
        row.SourceUrl, row.License, row.LicenseUrl, row.AccessedAt, row.Authorization, row.Sha256, row.Width, row.Height,
        row.DurationSeconds, Orientation(row.Width, row.Height), row.Restrictions, ReadFlags(row), row.CreatedAt);

    private static VisualSceneSelectionView View(VisualSceneSelection row) =>
        new(row.Id, row.AssetId, row.SelectedAt, row.Reason);

    private sealed record SceneSet(Guid? RevisionId, IReadOnlyList<VisualScene> Items, string? Blocker);
    private sealed record AssetProvenance(string Title, string Provider, string Creator, string? SourceUrl, string License,
        string? LicenseUrl, DateOnly AccessedAt, string Authorization, string? Restrictions, IReadOnlyList<string> Flags);
}
