using System.Buffers.Binary;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The music in the sound that comes out: the same in every mode and window, under a voice that does not change.</summary>
public sealed class SequenceMusicRenderTests : IDisposable
{
    private const int Rate = SequenceRenderPlan.SampleRate, Frame = SequenceRenderPlan.SamplesPerFrame;
    private const double Seconds = 4;
    private static readonly AssemblyTranscript Words = new(Guid.NewGuid(), "words", [new(0, 1, 1.4m, "um"), new(1, 1.5m, 2, "dois")]);
    private static readonly PutMusic Bed = new(new string('f', 64), 6, 120, -6, .5m, 12, 12, 12, Loop: true);
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-music-sound-").FullName;
    private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
    private readonly SequenceReviewRenderer renderer;

    public SequenceMusicRenderTests() => renderer = new(runner);

    [Fact]
    public async Task TheMusicIsAddedToTheVoiceGoesDownUnderTheWordsAndAWindowIsAPieceOfTheWhole()
    {
        var source = await SourceAsync();
        await using var track = await TrackAsync("tom.mp3");
        var document = Document(track.Media, Bed);
        var plan = Plan(document, track);
        var whole = await SoundAsync(plan, source, 0, 120);
        var music = await SoundAsync(plan, source, 0, 120, SequenceMusic.TrackId);
        var voice = await SoundAsync(Plan(Document(track.Media)), source, 0, 120);
        Assert.Equal(120 * Frame, whole.Length);
        // Each one is rounded to 16 bits by itself.
        Assert.InRange(Enumerable.Range(0, whole.Length).Max(i => Math.Abs(whole[i] - voice[i] - music[i])), 0, 2.1 / 32768);

        Assert.InRange(music[..(6 * Frame)].Max(Math.Abs), 0, 0);
        var open = Rms(music, 18, 24);
        // The tone in the file, 6 dB down: neither side loses anything on the way to stereo.
        Assert.InRange(Db(open / (.25 / Math.Sqrt(2))), -6.3, -5.7);
        Assert.InRange(Db(Rms(music, 33, 58) / open), -12.3, -11.7);
        Assert.InRange(Db(Rms(music, 75, 85) / open), -.4, .4);
        Assert.InRange(Db(Rms(music, 119, 120) / open), -40, -20);

        // One window inside a word, one over the place where the track starts again, one before the music.
        foreach (var (from, to) in new[] { (40, 47), (62, 73), (0, 9) })
            Assert.Equal(whole[(from * Frame)..(to * Frame)], await SoundAsync(plan, source, from, to));
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheExportThePreviewAndTheListeningHaveTheSameTrack()
    {
        var source = await SourceAsync();
        await using var track = await TrackAsync("tom.m4a");
        // Only the sound is heard here: the picture covers the screen, and nobody waits for the blur behind it.
        var plan = Plan(Document(track.Media, Bed), track) with { Picture = new(36, 64) };
        // The click of the AAC over music (SoundCodec) is out of the MP4 that has it, and an MP4 without it is made as before.
        Assert.Contains("-aac_pns", plan.Compile("a.mov", new("export", 0, 120, [], null, null, null), "a.mp4", true, true, false, false, false).Arguments);
        Assert.DoesNotContain("-aac_pns", Plan(Document(track.Media)).Compile("a.mov", new("export", 0, 120, [], null, null, null), "a.mp4", true, true, false, false, false).Arguments);
        var sound = await SoundAsync(plan, source, 0, 120);
        var export = await MovieAsync("export", 0, 120);
        var segment = await MovieAsync("segment", 30, 90);
        // Both go through the AAC of the MP4, which keeps the wave but not each sample.
        Assert.InRange(Match(sound, export), .995, 1.001);
        Assert.InRange(Match(sound[(30 * Frame)..(90 * Frame)], segment), .995, 1.001);
        Assert.InRange(Db(Rms(export, 0, 120) / Rms(sound, 0, 120)), -.1, .1);

        async Task<double[]> MovieAsync(string mode, long from, long to)
        {
            var work = Directory.CreateDirectory(Path.Combine(folder, mode)).FullName;
            var (name, _) = await renderer.RenderAsync(plan, null, new(mode, from, to, [], null, null, null), source, work, _ => Task.CompletedTask, default);
            return await DecodeAsync(Path.Combine(work, name));
        }
    }

    [Fact]
    public void WithoutMusicToHearTheGraphIsTheOneThereWas()
    {
        var media = new SequenceMusicMedia(new string('f', 64), "wav", 1, 60 * Rate, -14);
        var plain = Plan(Document(media));
        var scored = Plan(Document(media, Bed));
        var audio = new SequenceReviewSpec("audio", 0, 60, [], null, null, null);
        var graph = Graph(plain, audio);
        Assert.DoesNotContain("music", graph);
        // Before the music starts, in the diagnosis of the voice and in one track alone there is nothing to prepare.
        Assert.Equal(Graph(plain, audio with { EndFrame = 6 }), Graph(scored, audio with { EndFrame = 6 }));
        foreach (var mode in new[] { "perception", SequenceReviewRequest.AudioRecoveryMode, SequenceReviewRequest.VoiceComparisonMode })
            Assert.Equal(graph, Graph(scored, audio with { Mode = mode }));
        Assert.Equal(Graph(plain, audio with { TrackId = "audio" }), Graph(scored, audio with { TrackId = "audio" }));
        foreach (var mode in new[] { "audio", "segment", "qc", "export", SequenceReviewRequest.PauseMode })
            Assert.Throws<InvalidOperationException>(() => Graph(scored, audio with { Mode = mode }));
        Assert.NotEmpty(scored.Compile("fonte.mov", audio with { Mode = "frame", EndFrame = 1 }, "a.png", true, false, false, true, false).Graph);

        var request = new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), "audio", null, null, null, SequenceMusic.TrackId, null, null);
        Assert.Equal(SequenceMusic.TrackId, request.Resolve(scored.Document, null).TrackId);
        Assert.Throws<ArgumentException>(() => (request with { Mode = SequenceReviewRequest.AudioRecoveryMode }).Resolve(scored.Document, null));

