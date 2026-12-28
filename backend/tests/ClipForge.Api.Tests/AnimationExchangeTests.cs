using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using ClipForge.Core.Transcripts;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>
/// The GPT/Claude exchange (F6): <c>clipforge.animation-package</c> export and <c>clipforge.animation-import</c>
/// preview/apply against the sandbox store, with the narration source served from memory.
/// </summary>
public sealed class AnimationExchangeTests
{
    private static readonly Guid NarrationId = Guid.Parse("c2000000-0000-4000-8000-000000000001");
    private static readonly Guid TranscriptId = Guid.Parse("d2000000-0000-4000-8000-000000000001");
    private static readonly string TranscriptHash = new('c', 64);

    [Fact]
    public async Task The_package_carries_the_basis_the_brand_guide_the_catalog_and_the_instructions()
    {
        using var sandbox = new AnimationSandbox();
        var project = await sandbox.Store.CreateAsync("Oceano", default);
        var bytes = await Exchange(sandbox).ExportPackageAsync(project.Id, new("pt-BR", Brief: "Se o oceano tivesse som"), default);
        var package = JsonNode.Parse(bytes)!.AsObject();

        Assert.Equal(("clipforge.animation-package", 1, "pt-BR"),
            (package["contract"]!.GetValue<string>(), package["version"]!.GetValue<int>(), package["language"]!.GetValue<string>()));
        var basis = package["basis"]!.AsObject();
        Assert.Equal(project.Id.ToString("D"), basis["projectId"]!.GetValue<string>());
        Assert.Null(basis["expectedCurrentRevisionId"]);
        Assert.Equal(sandbox.Tools.GetManifest().Sha256, basis["manifestSha256"]!.GetValue<string>());
        Assert.Equal("pixel", basis["brand"]!.GetValue<string>());
        Assert.Null(basis["narration"]);
        Assert.Equal("Se o oceano tivesse som", package["brief"]!.GetValue<string>());
        Assert.Equal("pixel", package["brand"]!["guide"]!["brand"]!.GetValue<string>());
        Assert.Equal("#BE1622", package["brand"]!["colors"]!["accent"]!.GetValue<string>());
        Assert.Equal("basic.title-card", package["catalog"]!["templates"]![0]!["id"]!.GetValue<string>());
        Assert.Equal(5400, package["format"]!["maxDurationFrames"]!.GetValue<int>());
        Assert.Equal((1920, 36_000), (package["format"]!["horizontal"]!["width"]!.GetValue<int>(), package["format"]!["horizontal"]!["maxDurationFrames"]!.GetValue<int>()));
        Assert.Null(package["narration"]);
        Assert.Null(package["currentRevision"]);
        Assert.Contains("Responda", package["instructions"]![0]!.GetValue<string>());
        Assert.Contains(package["instructions"]!.AsArray(), line => line!.GetValue<string>().Contains("não declare audio.narration"));

        // Deterministic: the same state and request give the same bytes; English instructions on request.
        Assert.Equal(bytes, await Exchange(sandbox).ExportPackageAsync(project.Id, new("pt-BR", Brief: "Se o oceano tivesse som"), default));
        var english = JsonNode.Parse(await Exchange(sandbox).ExportPackageAsync(project.Id, new("en"), default))!;
        Assert.StartsWith("Answer", english["instructions"]![0]!.GetValue<string>());
        await Assert.ThrowsAsync<ArgumentException>(() => Exchange(sandbox).ExportPackageAsync(project.Id, new("es"), default));
        await Assert.ThrowsAsync<AnimationPackageRefusedException>(() => Exchange(sandbox).ExportPackageAsync(project.Id, new("en", Brand: "ghost"), default));
    }

