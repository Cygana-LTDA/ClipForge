using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Timeline;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Timeline;

public sealed partial class TimelineService
{
    private static IQueryable<NarrationRevision> Narrations(AppDbContext db, Guid id) => db.Set<NarrationRevision>().AsNoTracking()
        .Where(row => row.ProductionProjectId == id).Include(row => row.Review).Include(row => row.Segments);

    private static async Task<NarrationRevision> CurrentNarrationAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        await RequireActiveProjectAsync(db, id, ct);
        var narration = await Narrations(db, id).OrderByDescending(row => row.Number).FirstOrDefaultAsync(ct);
        if (narration?.Review?.Decision != Approved)
            throw Conflict("approved_narration_required", "Aprove a narração atual antes de montar a timeline.");
        await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, id, narration.ScriptRevisionId, ct);
        return narration;
    }

    private static async Task RequireActiveProjectAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        var state = await db.ProductionProjects.AsNoTracking().Where(row => row.Id == id).Select(row => row.Status).SingleOrDefaultAsync(ct);
        if (state is null)
            throw NotFound("project_not_found", "Produção narrativa não encontrada.");
        if (state != "active")
            throw Conflict("project_cancelled", "A produção está cancelada.");
    }

    private static async Task<Dictionary<Guid, VisualSceneSelection>> CurrentVisualSelectionsAsync(AppDbContext db,
        Guid scriptRevisionId, CancellationToken ct) =>
        (await db.Set<VisualSceneSelection>().AsNoTracking().Where(row => row.ScriptRevisionId == scriptRevisionId).ToListAsync(ct))
            .GroupBy(row => row.SceneId).ToDictionary(group => group.Key, group => group.MaxBy(row => row.Number)!);

    private static void RequireCurrentVisuals(TimelineDocument document, Dictionary<Guid, VisualSceneSelection> selections)
    {
        if (document.Scenes.Any(scene => !selections.TryGetValue(scene.ParagraphId, out var selection)
            || selection.Id != scene.VisualSelectionId || selection.AssetId != scene.VisualAssetId))
            throw Conflict("stale_visual_selection", "A seleção visual de uma cena mudou. Atualize a timeline com as seleções atuais.");
    }

    private async Task<TimelineTemplate> TemplateAsync(AppDbContext db, Guid id, NarrationRevision narration, CancellationToken ct)
    {
        var selections = await CurrentVisualSelectionsAsync(db, narration.ScriptRevisionId, ct);
        var segments = narration.Segments.OrderBy(row => row.Number).ToArray();
        var missing = segments.Where(row => !selections.TryGetValue(row.ParagraphId, out var selection) || selection.AssetId is null)
            .Select(row => row.Number).ToArray();
        if (missing.Length > 0)
            throw Conflict("visual_selections_required", $"Selecione um asset visual para as cenas {string.Join(", ", missing)}.");

        var scenes = new TimelineScene[segments.Length];
        for (var i = 0; i < segments.Length; i++)
        {
            var paragraphId = segments[i].ParagraphId;
            var selection = selections[paragraphId];
            scenes[i] = new TimelineScene(paragraphId, selection.Id, selection.AssetId!.Value, "none", 0, null, [], "cut", 0);
        }
        var document = new TimelineDocument(TimelineDocument.ContractName, TimelineDocument.CurrentVersion, narration.Id, scenes);
        var sources = await ResolveSourcesAsync(db, id, narration, document, ct);
        return new TimelineTemplate(document, SceneSpans(sources));
    }

    private static async Task<TimelineMusicAsset?> ReadMusicAsync(AppDbContext db, Guid id, TimelineDocument document, CancellationToken ct)
    {
        if (document.Music is not { } music)
            return null;
        return await db.Set<TimelineMusicAsset>().AsNoTracking().SingleOrDefaultAsync(row => row.Id == music.AssetId && row.ProductionProjectId == id, ct)
            ?? throw Conflict("licensed_music_required", "A música precisa ter sido importada com a licença para esta produção.");
    }

    private static async Task<SceneSource[]> ResolveSourcesAsync(AppDbContext db, Guid id, NarrationRevision narration,
        TimelineDocument document, CancellationToken ct)
    {
        if (TimelineValidation.Validate(document) is { } error)
            throw BadRequest("invalid_timeline_document", error);
        // Every path to a video goes through here: saving, rendering and reading the approved output for publication.
        await NarrationTests.RefuseAsync(db, document.NarrationRevisionId, ct);
        var segments = narration.Segments.OrderBy(row => row.Number).ToArray();
        // The reviewed narration fixes scene order, text, and duration. Timeline edits can refine the visual composition.
        if (document.NarrationRevisionId != narration.Id || !document.Scenes.Select(row => row.ParagraphId).SequenceEqual(segments.Select(row => row.ParagraphId)))
            throw Conflict("timeline_narration_mismatch", "Use todas as cenas da revisão aprovada, na ordem da narração.");
        var assetIds = document.Scenes.Select(row => row.VisualAssetId).Distinct().ToArray();
        var assets = await db.Set<VisualAsset>().AsNoTracking().Where(row => row.ProductionProjectId == id && assetIds.Contains(row.Id))
            .ToDictionaryAsync(row => row.Id, ct);
        var selectionIds = document.Scenes.Select(row => row.VisualSelectionId).Distinct().ToArray();
        var selections = await db.Set<VisualSceneSelection>().AsNoTracking()
            .Where(row => row.ScriptRevisionId == narration.ScriptRevisionId && selectionIds.Contains(row.Id)).ToDictionaryAsync(row => row.Id, ct);

        var result = new SceneSource[segments.Length];
        var start = 0;
        for (var i = 0; i < segments.Length; i++)
        {
            var settings = document.Scenes[i];
            var segment = segments[i];
            if (!assets.TryGetValue(settings.VisualAssetId, out var asset) || !selections.TryGetValue(settings.VisualSelectionId, out var selection)
                || selection.SceneId != settings.ParagraphId || selection.AssetId != asset.Id)
                throw Conflict("visual_selection_mismatch", $"A cena {i + 1} precisa de uma seleção confirmada para este roteiro.");
            int frames;
            try { frames = TimelineValidation.SceneFrames(segment.Frames, segment.PauseAfterMilliseconds); }
            catch (ArgumentOutOfRangeException) { throw Conflict("narration_timing_unsupported", $"A duração da cena {i + 1} excede os limites da timeline."); }
            if (segment.SampleRate != TimelineDocument.NarrationSampleRate || frames > TimelineDocument.MaximumSceneFrames)
                throw Conflict("narration_timing_unsupported", $"A duração ou frequência da cena {i + 1} está fora dos limites da timeline.");
            if (settings.Keyframes.Any(key => key.Frame >= frames) || settings.TransitionFrames * 2 >= frames && settings.TransitionFrames > 0)
                throw BadRequest("invalid_timeline_scene", $"Os keyframes ou a transição da cena {i + 1} excedem sua duração.");
            if (asset.Kind == "image" && settings.SourceInMilliseconds != 0 || asset.Kind == "video"
                && (settings.ImageMotion != "none" || asset.DurationSeconds is not { } duration
                    || settings.SourceInMilliseconds / 1000d + 1d / TimelineDocument.FramesPerSecond > duration))
                throw BadRequest("invalid_timeline_source", $"Use movimento em imagens e um trim com ao menos um frame disponível no vídeo da cena {i + 1}.");
            result[i] = new SceneSource(settings, asset, segment, start, frames);
            start = checked(start + frames);
        }
        if (start > TimelineDocument.FramesPerSecond * 60 * 60 * 8)
            throw BadRequest("timeline_too_long", "A timeline não pode exceder 8 horas.");
        return result;
    }

    private async Task<SceneSource[]> ResolveRevisionAsync(AppDbContext db, TimelineRevision revision, TimelineDocument document,
        CancellationToken ct)
    {
        var narration = await Narrations(db, revision.ProductionProjectId).SingleAsync(row => row.Id == revision.NarrationRevisionId, ct);
        return await ResolveSourcesAsync(db, revision.ProductionProjectId, narration, document, ct);
    }

    private static TimelineSceneSpan[] SceneSpans(IEnumerable<SceneSource> sources) => sources.Select(source =>
        new TimelineSceneSpan(source.Segment.ParagraphId, source.StartFrame, source.FrameCount,
            source.Segment.Text, source.Asset.Title, source.Asset.Kind, TimelineValidation.SceneFrames(source.Segment.Frames, 0))).ToArray();

    private static TimelineDocument ReadDocument(TimelineRevision revision) =>
        JsonSerializer.Deserialize<TimelineDocument>(revision.DocumentJson, ProductionJson.Options)
        ?? throw new InvalidOperationException("Documento da timeline armazenado inválido.");

    private NarrativeRenderRequest PrepareRenderRequest(TimelineRevision revision, string mode, IEnumerable<SceneSource> sources,
        TimelineDocument document, TimelineMusicAsset? music)
    {
        var scenes = sources.Select(source => new TimelineRenderScene(source.Settings,
            new TimelineRenderInput(RequireLocalFile(visualAssetStorage.PathFor(source.Asset.Sha256, source.Asset.Extension)), source.Asset.Sha256),
            source.Asset.Kind, new TimelineRenderInput(RequireLocalFile(NarrationPath(source.Segment.AudioSha256)), source.Segment.AudioSha256),
            source.FrameCount, source.Segment.Frames, source.Segment.PauseAfterMilliseconds, source.Segment.Text)).ToArray();
        var musicInput = music is null ? null : new TimelineRenderMusic(
            new TimelineRenderInput(RequireLocalFile(MusicPath(music.Sha256)), music.Sha256), document.Music!.Volume);
        return new NarrativeRenderRequest(revision.Id, revision.DocumentSha256, mode, scenes, musicInput);
    }

    private string NarrationPath(string checksum) =>
        paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "audio", checksum + ".wav"));

    private static string RequireLocalFile(string path) => File.Exists(path) ? path
        : throw Conflict("timeline_media_missing", "Uma mídia fixada pela timeline está ausente do armazenamento local.");

    private sealed record SceneSource(TimelineScene Settings, VisualAsset Asset, NarrationSegment Segment, int StartFrame, int FrameCount);

    // Historical timeline revisions still resolve and verify their original soundtrack.
    private string MusicPath(string hash)
    {
        if (hash.Length != 64 || hash.Any(value => !char.IsAsciiHexDigitLower(value)))
            throw new InvalidOperationException("Hash de música inválido.");
        return paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "timeline", "music", hash + ".wav"));
    }
}
