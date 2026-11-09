using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class ValidationTests
{
    [Theory]
    [InlineData(".mp4")]
    [InlineData(".MOV")]
    [InlineData(".mkv")]
    public void Allowed_video_extensions_are_accepted(string extension) => Assert.Contains(extension, ProjectValidation.AllowedExtensions);

    [Theory]
    [InlineData(-1, 10, 100)]
    [InlineData(10, 10, 100)]
    [InlineData(11, 10, 100)]
    [InlineData(0, 101, 100)]
    [InlineData(0, 181, 500)]
    public void Invalid_intervals_are_rejected(double start, double end, double duration) => Assert.NotNull(ProjectValidation.ValidateInterval(start, end, duration));

    [Fact]
    public void Valid_interval_is_accepted() => Assert.Null(ProjectValidation.ValidateInterval(2.5, 42.2, 100));

    [Fact]
    public void Paths_cannot_escape_storage_root()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-root-" + Guid.NewGuid());
        var paths = new AppPaths(root);
        Assert.Throws<InvalidOperationException>(() => paths.SafeUnderRoot(Path.Combine(root, "..", "outside.mp4")));
    }

    [Theory]
    [InlineData("https://www.youtube.com/watch?v=qgnDbQ1aM54")]
    [InlineData("https://youtu.be/qgnDbQ1aM54")]
    [InlineData("https://www.youtube.com/shorts/qgnDbQ1aM54")]
    public void Youtube_video_urls_are_accepted(string url) => Assert.True(YoutubeDownloadService.IsSupportedYoutubeUrl(url));

    [Theory]
    [InlineData("https://example.com/watch?v=qgnDbQ1aM54")]
    [InlineData("https://www.youtube.com/playlist?list=abc")]
    [InlineData("not-a-url")]
    public void Non_video_urls_are_rejected(string url) => Assert.False(YoutubeDownloadService.IsSupportedYoutubeUrl(url));
}

public sealed class YoutubeDownloadTests
{
    [Fact]
    public async Task Metadata_is_read_from_yt_dlp_json_without_downloading()
    {
        var json = """{"id":"abc123","title":"Título","duration":125.5,"thumbnail":"https://img.test/thumb.jpg","uploader":"Canal","webpage_url":"https://www.youtube.com/watch?v=abc123","formats":[{"vcodec":"avc1.4d401f","height":720},{"vcodec":"none","height":null}]}""";
        var runner = new StubProcessRunner((executable, arguments, ct) => Task.FromResult(
            executable == "deno" ? new ProcessResult(0, "deno 2.5.0\n", "") : new ProcessResult(0, json, "")));
        var service = CreateService(runner);

        var metadata = await service.GetMetadataAsync("https://youtu.be/abc123", default);

        Assert.Equal("Título", metadata.Title); Assert.Equal(125.5, metadata.DurationSeconds);
        Assert.Equal("Canal", metadata.Uploader); Assert.Contains("720p", metadata.AvailableQualities);
        Assert.Contains(runner.Calls, call => call.Arguments.Contains("--skip-download") && call.Arguments.Contains("--dump-single-json"));
    }

    [Fact]
    public async Task Yt_dlp_errors_are_propagated()
    {
        var runner = new StubProcessRunner((executable, arguments, ct) => executable == "deno"
            ? Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", ""))
            : Task.FromException<ProcessResult>(new ProcessFailedException("yt-dlp", new(1, "", "vídeo indisponível"))));
        await Assert.ThrowsAsync<ProcessFailedException>(() => CreateService(runner).GetMetadataAsync("https://youtu.be/abc123", default));
    }