    [Fact]
    public async Task A_narrated_package_carries_the_transcript_words_by_index_and_refuses_an_untranscribed_narration()
    {
        using var sandbox = new AnimationSandbox();
        AddNarration(sandbox);
        var project = await sandbox.Store.CreateAsync("Narrada", default);
        var package = JsonNode.Parse(await Exchange(sandbox).ExportPackageAsync(project.Id, new("pt-BR", NarrationRevisionId: NarrationId), default))!;

        var narration = package["narration"]!;
        Assert.Equal(TranscriptId.ToString("D"), narration["transcriptRevisionId"]!.GetValue<string>());
        Assert.Equal(6, narration["words"]!.AsArray().Count);
        Assert.Equal((3, "conta"), (narration["words"]![3]!["index"]!.GetValue<int>(), narration["words"]![3]!["text"]!.GetValue<string>()));
        Assert.Equal(TranscriptHash, package["basis"]!["narration"]!["transcriptContentHash"]!.GetValue<string>());

        var mismatch = await Assert.ThrowsAsync<AnimationPackageRefusedException>(() => Exchange(sandbox).ExportPackageAsync(project.Id,
            new("pt-BR", NarrationRevisionId: NarrationId, TranscriptRevisionId: Guid.NewGuid()), default));
        Assert.Equal("animation.package_transcript_mismatch", mismatch.Code);
        var untranscribed = Guid.NewGuid();
        sandbox.Narrations.Narrations[untranscribed] = new(new(untranscribed, null, 3), new(Path.Combine(sandbox.Folder, "n.wav"), new string('a', 64), 3));
        var missing = await Assert.ThrowsAsync<AnimationPackageRefusedException>(() =>
            Exchange(sandbox).ExportPackageAsync(project.Id, new("pt-BR", NarrationRevisionId: untranscribed), default));
        Assert.Equal("animation.package_transcript_missing", missing.Code);
        var unknown = await Assert.ThrowsAsync<AnimationPackageRefusedException>(() =>
            Exchange(sandbox).ExportPackageAsync(project.Id, new("pt-BR", NarrationRevisionId: Guid.NewGuid()), default));
        Assert.Equal("animation.package_narration_not_found", unknown.Code);
    }

