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

        // The one published had no hint, so it is its own check: no other pass runs.
        Assert.Equal(["medium", "large", "small"], store.Transcriber.Calls.Select(call => call.Model));
        // Nothing of a refused pass stays, and the words published are the ones of the good one, as it gave them.
        Assert.Single(store.TranscriptDirectories());
        var transcript = await store.OpenNarration().GetTranscriptAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal(("small", 2), (transcript.Model, transcript.Words.Count));
        Assert.Equal([("medium", true), ("large", false)], transcript.Refused!.Select(refused => (refused.Model, refused.Sequential)));
        Assert.Contains("sem memória", transcript.Refused![1].Reason);
        Assert.Equal(("checked", "small"), (transcript.SpeechCheck!.Status, transcript.SpeechCheck.Model));
        Assert.Equal(transcript.Words, transcript.SpeechCheck.Words);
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
        Assert.Equal(new WhisperSelection("small", "pt", LocalOnly: true), Pick("pt-br", "small"));
        Assert.Equal(new WhisperSelection("small.en", "en", LocalOnly: true), Pick("en-us", "medium"));

        // The script is the hint of every first pass in Portuguese; what may have broken it goes away in the next ones.
        Assert.Equal(
            [new("medium", "pt", true, true, "Um. Dois."), new("medium", "pt", true, true), new("small", "pt", true, true)],
            WhisperNarrationTranscriber.AttemptsFor(Pick("pt-br", "medium"), ["Um.", "Dois."]));
        Assert.Equal([new("small", "pt", true, true, "Um."), new("small", "pt", true, true)], WhisperNarrationTranscriber.AttemptsFor(Pick("pt-br"), ["Um."]));
        // A voice test gives no script: what the voice got wrong has to show.
        Assert.Equal([new("small", "pt", true, true)], WhisperNarrationTranscriber.AttemptsFor(Pick("pt-br"), []));
        Assert.Equal([new("small.en", "en", false, true), new("small.en", "en", true, true)], WhisperNarrationTranscriber.AttemptsFor(Pick("en-us"), ["One."]));
        // Only a transcript made with the hint needs another pass to say what the voice said, and that one gets no words at all.
        Assert.Equal([new("medium", "pt", false, true, null, true) { MostWindows = 4 }, new("medium", "pt", true, true, null, true),
                new("small", "pt", false, true, null, true) { MostWindows = 4 }],
            WhisperNarrationTranscriber.ChecksFor(new("medium", "pt", true, true, "Um.")));
        Assert.Equal([new("small", "pt", false, true, null, true) { MostWindows = 4 }, new("small", "pt", true, true, null, true)],
            WhisperNarrationTranscriber.ChecksFor(new("small", "pt", true, true, "Um.")));
        Assert.Empty(WhisperNarrationTranscriber.ChecksFor(new("medium", "pt", true, true)));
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
    public async Task The_script_goes_in_a_file_and_a_hint_without_times_joins_the_hotwords_of_the_server()
    {
        var root = Directory.CreateTempSubdirectory("clipforge-narration-hint-");
        try
        {
            var settings = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["Worker:Hotwords"] = "Lotus" }).Build();
            var runner = new RecordingWhisper();
            var transcripts = new TranscriptService(runner, new(Path.Combine(root.FullName, "data")), settings);
            var audio = Path.Combine(root.FullName, "narration.wav");
            await transcripts.TranscribeAsync(audio, root.FullName, Ct, whisper: new("medium", "pt", Sequential: true, LocalOnly: true, Hint: "Um disco.")
                { Stretches = [new(Guid.Empty, "Um disco.", 0, 1.5)] });
            await transcripts.TranscribeAsync(audio, root.FullName, Ct, whisper: new("small", "pt", Hint: "Um disco."));
            await transcripts.TranscribeAsync(audio, root.FullName, Ct, whisper: new("small", "pt", Unprompted: true) { MostWindows = 4 });
            await transcripts.TranscribeAsync(audio, root.FullName, Ct, whisper: new("medium", "en") { Recording = true, Names = ["Zorba", "Beco Azul"], Retake = new("velha.json", [new(1, 2.5)]) });

            var hints = Path.Combine(root.FullName, "hints.json");
            // A long script in the command line would keep Windows from starting the worker.
            Assert.Equal(["--hotwords", "Lotus", "--sequential", "--local-files-only", "--hint-stretches", hints], runner.Calls[0][^6..]);
            Assert.Equal("""[{"text":"Um disco.","start":0,"end":1.5}]""", File.ReadAllText(hints));
            Assert.Equal(["--batch-size", "8", "--hotwords", "Lotus, Um disco."], runner.Calls[1][^4..]);
            Assert.Equal(["--batch-size", "4", "--hotwords", ""], runner.Calls[2][^4..]);
            // Only a recording asks for its words to be corrected: the calls of a narration, above, never do.
            var retake = Path.Combine(root.FullName, "retake.json");
            Assert.Equal(["--hotwords", "Lotus", "--recording", "--names", "Zorba, Beco Azul", "--retake", retake], runner.Calls[3][^7..]);
            Assert.Equal("""{"transcript":"velha.json","pieces":[{"start":1,"end":2.5}]}""", File.ReadAllText(retake));
        }
        finally { root.Delete(recursive: true); }
    }

    [Fact]
    public async Task The_spelling_of_the_script_comes_by_the_index_of_the_word_and_the_transcript_stays()
    {
        using var store = new Sandbox(migrated);
        var (script, _, revision) = await NarrateAsync(store);
        var heard = Said(revision);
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

    /// <summary>The hint writes the script over a voice mistake, so what the voice said comes from a second pass of the same audio.</summary>
    [Fact]
    public async Task A_transcript_with_a_hint_is_checked_by_a_pass_without_it()
    {
        using var store = new Sandbox(migrated);
        var (script, _, revision) = await NarrateAsync(store);
        var said = Said(revision);
        store.Transcriber.Passes = [new("medium", "pt", Sequential: true, Hint: "o roteiro")];
        store.Transcriber.Heard = [.. said.Select((word, i) => i is 0 or 3 ? (word.Text + "z", word.Start, word.End) : word)];
        store.Transcriber.Spoken = [("xyzxyzxyz", said[0].Start, said[0].End), .. said[1..3], (said[3].Text + "y", said[3].Start, said[3].End), .. said[4..]];
        await store.TranscribeAsync(Assert.Single(await store.TranscriptionJobsAsync()).Id);

        Assert.Equal([false, true], store.Transcriber.Calls.Select(call => call.Unprompted));
        var service = store.OpenNarration();
        var transcript = await service.GetTranscriptAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal(said[0].Text + "z", transcript.Words[0].Text);
        Assert.Equal(("checked", "medium", "xyzxyzxyz"), (transcript.SpeechCheck!.Status, transcript.SpeechCheck.Model, transcript.SpeechCheck.Words![0].Text));
        // Both words are misspelled in the transcript: only the one the voice really said is corrected.
        var spelling = await service.GetSpellingAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal([new(3, said[3].Text, false)], spelling.CaptionFixes);
        Assert.Equal((0, "xyzxyzxyz"), (Assert.Single(spelling.Left).FirstWord!.Value, spelling.Left[0].Heard));
        Assert.True(spelling.Checked);
        Assert.True((await service.GetRevisionAsync(script.ProjectId, revision.Id, Ct)).Transcript!.SpeechChecked);
    }

    /// <summary>With a hint Whisper may skip whole stretches: the words that are missing would leave scenes and captions without a time.</summary>
    [Fact]
    public async Task A_hint_that_made_words_disappear_gives_its_place_to_the_pass_without_it()
    {
        using var store = new Sandbox(migrated);
        var (script, _, revision) = await NarrateAsync(store);
        var said = Said(revision);
        store.Transcriber.Passes = [new("medium", "pt", Sequential: true, Hint: "o roteiro")];
        store.Transcriber.Heard = said[^2..];
        store.Transcriber.Spoken = [(said[0].Text + "z", said[0].Start, said[0].End), .. said[1..]];
        await store.TranscribeAsync(Assert.Single(await store.TranscriptionJobsAsync()).Id);

        var transcript = await store.OpenNarration().GetTranscriptAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal(said.Count, transcript.Words.Count);
        Assert.Equal("checked", transcript.SpeechCheck!.Status);
        Assert.Contains($"{said.Count - 2} palavras saíram diferentes dele; sem a pista, 1", Assert.Single(transcript.Refused!).Reason);
        // The worker is told when each part of the hint is spoken.
        var parts = store.Transcriber.Calls[0].Stretches!;
        Assert.Equal(revision.Segments.Select(segment => segment.Text), parts.Select(part => part.Text));
        Assert.Equal(revision.Segments[0].DurationMilliseconds / 1000d + 0.1, parts[1].StartSeconds, 3);
        Assert.Null(store.Transcriber.Calls[1].Stretches);
    }

    [Fact]
    public async Task Without_the_pass_that_checks_the_transcript_stays_and_the_speech_is_not_checked()
    {
        using var store = new Sandbox(migrated);
        var (script, _, revision) = await NarrateAsync(store);
        store.Transcriber.Passes = [new("medium", "pt", Sequential: true, Hint: "o roteiro")];
        store.Transcriber.Heard = [.. Said(revision).Select(word => (word.Text + "z", word.Start, word.End))];
        store.Transcriber.ChecksFail = true;
        await store.TranscribeAsync(Assert.Single(await store.TranscriptionJobsAsync()).Id);

        var service = store.OpenNarration();
        var check = (await service.GetTranscriptAsync(script.ProjectId, revision.Id, Ct)).SpeechCheck!;
        Assert.Equal(("unchecked", null), (check.Status, check.Words));
        Assert.Contains("medium: ", check.Reason);
        Assert.Contains("small: ", check.Reason);
        Assert.False((await service.GetRevisionAsync(script.ProjectId, revision.Id, Ct)).Transcript!.SpeechChecked);
        var spelling = await service.GetSpellingAsync(script.ProjectId, revision.Id, Ct);
        Assert.Empty(spelling.CaptionFixes);
        Assert.False(spelling.Checked);
    }

    [Fact]
    public async Task A_model_that_is_not_installed_is_tried_once_and_the_error_says_how_to_install_it()
    {
        using var store = new Sandbox(migrated);
        await NarrateAsync(store);
        store.Transcriber.Passes = [new("medium", "pt", Hint: "um roteiro"), new("medium", "pt"), new("small", "pt")];
        store.Transcriber.NotInstalled.UnionWith(["medium", "small"]);
        var job = Assert.Single(await store.TranscriptionJobsAsync());
        await store.SetStatusAsync(job.Id, JobStatus.Running);

        var error = await Assert.ThrowsAsync<InvalidDataException>(() => store.OpenNarration().ProcessTranscriptionJobAsync(job.Id, Ct));

        Assert.Equal(["medium", "small"], store.Transcriber.Calls.Select(call => call.Model));
        Assert.Contains("«small» não está instalado", error.Message);
        Assert.Contains("worker/transcription/install_model.py small", error.Message);
    }

    /// <summary>The script said as it is written: each word at its moment inside its paragraph.</summary>
    private static List<(string Text, double Start, double End)> Said(NarrationRevisionDetail revision)
    {
        var (said, at) = (new List<(string Text, double Start, double End)>(), 0d);
        foreach (var segment in revision.Segments)
        {
            var words = segment.Text.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            var length = segment.DurationMilliseconds / 1000d;
            said.AddRange(words.Select((word, i) => (word, at + length * i / words.Length, at + length * (i + 0.9) / words.Length)));
            at += length + segment.PauseAfterMilliseconds / 1000d;
        }
        return said;
    }
}