    [Fact]
    public async Task Download_honors_cancellation()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-cancel-" + Guid.NewGuid());
        var runner = new StubProcessRunner((executable, arguments, ct) => Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", "")),
            async (_, _, ct) => { await Task.Delay(Timeout.InfiniteTimeSpan, ct); return new ProcessResult(0, "", ""); });
        using var cancellation = new CancellationTokenSource(TimeSpan.FromMilliseconds(50));
        try
        {
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() => CreateService(runner).DownloadAsync(
                "https://youtu.be/abc123", "720p", folder, _ => { }, cancellation.Token));
        }
        finally { if (Directory.Exists(folder)) Directory.Delete(folder, true); }
    }

    [Fact]
    public void Structured_progress_json_is_parsed()
    {
        Assert.True(YoutubeDownloadService.TryParseProgress("""{"status":"downloading","downloaded_bytes":50,"total_bytes":200,"speed":1000.5,"eta":3,"_percent":25.0}""", out var progress));
        Assert.Equal(25, progress.Percent); Assert.Equal(1000.5, progress.SpeedBytesPerSecond); Assert.Equal(3, progress.EtaSeconds);
    }

    [Fact]
    public async Task Downloaded_mp4_is_accepted_by_the_existing_transcription_pipeline()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-download-pipeline-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "source.mp4");
            var process = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            await process.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "color=size=320x180:duration=1", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-c:v", "libx264", "-c:a", "aac", "-pix_fmt", "yuv420p", source], default);
            var probe = await new MediaService(process).ProbeAsync(source, default);
            var projectId = Guid.NewGuid();
            var project = new Project { Id = projectId, SourcePath = source, OriginalFileName = "abc123.mp4", HasAudio = probe.HasAudio, VideoCodec = probe.VideoCodec, AudioCodec = probe.AudioCodec };
            var transcription = Job.Create(JobKinds.Transcribe, projectId);
            Assert.True(project.HasAudio); Assert.Equal("h264", project.VideoCodec); Assert.Equal(project.Id, transcription.ProjectId);
        }
        finally { Directory.Delete(folder, true); }
    }

    private static YoutubeDownloadService CreateService(IExternalProcessRunner runner)
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-service-" + Guid.NewGuid(), "data");
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Youtube:Executable"] = "python", ["Youtube:UsePythonModule"] = "true", ["Youtube:JavascriptRuntime"] = "deno"
        }).Build();
        return new(runner, new AppPaths(root), configuration);
    }
}

public sealed class PersistenceTests
{
    [Fact]
    public async Task Project_is_persisted_in_sqlite()
    {
        var file = Path.Combine(Path.GetTempPath(), $"clipforge-{Guid.NewGuid():N}.db");
        try
        {
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            await using (var db = new AppDbContext(options))
            {
                await db.Database.EnsureCreatedAsync();
                db.Projects.Add(new Project { Id = Guid.NewGuid(), Name = "Persistência", SourcePath = "video.mp4", OriginalFileName = "video.mp4" });
                await db.SaveChangesAsync();
            }
            await using (var db = new AppDbContext(options)) Assert.Equal("Persistência", (await db.Projects.SingleAsync()).Name);
        }
        finally { SqliteConnection.ClearAllPools(); if (File.Exists(file)) File.Delete(file); }
    }
}

public sealed class TranscriptTests
{
    [Fact]
    public void Srt_has_expected_format_and_utf8_text()
    {
        var srt = TranscriptService.BuildSrt([new TranscriptSegment(1.25, 3.5, "Olá, ClipForge!")]);
        Assert.Contains("00:00:01,250 --> 00:00:03,500", srt);
        Assert.Contains("Olá, ClipForge!", srt);
    }

    [Fact]
    public async Task Clip_subtitles_are_trimmed_and_shifted()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge srt " + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var jsonPath = Path.Combine(folder, "transcript.json"); var srtPath = Path.Combine(folder, "clip.srt");
            await File.WriteAllTextAsync(jsonPath, JsonSerializer.Serialize(new TranscriptDocument("pt", 20, [new(8, 12, "Antes e depois"), new(14, 16, "Dentro")])));
            Assert.True(await TranscriptService.CreateClipSrtAsync(jsonPath, srtPath, 10, 15, default));
            var text = await File.ReadAllTextAsync(srtPath);
            Assert.Contains("00:00:00,000 --> 00:00:02,000", text);
            Assert.Contains("00:00:04,000 --> 00:00:05,000", text);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public void Long_segments_are_split_without_losing_timing()
    {
        var parts = TranscriptService.SplitForCaptions(new TranscriptSegment(2, 8, "Uma legenda longa deve ser dividida em blocos menores para continuar legível no celular"), 30).ToArray();
        Assert.True(parts.Length >= 3);
        Assert.All(parts, part => Assert.True(part.Text.Length <= 30));
        Assert.Equal(2, parts[0].Start); Assert.Equal(8, parts[^1].End);
        Assert.Equal(parts[0].End, parts[1].Start);
    }