    [Fact]
    public async Task Export_then_import_creates_one_immutable_revision_and_the_same_file_replays_it()
    {
        using var sandbox = new AnimationSandbox();
        AddNarration(sandbox);
        var exchange = Exchange(sandbox);
        var project = await sandbox.Store.CreateAsync("Ida e volta", default);
        var package = JsonNode.Parse(await exchange.ExportPackageAsync(project.Id, new("pt-BR", NarrationRevisionId: NarrationId), default))!;
        var document = NarratedDocument("Se o oceano");
        var file = Import(package["basis"]!, document);

        var preview = await exchange.PreviewAsync(project.Id, file, default);
        Assert.True(preview.Valid, string.Join("; ", preview.Issues.Select(issue => $"{issue.Code} {issue.Path}")));
        Assert.Equal((1, false), (preview.NextRevisionNumber, preview.AlreadyApplied));
        Assert.Empty(await sandbox.Store.RevisionsAsync(project.Id, default)); // a preview writes nothing

        var applied = await exchange.ApplyAsync(project.Id, file, default);
        Assert.True(applied.Created);
        Assert.Equal(1, applied.Revision.Number);
        Assert.Equal(applied.Revision.Id, applied.Project.CurrentRevisionId);
        // The revision is the document member exactly as the author wrote it.
        Assert.Equal(Encoding.UTF8.GetBytes(document), await sandbox.Store.ReadDocumentAsync(project.Id, applied.Revision.Id, default));
        Assert.Equal(2, applied.Composition!.Scenes.Count);

        var replay = await exchange.ApplyAsync(project.Id, file, default);
        Assert.Equal((false, true, applied.Revision.Id), (replay.Created, replay.Replayed, replay.Revision.Id));
        Assert.True((await exchange.PreviewAsync(project.Id, file, default)).AlreadyApplied);
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));

        // The old package is stale now: another document built on it is refused (409), nothing written.
        var stale = await Assert.ThrowsAsync<AnimationImportRefusedException>(() =>
            exchange.ApplyAsync(project.Id, Import(package["basis"]!, NarratedDocument("Outro título")), default));
        Assert.True(stale.Stale);
        Assert.Contains(stale.Issues, issue => issue.Code == AnimationImportCodes.RevisionStale);
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));

        // A new package names the current revision and carries its document for scene-by-scene adjustments.
        var next = JsonNode.Parse(await exchange.ExportPackageAsync(project.Id, new("pt-BR", NarrationRevisionId: NarrationId), default))!;
        Assert.Equal(applied.Revision.Id.ToString("D"), next["basis"]!["expectedCurrentRevisionId"]!.GetValue<string>());
        Assert.Equal("Gancho", next["currentRevision"]!["document"]!["scenes"]![0]!["name"]!.GetValue<string>());
        var second = await exchange.ApplyAsync(project.Id, Import(next["basis"]!, NarratedDocument("Outro título")), default);
        Assert.Equal((true, 2), (second.Created, second.Revision.Number));
    }

    [Fact]
    public async Task A_document_without_the_package_narration_is_refused_and_nothing_is_written()
    {
        using var sandbox = new AnimationSandbox();
        AddNarration(sandbox);
        var exchange = Exchange(sandbox);
        var project = await sandbox.Store.CreateAsync("Sem narração", default);
        var package = JsonNode.Parse(await exchange.ExportPackageAsync(project.Id, new("pt-BR", NarrationRevisionId: NarrationId), default))!;

        var refused = await Assert.ThrowsAsync<AnimationImportRefusedException>(() =>
            exchange.ApplyAsync(project.Id, Import(package["basis"]!, AnimationSandbox.DocumentText(30)), default));
        Assert.False(refused.Stale);
        var issue = Assert.Single(refused.Issues);
        Assert.Equal((AnimationImportCodes.NarrationMismatch, "/document/audio/narration"), (issue.Code, issue.Path));
        Assert.Empty(await sandbox.Store.RevisionsAsync(project.Id, default));
        Assert.False(Directory.Exists(Path.Combine(sandbox.Paths.Root, "animation", "projects", project.Id.ToString("N"), "imports")));

        // An envelope that does not parse is refused the same way, with the envelope issues.
        var envelope = await Assert.ThrowsAsync<AnimationImportRefusedException>(() =>
            exchange.ApplyAsync(project.Id, Encoding.UTF8.GetBytes(AnimationSandbox.DocumentText(30)), default));
        Assert.Equal(AnimationImportCodes.ContractUnsupported, Assert.Single(envelope.Issues).Code);
    }

    [Fact]
    public async Task An_apply_interrupted_before_its_receipt_is_finished_by_the_same_file()
    {
        using var sandbox = new AnimationSandbox();
        var exchange = Exchange(sandbox);
        var project = await sandbox.Store.CreateAsync("Interrompido", default);
        var package = JsonNode.Parse(await exchange.ExportPackageAsync(project.Id, new("en"), default))!;
        var file = Import(package["basis"]!, AnimationSandbox.DocumentText(45));
        var applied = await exchange.ApplyAsync(project.Id, file, default);
        var receipts = Path.Combine(sandbox.Paths.Root, "animation", "projects", project.Id.ToString("N"), "imports");
        var receipt = Assert.Single(Directory.GetFiles(receipts));
        File.Delete(receipt); // crash after the pointer moved, before the receipt

        var again = await exchange.ApplyAsync(project.Id, file, default);
        Assert.Equal((false, false, applied.Revision.Id), (again.Created, again.Replayed, again.Revision.Id));
        Assert.True(File.Exists(receipt));
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));
    }

    [Fact]
    public async Task Import_refusals_map_to_409_and_422_with_the_issues()
    {
        var issues = new[] { new AnimationIssue("error", AnimationImportCodes.RevisionStale, "/basis/expectedCurrentRevisionId", "mudou") };
        var stale = await ExecuteAsync(AnimationEndpoints.Handle(() => throw new AnimationImportRefusedException("mudou", issues, true)));
        Assert.Equal((409, "animation.import_stale"), (stale.Status, stale.Body["code"]!.GetValue<string>()));
        Assert.Equal("/basis/expectedCurrentRevisionId", stale.Body["issues"]![0]!["path"]!.GetValue<string>());
        var invalid = await ExecuteAsync(AnimationEndpoints.Handle(() => throw new AnimationImportRefusedException("inválido", issues, false)));
        Assert.Equal((422, "animation.import_invalid"), (invalid.Status, invalid.Body["code"]!.GetValue<string>()));
        var package = await ExecuteAsync(AnimationEndpoints.Handle(() =>
            throw new AnimationPackageRefusedException("animation.package_transcript_missing", "sem transcrição")));
        Assert.Equal((422, "animation.package_transcript_missing"), (package.Status, package.Body["code"]!.GetValue<string>()));
    }

    [Fact]
    public void A_missing_or_stale_brand_guide_is_an_environment_problem()
    {
        using var sandbox = new AnimationSandbox();
        Assert.Equal(["pixel"], sandbox.Tools.GetBrandGuides().Guides.Keys);
        var path = sandbox.Tools.BrandGuidesPath;
        File.WriteAllText(path, File.ReadAllText(path).Replace("#BE1622", "#FF0000"));
        // Same length: a file written within one tick of the clock would keep the time the cache already knows.
        File.SetLastWriteTimeUtc(path, DateTime.UtcNow.AddSeconds(2));
        var stale = Assert.Throws<AnimationEnvironmentException>(() => sandbox.Tools.GetBrandGuides());
        Assert.Equal("environment.brand_guides_invalid", stale.Code);
        Assert.Contains(stale.Issues!, issue => issue.Code == AnimationBrandGuideParser.ValueMismatchCode);
        File.Delete(path);
        Assert.Equal("environment.brand_guides_missing", Assert.Throws<AnimationEnvironmentException>(() => sandbox.Tools.GetBrandGuides()).Code);
    }

    private static AnimationExchange Exchange(AnimationSandbox sandbox) =>
        new(sandbox.Store, sandbox.Tools, new AnimationContextBuilder(sandbox.Tools, sandbox.Narrations), sandbox.Narrations);

    private static void AddNarration(AnimationSandbox sandbox)
    {
        (double Start, double End, string Text)[] words = [(0, 0.4, "Se"), (0.4, 0.9, "o"), (0.9, 1.3, "oceano"), (1.4, 1.9, "conta"), (1.9, 2.4, "a"), (2.4, 2.9, "história")];
        var snapshot = new TranscriptSnapshot(1, "pt", 3.0, [],
            words.Select((word, index) => new TranscriptWordSnapshot(index, word.Start, word.End, word.Text, 0.99)).ToArray(), TranscriptHash, true, null);
        sandbox.Narrations.Narrations[NarrationId] = new(new(NarrationId, TranscriptId, 3.0),
            new(Path.Combine(sandbox.Folder, "narration.wav"), new string('a', 64), 3.0));
        sandbox.Narrations.Transcripts[TranscriptId] = new(TranscriptId, snapshot);
    }

    /// <summary>Two title cards timed by the package words (0–2 and 3–5), with the package narration.</summary>
    private static string NarratedDocument(string title) => $$"""
        {
          "contract": "clipforge.animation-document", "version": 2, "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
          "audio": { "narration": { "narrationRevisionId": "{{NarrationId}}", "transcriptRevisionId": "{{TranscriptId}}",
            "transcriptContentHash": "{{TranscriptHash}}" } },
          "scenes": [
            { "id": "a0000000-0000-4000-8000-000000000001", "name": "Gancho", "kind": "template",
              "template": { "id": "basic.title-card", "version": 1 }, "timing": { "wordStart": 0, "wordEnd": 2 }, "props": { "title": "{{title}}" } },
            { "id": "a0000000-0000-4000-8000-000000000002", "name": "Revelação", "kind": "template",
              "template": { "id": "basic.title-card", "version": 1 }, "timing": { "wordStart": 3, "wordEnd": 5 }, "props": { "title": "A história" } }
          ]
        }
        """;

    /// <summary>The author's file: basis copied from the package and the document text written as is.</summary>
    private static byte[] Import(JsonNode basis, string document) => Encoding.UTF8.GetBytes(
        "{ \"contract\": \"clipforge.animation-import\", \"version\": 1,\n  \"basis\": " + basis.ToJsonString() + ",\n  \"document\": " + document + "\n}\n");

    private static async Task<(int Status, JsonObject Body)> ExecuteAsync(Task<IResult> pending)
    {
        var result = await pending;
        var context = new DefaultHttpContext { RequestServices = new ServiceCollection().AddLogging().BuildServiceProvider() };
        using var body = new MemoryStream();
        context.Response.Body = body;
        await result.ExecuteAsync(context);
        return (context.Response.StatusCode, JsonNode.Parse(Encoding.UTF8.GetString(body.ToArray()))!.AsObject());
    }
}
