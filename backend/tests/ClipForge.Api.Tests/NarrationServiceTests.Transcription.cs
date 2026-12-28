using System.IO;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using Microsoft.Extensions.Configuration;

namespace ClipForge.Api.Tests;

/// <summary>Which Whisper hears a narration, what happens to an output that is not valid, and the spelling of the script for the caption (docs/index.html#transcricao).</summary>
public sealed partial class NarrationServiceTests
{
    [Fact]
    public async Task A_refused_pass_is_recorded_and_the_next_one_hears_the_same_audio()
    {
        using var store = new Sandbox(migrated);
        var (script, _, revision) = await NarrateAsync(store);
        store.Transcriber.Passes = [new("medium", "pt", Sequential: true, Hint: "um roteiro"), new("large", "pt"), new("small", "pt", Sequential: true)];
        store.Transcriber.Broken.Add("medium");
        store.Transcriber.Failing.Add("large");
        await store.TranscribeAsync(Assert.Single(await store.TranscriptionJobsAsync()).Id);

        Assert.Equal(["medium", "large", "small"], store.Transcriber.Calls.Select(call => call.Model));
        // Nothing of a refused pass stays, and the words published are the ones of the good one, as it gave them.
        Assert.Single(store.TranscriptDirectories());
        var transcript = await store.OpenNarration().GetTranscriptAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal(("small", 2), (transcript.Model, transcript.Words.Count));
        Assert.Equal([("medium", true), ("large", false)], transcript.Refused!.Select(refused => (refused.Model, refused.Sequential)));
        Assert.Contains("sem memória", transcript.Refused![1].Reason);
    }

    [Fact]
    public async Task When_no_pass_is_valid_the_job_says_what_each_one_gave()
    {
        using var store = new Sandbox(migrated);
        await NarrateAsync(store);
        store.Transcriber.Passes = [new("medium", "pt", Sequential: true), new("small", "pt")];
        store.Transcriber.WordsPastTheEnd = true;
        var job = Assert.Single(await store.TranscriptionJobsAsync());
        await store.SetStatusAsync(job.Id, JobStatus.Running);

        var error = await Assert.ThrowsAsync<InvalidDataException>(() => store.OpenNarration().ProcessTranscriptionJobAsync(job.Id, Ct));

        Assert.Contains("medium em sequência: ", error.Message);
        Assert.Contains("small: ", error.Message);
        Assert.Empty(store.TranscriptDirectories());
    }