    [Fact]
    public void Default_caption_chunks_keep_multiple_short_words_together()
    {
        var parts = TranscriptService.SplitForCaptions(new TranscriptSegment(0, 5, "Estas palavras curtas devem aparecer juntas na legenda vertical")).ToArray();
        Assert.Contains(' ', parts[0].Text);
        Assert.All(parts, part => Assert.True(part.Text.Length <= 38));
    }

    [Fact]
    public void Word_timestamps_create_captions_without_stretching_over_silence()
    {
        var captions = TranscriptService.BuildCaptionsFromWords([
            new TranscriptWord(0.1, 0.4, "These"), new TranscriptWord(0.4, 0.8, "words"),
            new TranscriptWord(9, 9.4, "continue")]).ToArray();
        Assert.Equal(2, captions.Length);
        Assert.Equal(new TranscriptSegment(0.1, 0.8, "These words"), captions[0]);
        Assert.Equal(new TranscriptSegment(9, 9.4, "continue"), captions[1]);
    }

    [Fact]
    public void Legacy_single_word_caption_is_capped_at_five_seconds()
    {
        var caption = TranscriptService.SplitForCaptions(new TranscriptSegment(10, 40, "Nolan!")).Single();
        Assert.Equal(10, caption.Start); Assert.Equal(15, caption.End);
    }

    [Fact]
    public void Word_joining_repairs_punctuation_spacing()
    {
        var text = TranscriptService.JoinWords([new(0, 0.1, "$100"), new(0.1, 0.2, ",000"), new(0.2, 0.3, "world"), new(0.3, 0.4, "-class")]);
        Assert.Equal("$100,000 world-class", text);
    }

    [Fact]
    public void Caption_never_starts_with_attached_punctuation()
    {
        var captions = TranscriptService.BuildCaptionsFromWords([new(0, 1, new string('A', 38)), new(1, 1.1, "-class")]).ToArray();
        Assert.Single(captions); Assert.EndsWith("-class", captions[0].Text);
    }
}

public sealed class MediaIntegrationTests
{
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);

    [Fact]
    public async Task Synthetic_video_renders_vertical_and_preserves_audio()
    {
        var folder = Path.Combine(Path.GetTempPath(), "ClipForge espaço ç " + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "vídeo origem.mp4"); var output = Path.Combine(folder, "corte final.mp4");
            await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "2", "-c:v", "libx264", "-c:a", "aac", "-pix_fmt", "yuv420p", source], default);
            var media = new MediaService(_runner); var sourceProbe = await media.ProbeAsync(source, default);
            Assert.True(sourceProbe.HasVideo); Assert.True(sourceProbe.HasAudio); Assert.Equal(640, sourceProbe.Width);
            await media.RenderVerticalAsync(source, output, 0.2, 1.7, null, default);
            var result = await media.ProbeAsync(output, default);
            Assert.Equal(1080, result.Width); Assert.Equal(1920, result.Height); Assert.True(result.HasAudio); Assert.Equal("h264", result.VideoCodec); Assert.Equal("aac", result.AudioCodec);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Video_without_audio_is_detected()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-noaudio-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "silent.mp4");
            await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "color=size=320x240:duration=1", "-an", "-c:v", "libx264", source], default);
            Assert.False((await new MediaService(_runner).ProbeAsync(source, default)).HasAudio);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Ffmpeg_errors_are_reported() => await Assert.ThrowsAsync<ProcessFailedException>(() => _runner.RunAsync("ffmpeg", ["-v", "error", "-i", "arquivo-que-nao-existe.mp4", "-f", "null", "-"], default));
}

file sealed class StubProcessRunner(
    Func<string, IReadOnlyList<string>, CancellationToken, Task<ProcessResult>> run,
    Func<string, IReadOnlyList<string>, CancellationToken, Task<ProcessResult>>? stream = null) : IExternalProcessRunner
{
    public List<(string Executable, IReadOnlyList<string> Arguments)> Calls { get; } = [];

    public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
    {
        var materialized = arguments.ToArray(); Calls.Add((executable, materialized));
        return run(executable, materialized, ct);
    }

    public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
        Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
    {
        var materialized = arguments.ToArray(); Calls.Add((executable, materialized));
        return (stream ?? run)(executable, materialized, ct);
    }
}
