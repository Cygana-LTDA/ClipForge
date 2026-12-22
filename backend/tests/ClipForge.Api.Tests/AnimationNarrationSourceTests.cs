using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Tests;

/// <summary>Narration and transcript revisions resolved from SQLite and disk for word-timed documents.</summary>
public sealed class AnimationNarrationSourceTests
{
    [Fact]
    public async Task A_transcript_belongs_to_a_narration_only_when_it_transcribes_the_same_audio()
    {
        using var sandbox = new AnimationSandbox();
        var whisper = await File.ReadAllBytesAsync(Fixture("transcripts", "narration-short.whisper.json"));
        var json = Path.Combine(sandbox.Folder, "narration.whisper.json");
        await File.WriteAllBytesAsync(json, whisper);
        var words = JsonNode.Parse(whisper)!["segments"]!.AsArray().Sum(segment => segment!["words"]!.AsArray().Count);
        var audioSha = new string('c', 64);
        var narration = Guid.NewGuid();
        var older = Guid.NewGuid();
        var newer = Guid.NewGuid();
        var unrelated = Guid.NewGuid();
        var untranscribed = Guid.NewGuid();
        await using (var db = sandbox.Factory.CreateDbContext())
        {
            // A second narration whose audio was never transcribed.
            db.Set<NarrationRevision>().Add(new NarrationRevision
            {
                Id = untranscribed, ProductionProjectId = Guid.NewGuid(), ScriptRevisionId = Guid.NewGuid(), ProfileId = Guid.NewGuid(), Number = 2,
                AudioSha256 = new string('e', 64), Frames = 9 * 48000, SampleRate = 48000, LoudnessLufs = -16, TruePeakDb = -1, CreatedAt = DateTimeOffset.UtcNow,
            });
            db.Set<NarrationRevision>().Add(new NarrationRevision
            {
                Id = narration, ProductionProjectId = Guid.NewGuid(), ScriptRevisionId = Guid.NewGuid(), ProfileId = Guid.NewGuid(), Number = 1,
                AudioSha256 = audioSha, Frames = 9 * 48000, SampleRate = 48000, LoudnessLufs = -16, TruePeakDb = -1, CreatedAt = DateTimeOffset.UtcNow,
            });
            TranscriptRevision Transcript(Guid id, string fingerprint, int minutesAgo) => new()
            {
                Id = id, ProjectId = Guid.NewGuid(), ContentHash = AnimationSandbox.Sha(whisper), SourceFingerprint = fingerprint, JsonPath = json,
                SrtPath = "", DurationSeconds = 9, WordCount = words, IsWordAnalysisCompatible = true,
                CreatedAt = DateTimeOffset.UtcNow.AddMinutes(-minutesAgo),
            };
            db.TranscriptRevisions.AddRange(Transcript(older, audioSha.ToUpperInvariant(), 10), Transcript(newer, audioSha, 1),
                Transcript(unrelated, new string('d', 64), 0));
            await db.SaveChangesAsync();
        }
        var builder = new AnimationContextBuilder(sandbox.Tools, new AnimationNarrationSource(sandbox.Factory, sandbox.Paths, new TranscriptSnapshotReader()));

        var valid = Encoding.UTF8.GetBytes(Document(narration, older, AnimationSandbox.Sha(whisper), words - 1));
        var built = await builder.BuildAsync(valid, null, default);
        var result = AnimationDocumentValidator.Validate(valid, built.Context);
        Assert.True(result.Valid, string.Join("; ", result.Issues.Select(issue => issue.Code + " " + issue.Path)));
        Assert.Equal(words, result.Composition!.Words!.Count);
        Assert.Equal((audioSha, 9d), (built.NarrationAudio!.Sha256, built.NarrationAudio.DurationSeconds));
        Assert.EndsWith(Path.Combine("production", "narration", "audio", audioSha + ".wav"), built.NarrationAudio.Path);

        var other = Encoding.UTF8.GetBytes(Document(narration, unrelated, AnimationSandbox.Sha(whisper), words - 1));
        var mismatch = AnimationDocumentValidator.Validate(other, (await builder.BuildAsync(other, null, default)).Context);
        var issue = Assert.Single(mismatch.Issues);
        Assert.Equal(AnimationIssueCodes.NarrationTranscriptMismatch, issue.Code);
        Assert.Equal(newer.ToString("D"), issue.Expected!.GetValue<string>()); // the newest transcript of that audio

        var missing = Encoding.UTF8.GetBytes(Document(Guid.NewGuid(), older, AnimationSandbox.Sha(whisper), words - 1));
        Assert.Equal(AnimationIssueCodes.NarrationNotFound,
            Assert.Single(AnimationDocumentValidator.Validate(missing, (await builder.BuildAsync(missing, null, default)).Context).Issues).Code);

        var untranscribedDocument = Encoding.UTF8.GetBytes(Document(untranscribed, older, AnimationSandbox.Sha(whisper), words - 1));
        var noTranscript = Assert.Single(AnimationDocumentValidator.Validate(untranscribedDocument,
            (await builder.BuildAsync(untranscribedDocument, null, default)).Context).Issues);
        Assert.Equal((AnimationIssueCodes.NarrationTranscriptMissing, "/audio/narration/transcriptRevisionId"), (noTranscript.Code, noTranscript.Path));
    }

    private static string Document(Guid narration, Guid transcript, string hash, int lastWord) => $$"""
        {
          "contract": "clipforge.animation-document", "version": 1, "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
          "audio": { "narration": { "narrationRevisionId": "{{narration}}", "transcriptRevisionId": "{{transcript}}", "transcriptContentHash": "{{hash}}" } },
          "scenes": [{ "id": "a0000000-0000-4000-8000-000000000001", "name": "Fala", "kind": "template",
            "template": { "id": "basic.title-card", "version": 1 }, "timing": { "wordStart": 0, "wordEnd": {{lastWord}} },
            "props": { "title": "Se o oceano tivesse som" } }]
        }
        """;

    internal static string Fixture(params string[] parts)
    {
        // From this source file, not the output folder: a build with --artifacts-path runs outside the repository.
        for (var directory = Directory.GetParent(SourcePath()); directory is not null; directory = directory.Parent)
            if (File.Exists(Path.Combine(directory.FullName, "ClipForge.slnx")))
                return Path.Combine([directory.FullName, "animation", "fixtures", .. parts]);
        throw new InvalidOperationException("Raiz do repositório não encontrada.");
    }

    private static string SourcePath([System.Runtime.CompilerServices.CallerFilePath] string path = "") => path;
}