        static string Graph(SequenceRenderPlan plan, SequenceReviewSpec spec) => plan.Compile("fonte.mov", spec, "a.wav", false, true, false, false, true).Graph;
    }

    [Fact]
    public async Task TheServiceChecksTheFileInEveryListeningAndTheResultSaysWhichMusicItHas()
    {
        var making = SourceAsync();
        var words = Path.Combine(folder, "words.json");
        await File.WriteAllTextAsync(words, """
            {"language":"pt","duration":4,"wordTimestamps":true,"segments":[{"start":0.1,"end":0.8,"text":"um",
            "words":[{"start":0.1,"end":0.8,"text":"um","probability":1}]}]}
            """);
        var paths = new AppPaths(Path.Combine(folder, "data"));
        var factory = new Contexts(Path.Combine(paths.Root, "database", "music.db"));
        var project = Guid.NewGuid();
        string source;
        await using (var db = factory.CreateDbContext())
        {
            await db.Database.EnsureCreatedAsync();
            source = await making;
            db.Projects.Add(new() { Id = project, Name = "Tom", OriginalFileName = "fonte.mov", SourcePath = source, DurationSeconds = Seconds });
            db.TranscriptRevisions.Add(new() { Id = Words.RevisionId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = await HashAsync(source), ContentHash = await HashAsync(words), JsonPath = words, DurationSeconds = Seconds, WordCount = 1 });
            await db.SaveChangesAsync();
        }
        var assets = new SequenceMusicAssets(factory, paths, runner, TimeProvider.System);
        var broll = new SequenceBrollAssets(factory, paths, new(paths, runner), TimeProvider.System);
        var sequences = new SequenceService(factory, new(runner), TimeProvider.System, new TranscriptSnapshotReader(), broll, null, assets);
        var service = new SequenceReviewService(factory, paths, new(new SameTools(runner)), NullLogger<SequenceReviewService>.Instance, sequences,
            new ConfigurationBuilder().Build(), broll, null, assets);
        var asset = await SequenceMusicAssetsTests.ImportAsync(assets, project, await ToneAsync("tom.wav"));
        var put = Bed with { AssetId = asset.Id, FadeInFrames = 0 };

        var plain = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Tom", [new(Guid.NewGuid(), null)]), default);
        var scored = await SaveAsync(plain, put);
        // A change of volume alone is a change of the track, and the next batch carries the music on.
        var louder = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), scored, "Mais alta", [put with { GainDb = -3 }]), true, default);
        Assert.Equal([SequenceMusic.TrackId], louder.Diff.Tracks.Changed);
        var frame = (await RunAsync(scored, "frame")).Result!.Inputs;
        Assert.Equal((SequenceReviewRenderer.Recipe, true), (frame.Recipe, frame.VisualAssets is null));
        var heard = (await RunAsync(scored, "audio")).Result!.Inputs;
        Assert.Equal(SequenceReviewRenderer.Recipe + SequenceReviewRenderer.MusicRecipe, heard.Recipe);
        Assert.Equal([new($"music:{asset.Id}", asset.Media.Sha256)], heard.VisualAssets!);
        // The words come from the revision the segment has pinned: the window is all inside the only one there is.
        var alone = await RunAsync(scored, "audio", SequenceMusic.TrackId);
        var opened = await service.OpenAsync(project, scored, alone.Id, default);
        await using (opened.Stream)
            Assert.InRange(Db(Rms(Samples(await File.ReadAllBytesAsync(opened.Stream.Name)), 0, 6) / (.25 / Math.Sqrt(2))), -18.4, -17.6);

        // The clip in one request takes the same music from the same catalog, and says in which field an unknown one is.
        var clip = new ClipMontage(SequenceMontage.Contract, 1, Guid.NewGuid(), scored, "Clipe", null, null,
            [new(null, 0, 2, null, null, null, null)], null, null, null, Music: new(asset.Id, -6, Loop: true));
        Assert.Equal(new MusicBed(asset.Id, 0, 60, 0, -6, 0, 0, Loop: true), (await sequences.MontageAsync(project, clip, true, default)).Document.Assembly!.Music);
        var unknown = clip with { Music = new(new string('0', 64), -6) };
        Assert.Equal("music.assetId", (await Assert.ThrowsAsync<MontageException>(() => sequences.MontageAsync(project, unknown, true, default))).Problems.Single().Field);

        var blob = Directory.EnumerateFiles(Path.Combine(paths.Root, "production", "sequence-music", "media"), "*.wav", SearchOption.AllDirectories).Single();
        await File.AppendAllTextAsync(blob, "x");
        Assert.Contains("mudou desde a autorização", (await Assert.ThrowsAsync<SequenceMediaException>(() => RunAsync(scored, "audio"))).Message);
        File.Delete(blob);
        await Assert.ThrowsAsync<SequenceMediaException>(() => RunAsync(scored, "segment"));

        async Task<Guid> SaveAsync(SequenceRevision basis, PutMusic operation) => (await sequences.AssembleAsync(project,
            new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), basis.Revision.Id, "Com música", [operation,
                new WordCaptions(basis.Document.Segments[0].Id, Words.RevisionId, await HashAsync(words), 1)]), false, default)).Revision!.Id;

        async Task<SequenceReviewJob> RunAsync(Guid revision, string mode, string? track = null)
        {
            var scheduled = await service.ScheduleAsync(project, revision,
                new(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), mode, 9, mode == "frame" ? null : 15, null, track, null, null), default);
            await using var db = factory.CreateDbContext();
            var row = await db.Jobs.SingleAsync(j => j.Id == scheduled.Id);
            await service.ProcessAsync(db, row, default);
            row.Status = JobStatus.Completed;
            await db.SaveChangesAsync();
            return await service.ReadAsync(project, revision, scheduled.Id, default);
        }
    }

    private static async Task<string> HashAsync(string path)
    {
        await using var file = File.OpenRead(path);
        return await SequenceReviewService.HashAsync(file, default);
    }

    private async Task<string> SourceAsync()
    {
        var path = Path.Combine(folder, "fonte.mov");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", FormattableString.Invariant($"color=c=black:s=36x64:r=30:d={Seconds}"),
            "-f", "lavfi", "-i", FormattableString.Invariant($"aevalsrc=0.2*sin(2*PI*180*t)|0.2*sin(2*PI*180*t):s={Rate}:d={Seconds}"),
            "-c:v", "libx264", "-threads:v", "1", "-qp", "0", "-c:a", "pcm_s16le", path], default);
        return path;
    }

    // A tone whose pitch goes up all the time: a piece from another place of the track never looks like the right one.
    private async Task<string> ToneAsync(string name)
    {
        var path = Path.Combine(folder, name);
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "aevalsrc=0.25*sin(2*PI*(600+80*t)*t)|0.25*sin(2*PI*(600+80*t)*t):s=48000:d=2.3",
            .. name.EndsWith(".wav") ? Array.Empty<string>() : ["-b:a", "256k"], path], default);
        return path;
    }

    /// <summary>The right side of a stereo 16-bit WAV made by the renderer, read here instead of by one more process.</summary>
    private static double[] Samples(byte[] wav)
    {
        Assert.Equal((1, 2, Rate, 16), (BitConverter.ToInt16(wav, 20), BitConverter.ToInt16(wav, 22), BitConverter.ToInt32(wav, 24), BitConverter.ToInt16(wav, 34)));
        var data = wav.AsSpan().IndexOf("data"u8) + 8;
        return Enumerable.Range(0, (wav.Length - data) / 4).Select(i => BitConverter.ToInt16(wav, data + 4 * i + 2) / 32768d).ToArray();
    }

    private async Task<SequenceMusicInput> TrackAsync(string name)
    {
        var path = await ToneAsync(name);
        var samples = (await DecodeAsync(path)).LongLength;
        return new(new(new string('f', 64), Path.GetExtension(path)[1..], new FileInfo(path).Length, samples, -14), File.OpenRead(path),
            new Dictionary<Guid, AssemblyTranscript> { [Words.RevisionId] = Words });
    }

    private static SequenceRenderPlan Plan(SequenceDocument document, SequenceMusicInput? music = null) =>
        new(document, new Dictionary<Guid, EditDocument>()) { Music = music };

    private static SequenceDocument Document(SequenceMusicMedia media, params AssemblyOperation[] operations)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mov", new string('0', 64), 0, (long)(Seconds * 1_000_000),
            [new(0, "video", new(1, 15_360), 0, (long)(Seconds * 15_360), null), new(1, "audio", new(1, Rate), 0, (long)(Seconds * Rate), Rate)]);
        var segment = SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Voz", 0, (decimal)Seconds,
            new(Words.RevisionId, Words.ContentHash, null, null, null), []), 0, true, false);
        var asset = new SequenceMusicAsset(Bed.AssetId, media, new("Tom", "Teste", "Uso de teste", "Sintético", new(2026, 12, 24), null, null, null, []));
        return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Tom", source, []), "Tom",
            SequenceAssembler.Apply(new(segment.EndFrame, SequenceAssembler.DefaultTracks, [segment]), operations, true, new Dictionary<int, AssemblySegment>(),
                new Dictionary<int, AssemblyTranscript>(), musicAssets: new Dictionary<int, SequenceMusicAsset> { [0] = asset }));
    }

    private async Task<double[]> SoundAsync(SequenceRenderPlan plan, string source, long from, long to, string? track = null)
    {
        var work = Directory.CreateDirectory(Path.Combine(folder, Guid.NewGuid().ToString("N"))).FullName;
        await renderer.RenderAsync(plan, null, new("audio", from, to, [], track, null, null), source, work, _ => Task.CompletedTask, default);
        return await DecodeAsync(Path.Combine(work, "audio.wav"));
    }

    private async Task<double[]> DecodeAsync(string path)
    {
        var output = Path.Combine(folder, "decoded.f32");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-y", "-i", path, "-vn", "-af", "pan=mono|c0=c1", "-f", "f32le", output], default);
        var bytes = await File.ReadAllBytesAsync(output);
        return Enumerable.Range(0, bytes.Length / 4).Select(i => (double)BinaryPrimitives.ReadSingleLittleEndian(bytes.AsSpan(i * 4))).ToArray();
    }

    private static double Rms(double[] samples, int from, int to) => Math.Sqrt(samples[(from * Frame)..(to * Frame)].Average(value => value * value));
    private static double Db(double ratio) => 20 * Math.Log10(ratio + 1e-12);

    /// <summary>1 for the same wave in the same place. The end is left out: the AAC does not always bring all of it back.</summary>
    private static double Match(double[] expected, double[] actual)
    {
        var length = Math.Min(expected.Length, actual.Length) - 2048;
        double both = 0, one = 0, other = 0;
        for (var i = 0; i < length; i++)
            (both, one, other) = (both + expected[i] * actual[i], one + expected[i] * expected[i], other + actual[i] * actual[i]);
        return both / Math.Sqrt(one * other);
    }

    public void Dispose() => Directory.Delete(folder, recursive: true);

    /// <summary>The real tools, asked for their version once: every review asks again, and here they cannot change in between.</summary>
    private sealed class SameTools(ProcessRunner real) : IExternalProcessRunner
    {
        private readonly Dictionary<string, ProcessResult> versions = [];

        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToArray();
            if (list is not ["-version"]) return await real.RunAsync(executable, list, ct, workingDirectory, timeout);
            return versions.TryGetValue(executable, out var known) ? known
                : versions[executable] = await real.RunAsync(executable, list, ct, workingDirectory, timeout);
        }

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            real.RunStreamingAsync(executable, arguments, onStandardOutput, onStandardError, ct, workingDirectory, timeout);
    }

    private sealed class Contexts(string path) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            return new(new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={path};Pooling=False").Options);
        }
    }
}