    [Fact]
    public void Portuguese_uses_medium_only_when_it_is_installed_and_english_keeps_its_model()
    {
        var shipped = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Worker:WhisperModel"] = "small.en", ["Worker:Language"] = "en",
        }).Build();
        WhisperSelection Pick(string language, params string[] installed) => WhisperNarrationTranscriber.SelectFor(shipped, language, installed.Contains);
        Assert.Equal(new WhisperSelection("medium", "pt", LocalOnly: true), Pick("pt-br", "medium", "small"));
        Assert.Equal(new WhisperSelection("small", "pt"), Pick("pt-br", "small"));
        Assert.Equal(new WhisperSelection("small.en", "en"), Pick("en-us", "medium"));

        // The script is the hint of every first pass in Portuguese; what may have broken it goes away in the next ones.
        Assert.Equal(
            [new("medium", "pt", true, true, "Um. Dois."), new("medium", "pt", true, true), new("small", "pt", true)],
            WhisperNarrationTranscriber.AttemptsFor(Pick("pt-br", "medium"), ["Um.", "Dois."]));
        Assert.Equal([new("small", "pt", true, false, "Um."), new("small", "pt", true)], WhisperNarrationTranscriber.AttemptsFor(Pick("pt-br"), ["Um."]));
        // A voice test gives no script: what the voice got wrong has to show.
        Assert.Equal([new("small", "pt", true)], WhisperNarrationTranscriber.AttemptsFor(Pick("pt-br"), []));
        Assert.Equal([new("small.en", "en"), new("small.en", "en", true)], WhisperNarrationTranscriber.AttemptsFor(Pick("en-us"), ["One."]));
    }

    [Fact]
    public void A_model_is_installed_when_a_snapshot_has_its_weights()
    {
        var cache = Directory.CreateTempSubdirectory("clipforge-whisper-cache-");
        try
        {
            Assert.False(InstalledWhisper.Has(cache.FullName, "medium"));
            var snapshot = cache.CreateSubdirectory(Path.Combine("models--Systran--faster-whisper-medium", "snapshots", "abc")).FullName;
            foreach (var name in new[] { "config.json", "tokenizer.json" }) File.WriteAllText(Path.Combine(snapshot, name), "{}");
            Assert.False(InstalledWhisper.Has(cache.FullName, "medium"));
            File.WriteAllText(Path.Combine(snapshot, "model.bin"), "x");
            Assert.True(InstalledWhisper.Has(cache.FullName, "medium"));
            Assert.False(InstalledWhisper.Has(cache.FullName, "small"));
        }
        finally { cache.Delete(recursive: true); }
    }

    [Fact]
    public async Task The_hint_joins_the_hotwords_of_the_server_and_the_new_options_go_last()
    {
        var root = Directory.CreateTempSubdirectory("clipforge-narration-hint-");
        try
        {
            var settings = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["Worker:Hotwords"] = "Lotus" }).Build();
            var runner = new RecordingWhisper();
            var transcripts = new TranscriptService(runner, new(Path.Combine(root.FullName, "data")), settings);
            var audio = Path.Combine(root.FullName, "narration.wav");
            await transcripts.TranscribeAsync(audio, root.FullName, Ct, whisper: new("medium", "pt", Sequential: true, LocalOnly: true, Hint: "Um disco."));
            await transcripts.TranscribeAsync(audio, root.FullName, Ct, whisper: new("small", "pt"));

            Assert.Equal(["--hotwords", "Lotus, Um disco.", "--sequential", "--local-files-only"], runner.Calls[0][^4..]);
            Assert.Equal(["--hotwords", "Lotus"], runner.Calls[1][^2..]);
        }
        finally { root.Delete(recursive: true); }
    }

    [Fact]
    public async Task The_spelling_of_the_script_comes_by_the_index_of_the_word_and_the_transcript_stays()
    {
        using var store = new Sandbox(migrated);
        var (script, _, revision) = await NarrateAsync(store);
        var (heard, at) = (new List<(string Text, double Start, double End)>(), 0d);
        foreach (var segment in revision.Segments)
        {
            var words = segment.Text.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            var length = segment.DurationMilliseconds / 1000d;
            heard.AddRange(words.Select((word, i) => (word, at + length * i / words.Length, at + length * (i + 0.9) / words.Length)));
            at += length + segment.PauseAfterMilliseconds / 1000d;
        }
        var spoken = heard[1].Text;
        heard[1] = (spoken + "z", heard[1].Start, heard[1].End);
        store.Transcriber.Heard = heard;
        await store.TranscribeAsync(Assert.Single(await store.TranscriptionJobsAsync()).Id);
        var service = store.OpenNarration();
        var before = await service.GetTranscriptAsync(script.ProjectId, revision.Id, Ct);

        var spelling = await service.GetSpellingAsync(script.ProjectId, revision.Id, Ct);

        Assert.Equal(new NarrationCaptionFix(1, spoken, false), Assert.Single(spelling.CaptionFixes));
        Assert.Equal((1, 0), (spelling.DifferentBefore, spelling.DifferentAfter));
        Assert.Equal("""{"word":1,"text":"x"}""", JsonSerializer.Serialize(new NarrationCaptionFix(1, "x", false), JsonSerializerOptions.Web));
        Assert.Equal("""{"word":1,"hide":true}""", JsonSerializer.Serialize(new NarrationCaptionFix(1, null, true), JsonSerializerOptions.Web));
        Assert.Equal(before.Words, (await service.GetTranscriptAsync(script.ProjectId, revision.Id, Ct)).Words);
    }
}
