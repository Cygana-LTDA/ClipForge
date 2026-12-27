using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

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
        using var folder = new TempFolder("clipforge-root-");
        var root = Path.Combine(folder.Path, "data");
        var paths = new AppPaths(root);
        Assert.Throws<InvalidOperationException>(() => paths.SafeUnderRoot(Path.Combine(root, "..", "outside.mp4")));
    }

    [Fact]
    public void Rendered_clip_path_is_grouped_by_project_name()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-paths-" + Guid.NewGuid());
        try
        {
            var paths = new AppPaths(Path.Combine(root, "data"));
            var output = paths.ClipOutput("Meu Projeto", 4, "Título: principal");
            Assert.Equal(Path.Combine(root, "Clips", "Meu Projeto", "004 - Título_ principal.mp4"), output);
            Assert.True(Directory.Exists(Path.Combine(root, "Clips", "Meu Projeto")));
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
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

    [Theory]
    [InlineData("https://www.twitch.tv/videos/123456789")]
    [InlineData("https://clips.twitch.tv/FriendlyClipSlug")]
    [InlineData("https://www.twitch.tv/clipforge/clip/FriendlyClipSlug")]
    public void Twitch_vods_and_clips_are_accepted(string url) => Assert.True(YoutubeDownloadService.IsSupportedTwitchUrl(url));

    [Theory]
    [InlineData("https://www.twitch.tv/clipforge")]
    [InlineData("https://example.com/videos/123456789")]
    public void Twitch_channels_and_external_urls_are_rejected(string url) => Assert.False(YoutubeDownloadService.IsSupportedTwitchUrl(url));

    [Theory]
    [InlineData("https://www.youtube.com/@clipforge")]
    [InlineData("https://youtube.com/channel/UC123")]
    [InlineData("https://www.youtube.com/c/ClipForge/videos")]
    [InlineData("@clipforge")]
    public void Youtube_channel_urls_are_accepted_separately(string url) => Assert.True(YoutubeChannelDiscoveryService.IsSupportedChannelUrl(url));

    [Theory]
    [InlineData("https://www.youtube.com/watch?v=abc")]
    [InlineData("https://youtu.be/abc")]
    [InlineData("https://example.com/@clipforge")]
    public void Video_and_external_urls_are_not_channel_urls(string url) => Assert.False(YoutubeChannelDiscoveryService.IsSupportedChannelUrl(url));
}

public sealed class YoutubeDownloadTests : IDisposable
{
    private readonly TempFolder folder = new("clipforge-service-");

    public void Dispose() => folder.Dispose();

    [Theory]
    [InlineData("https://www.instagram.com/reel/Df28ijgS5Zy/?dmpr=tracking", MediaProviders.Instagram)]
    [InlineData("https://instagram.com/studio/p/Example_123/", MediaProviders.Instagram)]
    [InlineData("https://www.tiktok.com/@studio/video/7234567890123456789", MediaProviders.TikTok)]
    [InlineData("https://vm.tiktok.com/Example2/", MediaProviders.TikTok)]
    [InlineData("https://vt.tiktok.com/Example2/", MediaProviders.TikTok)]
    [InlineData("https://www.tiktok.com/t/Example2/", MediaProviders.TikTok)]
    [InlineData("https://www.instagram.com/stories/studio/123", null)]
    [InlineData("https://www.instagram.com/reels/audio/123", null)]
    [InlineData("https://www.instagram.com.evil.test/reel/123", null)]
    [InlineData("https://www.instagram.com:8443/reel/123", null)]
    [InlineData("https://user@www.instagram.com/reel/123", null)]
    [InlineData("https://www.tiktok.com/@studio", null)]
    [InlineData("https://www.tiktok.com/@studio/photo/123", null)]
    [InlineData("https://vimeo.com/80945086", MediaProviders.Vimeo)]
    [InlineData("https://player.vimeo.com/video/80945086", MediaProviders.Vimeo)]
    [InlineData("https://www.dailymotion.com/video/x8u4jq7", MediaProviders.Dailymotion)]
    [InlineData("https://vimeo.com/channels/example", null)]
    [InlineData("https://www.dailymotion.com/playlist/x8u4jq7", null)]
    [InlineData("https://www.youtube.com:444/watch?v=YE7VzlLtp-4", null)]
    [InlineData("https://guest@vimeo.com/80945086", null)]
    public void Provider_detection_accepts_single_video_links(string url, string? expected) =>
        Assert.Equal(expected, YoutubeDownloadService.ProviderFor(url));

    [Fact]
    public async Task Instagram_metadata_allows_unknown_duration_and_uses_only_the_instagram_extractor()
    {
        const string url = "https://www.instagram.com/reel/Df28ijgS5Zy/";
        var json = """{"id":"Df28ijgS5Zy","duration":null,"view_count":null,"formats":[{"vcodec":"vp9","height":1080},{"vcodec":"h264","height":null}],"webpage_url":"https://example.test/video"}""";
        var runner = new StubProcessRunner((executable, _, _) => Task.FromResult(
            executable == "deno" ? new ProcessResult(0, "deno 2.5.0\n", "") : new ProcessResult(0, json, "")));

        var metadata = await CreateService(runner).GetMetadataAsync(url, default);

        Assert.Equal(MediaProviders.Instagram, metadata.Provider);
        Assert.Equal(0, metadata.DurationSeconds);
        Assert.Equal(url, metadata.WebpageUrl);
        Assert.Equal(["best", "1080p"], metadata.AvailableQualities);
        var lookup = Assert.Single(runner.Calls, call => call.Arguments.Contains("--use-extractors"));
        Assert.Contains("Instagram", lookup.Arguments);
    }

    [Fact]
    public async Task Collections_are_rejected_before_import()
    {
        var runner = new StubProcessRunner((executable, _, _) => Task.FromResult(executable == "deno"
            ? new ProcessResult(0, "deno 2.5.0\n", "")
            : new ProcessResult(0, """{"id":"post","entries":[{"id":"one"},{"id":"two"}]}""", "")));

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            CreateService(runner).GetMetadataAsync("https://www.instagram.com/p/post/", default));
    }

    [Fact]
    public async Task Audio_mode_prefers_an_audio_stream_and_promotes_mp3_from_its_own_staging_directory()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-audio-" + Guid.NewGuid());
        var jobId = Guid.NewGuid();
        var finalPath = Path.Combine(folder, "audio.mp3");
        var runner = new StubProcessRunner(
            (_, _, _) => Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", "")),
            streamWithCallbacks: (_, arguments, _, _, _) =>
            {
                var outputIndex = arguments.ToList().IndexOf("--output");
                var output = arguments[outputIndex + 1].Replace("%(ext)s", "mp3", StringComparison.Ordinal);
                Assert.Equal($"audio-{jobId:N}", Path.GetFileName(Path.GetDirectoryName(output)));
                File.WriteAllBytes(output, [0, 1, 2, 3]);
                return Task.FromResult(new ProcessResult(0, "", ""));
            });
        try
        {
            var service = CreateService(runner, new() { ["Youtube:DownloadTempRoot"] = Path.Combine(folder, "temp") });
            var path = await service.DownloadAudioToFileAsync(
                "https://www.tiktok.com/@studio/video/7234567890123456789", finalPath, jobId, _ => { }, default);

            Assert.Equal(finalPath, path);
            Assert.True(File.Exists(finalPath));
            Assert.Empty(Directory.GetDirectories(Path.Combine(folder, "temp")));
            var download = Assert.Single(runner.Calls, call => call.Arguments.Contains("--output"));
            Assert.Contains("TikTok,vm.tiktok", download.Arguments);
            Assert.Contains("bestaudio/best", download.Arguments);
            Assert.Contains("--extract-audio", download.Arguments);
            Assert.Contains("mp3", download.Arguments);
            Assert.DoesNotContain("--remux-video", download.Arguments);
        }
        finally { if (Directory.Exists(folder)) Directory.Delete(folder, true); }
    }

    [Fact]
    public void Historical_api_requests_default_to_video()
    {
        var request = JsonSerializer.Deserialize<YoutubeDownloadRequest>(
            """{"url":"https://youtu.be/abc123","quality":"720p","authorizationConfirmed":true,"authorizationType":"Uso próprio"}""",
            new JsonSerializerOptions(JsonSerializerDefaults.Web));

        Assert.NotNull(request);
        Assert.Equal(DownloadFormats.Video, request.Format);
    }

    [Fact]
    public void Downloaded_video_path_uses_the_configured_videos_directory()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-video-path-" + Guid.NewGuid());
        try
        {
            var paths = new AppPaths(Path.Combine(root, "data"));
            var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Youtube:DownloadDirectory"] = Path.Combine(root, "videos")
            }).Build();
            var storage = new DownloadedVideoStorage(paths, configuration);

            Assert.Equal(Path.Combine(root, "videos", "MX8wnu3xXeM.mp4"), storage.PathFor("MX8wnu3xXeM"));
            Assert.True(Directory.Exists(Path.Combine(root, "videos")));
            Assert.Throws<InvalidOperationException>(() => storage.PathFor(".."));
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }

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
    public async Task Twitch_metadata_uses_the_same_yt_dlp_pipeline_and_keeps_provider_identity()
    {
        var json = """{"id":"vod123","title":"VOD Twitch","duration":30,"webpage_url":"https://www.twitch.tv/videos/123456789","formats":[{"vcodec":"avc1.4d401f","height":720}]}""";
        var runner = new StubProcessRunner((executable, arguments, ct) => Task.FromResult(
            executable == "deno" ? new ProcessResult(0, "deno 2.5.0\n", "") : new ProcessResult(0, json, "")));

        var metadata = await CreateService(runner).GetMetadataAsync("https://www.twitch.tv/videos/123456789", default);

        Assert.Equal(MediaProviders.Twitch, metadata.Provider);
        Assert.Equal("VOD Twitch", metadata.Title);
        Assert.Contains(runner.Calls, call => call.Arguments.Contains("--skip-download"));
    }

    [Fact]
    public async Task Yt_dlp_errors_are_propagated()
    {
        var runner = new StubProcessRunner((executable, arguments, ct) => executable == "deno"
            ? Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", ""))
            : Task.FromException<ProcessResult>(new ProcessFailedException("yt-dlp", new(1, "", "vídeo indisponível"))));
        var failure = await Assert.ThrowsAsync<YtDlpException>(() => CreateService(runner).GetMetadataAsync("https://youtu.be/abc123", default));
        Assert.Contains("vídeo indisponível", Assert.IsType<ProcessFailedException>(failure.InnerException).Message);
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
    public async Task Twitch_hls_download_does_not_enable_the_throttling_reextractor()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-twitch-download-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        var runner = new StubProcessRunner(
            (_, _, _) => Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", "")),
            streamWithCallbacks: (_, arguments, _, _, _) =>
            {
                var output = DownloadOutputPath(arguments);
                Directory.CreateDirectory(Path.GetDirectoryName(output)!);
                File.WriteAllBytes(output, [0, 1, 2, 3]);
                return Task.FromResult(new ProcessResult(0, "", ""));
            });
        try
        {
            await CreateService(runner).DownloadAsync(
                "https://www.twitch.tv/videos/123456789", "1080p", folder, _ => { }, default);

            var download = Assert.Single(runner.Calls, call => call.Arguments.Contains("--output"));
            Assert.DoesNotContain("--throttled-rate", download.Arguments);
            Assert.Contains("m3u8:ffmpeg", download.Arguments);
            var concurrentFragmentsIndex = download.Arguments.ToList().IndexOf("--concurrent-fragments");
            Assert.True(concurrentFragmentsIndex >= 0);
            Assert.Equal("1", download.Arguments[concurrentFragmentsIndex + 1]);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Live_download_from_start_passes_the_experimental_flag_to_every_attempt()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-live-download-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        var runner = new StubProcessRunner(
            (_, _, _) => Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", "")),
            streamWithCallbacks: (_, arguments, _, _, _) =>
            {
                var output = DownloadOutputPath(arguments);
                Directory.CreateDirectory(Path.GetDirectoryName(output)!);
                File.WriteAllBytes(output, [0, 1, 2, 3]);
                return Task.FromResult(new ProcessResult(0, "", ""));
            });
        try
        {
            await CreateService(runner).DownloadAsync(
                "https://www.youtube.com/live/abc123", "1080p", folder, _ => { }, default, liveFromStart: true);

            var download = Assert.Single(runner.Calls, call => call.Arguments.Contains("--output"));
            Assert.Contains("--live-from-start", download.Arguments);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public void Historical_download_payload_defaults_live_from_start_to_false()
    {
        var payload = JsonSerializer.Deserialize<DownloadJobPayload>(
            """{"Url":"https://youtu.be/abc123","Quality":"720p","VideoId":"abc123"}""");

        Assert.NotNull(payload);
        Assert.False(payload.LiveFromStart);
    }

    [Fact]
    public void Structured_progress_json_is_parsed()
    {
        Assert.True(YoutubeDownloadService.TryParseProgress("""{"status":"downloading","downloaded_bytes":50,"total_bytes":200,"speed":1000.5,"eta":3,"_percent":25.0}""", out var progress));
        Assert.Equal(25, progress.Percent); Assert.Equal(1000.5, progress.SpeedBytesPerSecond); Assert.Equal(3, progress.EtaSeconds);
    }

    [Fact]
    public void Ffmpeg_hls_progress_is_converted_to_download_progress()
    {
        Assert.True(YoutubeDownloadService.TryParseFfmpegDuration(
            "Duration: 02:43:43.55, start: 62.033000, bitrate: 0 kb/s", out var duration));
        Assert.True(YoutubeDownloadService.TryParseFfmpegProgress(
            "frame= 5487 fps=463 q=-1.0 size=   79360KiB time=00:01:31.61 bitrate=7096.6kbits/s speed=7.73x elapsed=0:00:11.85",
            duration, out var progress));
        Assert.Equal("downloading", progress.Stage);
        Assert.InRange(progress.Percent, .9, 1);
        Assert.Equal(79_360L * 1024, progress.DownloadedBytes);
        Assert.True(progress.SpeedBytesPerSecond > 6_000_000);
        Assert.True(progress.EtaSeconds is > 1_000 and < 1_500);
    }

    [Fact]
    public void Phase_envelope_distinguishes_download_from_postprocessing()
    {
        Assert.True(YoutubeDownloadService.TryParseProgress(
            """{"phase":"download","progress":{"status":"finished","downloaded_bytes":200,"total_bytes":200,"_percent":100.0}}""", out var download));
        Assert.Equal("downloading", download.Stage);

        Assert.True(YoutubeDownloadService.TryParseProgress(
            """{"phase":"postprocess","progress":{"status":"started","postprocessor":"Merger"}}""", out var postprocess));
        Assert.Equal("postprocessing", postprocess.Stage); Assert.Equal(98, postprocess.Percent);
    }

    [Fact]
    public async Task Stalled_transfer_is_restarted_in_place_with_bounded_http_chunks()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-resume-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        var streamCalls = 0;
        var clock = new ManualClock();
        var runner = new StubProcessRunner(
            (_, _, _) => Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", "")),
            streamWithCallbacks: async (_, arguments, onOutput, onError, ct) =>
            {
                streamCalls++;
                if (streamCalls == 1)
                {
                    onOutput?.Invoke("""{"phase":"download","progress":{"status":"downloading","downloaded_bytes":72,"total_bytes":100,"_percent":72.0}}""");
                    clock.Advance(TimeSpan.FromSeconds(44));
                    Assert.False(ct.IsCancellationRequested);
                    clock.Advance(TimeSpan.FromSeconds(1));
                    Assert.True(ct.IsCancellationRequested);
                    await Task.Delay(Timeout.InfiniteTimeSpan, ct);
                }
                var output = DownloadOutputPath(arguments);
                Directory.CreateDirectory(Path.GetDirectoryName(output)!);
                File.WriteAllBytes(output, [0, 1, 2, 3]);
                onError?.Invoke("""{"phase":"postprocess","progress":{"status":"started","postprocessor":"Merger"}}""");
                return new ProcessResult(0, "", "");
            });
        var reported = new List<DownloadProgress>();
        try
        {
            var service = CreateService(runner, new()
            {
                ["Youtube:DownloadInactivityTimeoutSeconds"] = "45",
                ["Youtube:DownloadAttempts"] = "2"
            }, clock);

            var result = await service.DownloadAsync("https://youtu.be/abc123", "1080p", folder, reported.Add, default);

            Assert.Equal(Path.Combine(folder, "source.mp4"), result); Assert.Equal(2, streamCalls);
            Assert.Contains(reported, item => item.Stage == "retrying" && item.Percent == 72);
            Assert.Contains(reported, item => item.Stage == "postprocessing");
            var downloadCalls = runner.Calls.Where(call => call.Arguments.Contains("--http-chunk-size")).ToArray();
            Assert.Equal(2, downloadCalls.Length);
            var firstFormatIndex = downloadCalls[0].Arguments.ToList().IndexOf("--format");
            var retryFormatIndex = downloadCalls[1].Arguments.ToList().IndexOf("--format");
            Assert.True(firstFormatIndex >= 0 && retryFormatIndex >= 0);
            Assert.DoesNotContain("protocol=m3u8_native", downloadCalls[0].Arguments[firstFormatIndex + 1]);
            Assert.Contains("protocol=m3u8_native", downloadCalls[1].Arguments[retryFormatIndex + 1]);
            Assert.DoesNotContain("m3u8:ffmpeg", downloadCalls[0].Arguments);
            Assert.Contains("m3u8:ffmpeg", downloadCalls[1].Arguments);
            Assert.All(downloadCalls, call =>
            {
                Assert.True(call.Arguments.Contains("10M") && call.Arguments.Contains("--socket-timeout"));
                var throttledRateIndex = call.Arguments.ToList().IndexOf("--throttled-rate");
                Assert.True(throttledRateIndex >= 0);
                Assert.Equal("500K", call.Arguments[throttledRateIndex + 1]);
                var concurrentFragmentsIndex = call.Arguments.ToList().IndexOf("--concurrent-fragments");
                Assert.True(concurrentFragmentsIndex >= 0);
                Assert.Equal("4", call.Arguments[concurrentFragmentsIndex + 1]);
                var outputIndex = call.Arguments.ToList().IndexOf("--output");
                Assert.True(outputIndex >= 0);
                Assert.StartsWith(Path.GetTempPath(), call.Arguments[outputIndex + 1], StringComparison.OrdinalIgnoreCase);
                Assert.False(call.Arguments[outputIndex + 1].StartsWith(folder, StringComparison.OrdinalIgnoreCase));
            });
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Long_postprocessing_uses_its_own_timeout_instead_of_the_download_watchdog()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-postprocess-timeout-" + Guid.NewGuid());
        var destination = Path.Combine(folder, "videos", "abc123.mp4");
        Directory.CreateDirectory(folder);
        var streamCalls = 0;
        var clock = new ManualClock();
        var runner = new StubProcessRunner(
            (_, _, _) => Task.FromResult(new ProcessResult(0, "deno 2.5.0\n", "")),
            streamWithCallbacks: async (_, arguments, onOutput, onError, ct) =>
            {
                streamCalls++;
                onOutput?.Invoke("""{"phase":"download","progress":{"status":"finished","downloaded_bytes":100,"total_bytes":100,"_percent":100.0}}""");
                onError?.Invoke("""{"phase":"postprocess","progress":{"status":"started","postprocessor":"Merger"}}""");
                clock.Advance(TimeSpan.FromSeconds(899));                       // twenty times what a transfer may stay silent
                ct.ThrowIfCancellationRequested();
                await Task.Yield();
                var output = DownloadOutputPath(arguments);
                Directory.CreateDirectory(Path.GetDirectoryName(output)!);
                File.WriteAllBytes(output, [0, 1, 2, 3]);
                onError?.Invoke("""{"phase":"postprocess","progress":{"status":"finished","postprocessor":"Merger"}}""");
                return new ProcessResult(0, "", "");
            });
        try
        {
            var service = CreateService(runner, new()
            {
                ["Youtube:DownloadInactivityTimeoutSeconds"] = "45",
                ["Youtube:PostprocessInactivityTimeoutSeconds"] = "900",
                ["Youtube:DownloadAttempts"] = "1"
            }, clock);

            var result = await service.DownloadToFileAsync("https://youtu.be/abc123", "1080p", destination, _ => { }, default);

            Assert.Equal(destination, result);
            Assert.True(File.Exists(destination));
            Assert.Equal(1, streamCalls);
        }
        finally { Directory.Delete(folder, true); }
    }

    private static string DownloadOutputPath(IReadOnlyList<string> arguments)
    {
        var outputIndex = arguments.ToList().IndexOf("--output");
        Assert.True(outputIndex >= 0);
        return arguments[outputIndex + 1].Replace("%(ext)s", "mp4", StringComparison.Ordinal);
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

    private YoutubeDownloadService CreateService(IExternalProcessRunner runner, Dictionary<string, string?>? overrides = null, TimeProvider? clock = null)
    {
        var root = Path.Combine(folder.Path, Guid.NewGuid().ToString(), "data");
        var settings = new Dictionary<string, string?>
        {
            ["Youtube:Executable"] = "python",
            ["Youtube:UsePythonModule"] = "true",
            ["Youtube:JavascriptRuntime"] = "deno"
        };
        if (overrides is not null)
            foreach (var pair in overrides) settings[pair.Key] = pair.Value;
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(settings).Build();
        return new(runner, new AppPaths(root), configuration, clock: clock);
    }
}

public sealed class ChannelDiscoveryTests : IDisposable
{
    private readonly TempFolder folder = new("clipforge-discovery-service-");

    public void Dispose() => folder.Dispose();

    [Fact]
    public async Task Discovery_ordering_works_after_sqlite_materialization()
    {
        var file = Path.Combine(Path.GetTempPath(), $"clipforge-discovery-order-{Guid.NewGuid():N}.db");
        try
        {
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            await using var db = new AppDbContext(options); await db.Database.MigrateAsync();
            var channel = new MonitoredChannel { Id = Guid.NewGuid(), Creator = new Creator { Id = Guid.NewGuid(), Name = "Criador" }, Name = "Canal", ExternalChannelId = "UC-order", CanonicalUrl = "https://youtube.com/channel/UC-order" };
            db.DiscoveredMedia.AddRange(
                new DiscoveredMedia { Id = Guid.NewGuid(), MonitoredChannel = channel, ExternalMediaId = "older", Title = "Older", Url = "https://youtube.com/watch?v=older", Priority = 50, PublishedAt = DateTimeOffset.UtcNow.AddDays(-2) },
                new DiscoveredMedia { Id = Guid.NewGuid(), MonitoredChannel = channel, ExternalMediaId = "priority", Title = "Priority", Url = "https://youtube.com/watch?v=priority", Priority = 100, PublishedAt = DateTimeOffset.UtcNow.AddDays(-3) },
                new DiscoveredMedia { Id = Guid.NewGuid(), MonitoredChannel = channel, ExternalMediaId = "newer", Title = "Newer", Url = "https://youtube.com/watch?v=newer", Priority = 50, PublishedAt = DateTimeOffset.UtcNow.AddDays(-1) });
            await db.SaveChangesAsync();

            var materialized = await db.DiscoveredMedia.AsNoTracking().OrderByDescending(item => item.Priority).Take(500).ToListAsync();
            var ordered = DiscoveryOrdering.Order(materialized).Select(item => item.ExternalMediaId).ToArray();

            Assert.Equal(["priority", "newer", "older"], ordered);
        }
        finally { SqliteConnection.ClearAllPools(); if (File.Exists(file)) File.Delete(file); }
    }

    [Fact]
    public void Flat_playlist_lines_tolerate_missing_metadata_and_invalid_json()
    {
        Assert.True(YoutubeChannelDiscoveryService.TryParseFlatItem(
            """{"id":"abc","title":"Vídeo","channel_id":"UC1","channel":"Canal","url":"https://www.youtube.com/watch?v=abc"}""",
            "videos", out var item, out var channelId, out var channelName, out var canonical));
        Assert.Equal("abc", item.ExternalMediaId); Assert.Null(item.DurationSeconds); Assert.Equal("unknown", item.LiveStatus);
        Assert.Equal(DiscoveredMediaTypes.Video, item.MediaType); Assert.Equal("UC1", channelId); Assert.Equal("Canal", channelName);
        Assert.Equal("https://www.youtube.com/channel/UC1", canonical);
        Assert.False(YoutubeChannelDiscoveryService.TryParseFlatItem("not json", "videos", out _, out _, out _, out _));
    }

    [Fact]
    public async Task Missing_tab_keeps_valid_results_and_records_warning()
    {
        var json = """{"id":"video-1","title":"Válido","channel_id":"UC1","channel":"Canal","url":"https://www.youtube.com/watch?v=video-1","duration":700}""";
        var runner = new StubProcessRunner((_, arguments, _) => arguments.Any(a => a.EndsWith("/streams", StringComparison.Ordinal))
            ? Task.FromException<ProcessResult>(new InvalidOperationException("aba inexistente"))
            : Task.FromResult(new ProcessResult(0, json, "")));
        var service = CreateDiscoveryService(runner);

        var preview = await service.PreviewAsync("https://www.youtube.com/@canal", false, 30, default);

        Assert.Single(preview.Items); Assert.Equal("video-1", preview.Items[0].ExternalMediaId);
        Assert.Single(preview.Warnings); Assert.Contains("streams", preview.Warnings[0]);
        Assert.All(runner.Calls.Where(c => c.Executable == "python"), call => { Assert.Contains("--flat-playlist", call.Arguments); Assert.Contains("--playlist-end", call.Arguments); });
    }

    [Fact]
    public async Task Discovery_propagates_cancellation_without_network()
    {
        using var cancellation = new CancellationTokenSource(); cancellation.Cancel();
        var runner = new StubProcessRunner((_, _, ct) => Task.FromCanceled<ProcessResult>(ct));
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => CreateDiscoveryService(runner).PreviewAsync(
            "https://www.youtube.com/@canal", false, 30, cancellation.Token));
    }

    [Fact]
    public async Task Repeated_polls_upsert_without_starting_any_pipeline()
    {
        var file = Path.Combine(Path.GetTempPath(), $"clipforge-discovery-{Guid.NewGuid():N}.db");
        try
        {
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            Guid channelId;
            await using (var db = new AppDbContext(options))
            {
                await db.Database.MigrateAsync();
                var creator = new Creator { Id = Guid.NewGuid(), Name = "Criador" };
                var channel = new MonitoredChannel { Id = Guid.NewGuid(), Creator = creator, Name = "Canal", ExternalChannelId = "UC1", CanonicalUrl = "https://youtube.com/channel/UC1", NextPollAt = DateTimeOffset.UtcNow };
                channelId = channel.Id; db.MonitoredChannels.Add(channel); await db.SaveChangesAsync();
            }
            var source = new StubDiscoverySource([
                new("video-1", "https://youtube.com/watch?v=video-1", "Primeiro título", null, 900, DateTimeOffset.UtcNow, DiscoveredMediaTypes.Video, "not_live")]);
            var manager = new ChannelDiscoveryManager(new TestDbContextFactory(options), source, Options.Create(new DiscoveryOptions()), TimeProvider.System, NullLogger<ChannelDiscoveryManager>.Instance);

            await manager.PollAsync(channelId, true, default);
            source.Items = [new("video-1", "https://youtube.com/watch?v=video-1", "Título atualizado", null, 900, DateTimeOffset.UtcNow, DiscoveredMediaTypes.Video, "not_live")];
            await manager.PollAsync(channelId, true, default);

            await using var verification = new AppDbContext(options);
            var media = await verification.DiscoveredMedia.SingleAsync();
            Assert.Equal("Título atualizado", media.Title); Assert.Equal(100, media.Priority); Assert.Equal(2, await verification.DiscoveryPolls.CountAsync());
            Assert.False(await verification.Projects.AnyAsync()); Assert.False(await verification.Jobs.AnyAsync()); Assert.False(await verification.Clips.AnyAsync());
        }
        finally { SqliteConnection.ClearAllPools(); if (File.Exists(file)) File.Delete(file); }
    }

    [Fact]
    public async Task Failed_poll_is_audited_and_schedules_backoff()
    {
        var file = Path.Combine(Path.GetTempPath(), $"clipforge-backoff-{Guid.NewGuid():N}.db");
        try
        {
            var dbOptions = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            var channel = new MonitoredChannel { Id = Guid.NewGuid(), Creator = new Creator { Id = Guid.NewGuid(), Name = "Criador" }, Name = "Canal", ExternalChannelId = "UC2", CanonicalUrl = "https://youtube.com/channel/UC2", PollIntervalMinutes = 30 };
            await using (var db = new AppDbContext(dbOptions)) { await db.Database.MigrateAsync(); db.MonitoredChannels.Add(channel); await db.SaveChangesAsync(); }
            var source = new StubDiscoverySource([]) { Failure = new InvalidOperationException("feed indisponível") };
            var manager = new ChannelDiscoveryManager(new TestDbContextFactory(dbOptions), source, Options.Create(new DiscoveryOptions()), TimeProvider.System, NullLogger<ChannelDiscoveryManager>.Instance);

            await Assert.ThrowsAsync<InvalidOperationException>(() => manager.PollAsync(channel.Id, true, default));

            await using var verification = new AppDbContext(dbOptions);
            var stored = await verification.MonitoredChannels.SingleAsync(); var poll = await verification.DiscoveryPolls.SingleAsync();
            Assert.Equal(1, stored.ConsecutiveFailures); Assert.Contains("indisponível", stored.LastError); Assert.True(stored.NextPollAt > stored.LastAttemptAt?.AddMinutes(30));
            Assert.Equal("failed", poll.Status); Assert.Contains("indisponível", poll.ErrorMessage);
        }
        finally { SqliteConnection.ClearAllPools(); if (File.Exists(file)) File.Delete(file); }
    }

    private YoutubeChannelDiscoveryService CreateDiscoveryService(IExternalProcessRunner runner)
    {
        var root = Path.Combine(folder.Path, Guid.NewGuid().ToString(), "data");
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Youtube:Executable"] = "python",
            ["Youtube:UsePythonModule"] = "true"
        }).Build();
        var paths = new AppPaths(root);
        var youtube = new YoutubeDownloadService(runner, paths, configuration);
        return new(runner, paths, configuration, new StubHttpClientFactory(), youtube, Options.Create(new DiscoveryOptions()));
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

    [Fact]
    public async Task External_media_identity_prevents_duplicate_imports()
    {
        var file = Path.Combine(Path.GetTempPath(), $"clipforge-unique-import-{Guid.NewGuid():N}.db");
        try
        {
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            await using (var setup = new AppDbContext(options)) { await setup.Database.MigrateAsync(); }
            static Project Imported(string name) => new() { Id = Guid.NewGuid(), Name = name, OriginalFileName = "source.mp4", SourcePath = name + ".mp4", ExternalProvider = MediaProviders.Youtube, ExternalMediaId = "same-id" };
            await using (var first = new AppDbContext(options)) { first.Projects.Add(Imported("first")); await first.SaveChangesAsync(); }
            await using var second = new AppDbContext(options); second.Projects.Add(Imported("second"));
            await Assert.ThrowsAsync<DbUpdateException>(() => second.SaveChangesAsync());
        }
        finally { SqliteConnection.ClearAllPools(); if (File.Exists(file)) File.Delete(file); }
    }
}

public sealed class TranscriptRevisionTests
{
    [Fact]
    public async Task Small_word_timestamp_jitter_matches_core_tolerance_but_larger_regression_is_rejected()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-word-jitter-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "source.mp4");
            var acceptedJson = Path.Combine(folder, "accepted.json");
            var rejectedJson = Path.Combine(folder, "rejected.json");
            var srt = Path.Combine(folder, "transcript.srt");
            await File.WriteAllBytesAsync(source, [1, 2, 3, 4]);
            await File.WriteAllTextAsync(srt, "1\n00:00:00,000 --> 00:00:02,000\nFirst second\n");
            await File.WriteAllTextAsync(acceptedJson,
                """{"language":"en","duration":10,"wordTimestamps":true,"segments":[{"start":0,"end":2,"text":"First second","words":[{"start":1.0,"end":1.2,"text":"First"},{"start":0.99,"end":1.4,"text":"second"}]}]}""");
            await File.WriteAllTextAsync(rejectedJson,
                """{"language":"en","duration":10,"wordTimestamps":true,"segments":[{"start":0,"end":2,"text":"First second","words":[{"start":1.0,"end":1.2,"text":"First"},{"start":0.9,"end":1.4,"text":"second"}]}]}""");
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite("Data Source=:memory:").Options;
            var service = new TranscriptRevisionService(new TestDbContextFactory(options),
                new ConfigurationBuilder().Build(), NullLogger<TranscriptRevisionService>.Instance);
            var project = new Project { Id = Guid.NewGuid(), SourcePath = source, DurationSeconds = 10 };

            var accepted = await service.InspectAsync(project, Guid.NewGuid(), acceptedJson, srt, true, default);
            Assert.True(accepted.IsWordAnalysisCompatible);
            var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
                service.InspectAsync(project, Guid.NewGuid(), rejectedJson, srt, true, default));
            Assert.Contains("fora de ordem", error.Message, StringComparison.OrdinalIgnoreCase);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Migrations_upgrade_an_ensure_created_database()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-migration-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        var file = Path.Combine(folder, "legacy.db");
        try
        {
            await using (var connection = new SqliteConnection($"Data Source={file}"))
            {
                await connection.OpenAsync();
                await using var command = connection.CreateCommand();
                command.CommandText = """
                    CREATE TABLE "Projects" (
                        "Id" TEXT NOT NULL CONSTRAINT "PK_Projects" PRIMARY KEY,
                        "Name" TEXT NOT NULL, "OriginalFileName" TEXT NOT NULL, "SourcePath" TEXT NOT NULL,
                        "DurationSeconds" REAL NOT NULL, "Width" INTEGER NOT NULL, "Height" INTEGER NOT NULL,
                        "Fps" REAL NOT NULL, "VideoCodec" TEXT NOT NULL, "AudioCodec" TEXT NULL,
                        "HasAudio" INTEGER NOT NULL, "FileSizeBytes" INTEGER NOT NULL,
                        "OriginalCreator" TEXT NOT NULL, "SourceReference" TEXT NOT NULL,
                        "AuthorizationType" TEXT NOT NULL, "AuthorizationNotes" TEXT NOT NULL,
                        "TranscriptJsonPath" TEXT NULL, "TranscriptSrtPath" TEXT NULL, "CreatedAt" TEXT NOT NULL
                    );
                    """;
                await command.ExecuteNonQueryAsync();
            }

            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            await using var db = new AppDbContext(options);
            await db.Database.MigrateAsync();

            var migrations = (await db.Database.GetAppliedMigrationsAsync()).ToArray();
            Assert.Equal(db.Database.GetMigrations().ToArray(), migrations);
            Assert.Contains(migrations, id => id.EndsWith("_AddNarrativeProductionFoundation", StringComparison.Ordinal));
            Assert.False(await db.TranscriptRevisions.AnyAsync());
            Assert.False(await db.MonitoredChannels.AnyAsync());
            Assert.False(await db.AnalysisInferenceAttempts.AnyAsync());
        }
        finally { SqliteConnection.ClearAllPools(); Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Existing_transcripts_are_backfilled_and_legacy_words_are_rejected()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-revisions-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        var file = Path.Combine(folder, "revisions.db");
        try
        {
            var source = Path.Combine(folder, "source.mp4");
            var modernJson = Path.Combine(folder, "modern.json");
            var legacyJson = Path.Combine(folder, "legacy.json");
            var modernSrt = Path.Combine(folder, "modern.srt");
            var legacySrt = Path.Combine(folder, "legacy.srt");
            await File.WriteAllBytesAsync(source, [1, 2, 3, 4]);
            await File.WriteAllTextAsync(modernJson, """{"language":"en","duration":10,"wordTimestamps":true,"processing":{"model":"small.en","device":"cpu","computeType":"int8","cpuThreads":10,"batchSize":8},"segments":[{"start":0,"end":1,"text":"Hello","words":[{"start":0,"end":1,"text":"Hello","probability":0.99}]}]}""");
            await File.WriteAllTextAsync(legacyJson, """{"language":"en","duration":10,"segments":[{"start":0,"end":1,"text":"Hello"}]}""");
            await File.WriteAllTextAsync(modernSrt, "1\n00:00:00,000 --> 00:00:01,000\nHello\n");
            await File.WriteAllTextAsync(legacySrt, "1\n00:00:00,000 --> 00:00:01,000\nHello\n");

            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            await using (var db = new AppDbContext(options))
            {
                await db.Database.MigrateAsync();
                db.Projects.AddRange(
                    RevisionProject("Modern", source, modernJson, modernSrt),
                    RevisionProject("Legacy", source, legacyJson, legacySrt));
                await db.SaveChangesAsync();
            }

            var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Worker:WhisperModel"] = "small.en",
                ["Worker:Language"] = "en"
            }).Build();
            var service = new TranscriptRevisionService(new TestDbContextFactory(options), configuration, NullLogger<TranscriptRevisionService>.Instance);
            await service.BackfillExistingAsync(default);

            await using var verification = new AppDbContext(options);
            var revisions = await verification.TranscriptRevisions.Include(r => r.Project).OrderBy(r => r.Project.Name).ToListAsync();
            Assert.Equal(2, revisions.Count);
            var legacy = revisions[0]; var modern = revisions[1];
            Assert.Equal("Legacy", legacy.Project.Name); Assert.True(legacy.IsCurrent); Assert.False(legacy.IsWordAnalysisCompatible); Assert.Equal(0, legacy.WordCount);
            Assert.Contains("legada", legacy.IncompatibilityReason, StringComparison.OrdinalIgnoreCase);
            Assert.Equal("Modern", modern.Project.Name); Assert.True(modern.IsCurrent); Assert.True(modern.IsWordAnalysisCompatible); Assert.Equal(1, modern.WordCount);
            Assert.Equal("small.en", modern.Model);

            await Assert.ThrowsAsync<InvalidOperationException>(() => service.InspectAsync(
                legacy.Project, Guid.NewGuid(), legacyJson, legacySrt, true, default));
            Assert.Equal(2, await verification.TranscriptRevisions.CountAsync());
        }
        finally { SqliteConnection.ClearAllPools(); Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Promotion_keeps_old_revision_and_switches_the_current_pointer()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-promotion-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        var file = Path.Combine(folder, "promotion.db");
        try
        {
            var source = Path.Combine(folder, "source.mp4"); await File.WriteAllBytesAsync(source, [1, 2, 3, 4]);
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={file}").Options;
            var project = RevisionProject("Promotion", source, null!, null!);
            await using (var setup = new AppDbContext(options))
            {
                await setup.Database.MigrateAsync(); setup.Projects.Add(project); await setup.SaveChangesAsync();
            }
            var service = new TranscriptRevisionService(new TestDbContextFactory(options), new ConfigurationBuilder().Build(), NullLogger<TranscriptRevisionService>.Instance);
            var paths = new List<(string Json, string Srt)>();
            for (var index = 1; index <= 2; index++)
            {
                var json = Path.Combine(folder, $"revision-{index}.json"); var srt = Path.Combine(folder, $"revision-{index}.srt");
                await File.WriteAllTextAsync(json, $$"""{"language":"en","duration":10,"wordTimestamps":true,"segments":[{"start":0,"end":1,"text":"Word{{index}}","words":[{"start":0,"end":1,"text":"Word{{index}}"}]}]}""");
                await File.WriteAllTextAsync(srt, $"1\n00:00:00,000 --> 00:00:01,000\nWord{index}\n"); paths.Add((json, srt));
                await using var db = new AppDbContext(options);
                var trackedProject = await db.Projects.FindAsync(project.Id) ?? throw new InvalidOperationException();
                var revision = await service.InspectAsync(trackedProject, Guid.NewGuid(), json, srt, true, default);
                await TranscriptRevisionService.PromoteAsync(db, trackedProject, revision, default);
            }

            await using var verification = new AppDbContext(options);
            var revisions = (await verification.TranscriptRevisions.ToListAsync()).OrderBy(r => r.CreatedAt).ToList();
            var storedProject = await verification.Projects.FindAsync(project.Id);
            Assert.Equal(2, revisions.Count); Assert.Single(revisions, r => r.IsCurrent); Assert.False(revisions[0].IsCurrent); Assert.True(revisions[1].IsCurrent);
            Assert.Equal(paths[1].Json, storedProject!.TranscriptJsonPath); Assert.Equal(paths[1].Srt, storedProject.TranscriptSrtPath);
            Assert.All(paths, path => { Assert.True(File.Exists(path.Json)); Assert.True(File.Exists(path.Srt)); });
        }
        finally { SqliteConnection.ClearAllPools(); Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Failed_or_cancelled_revision_inspection_preserves_previous_revision_byte_for_byte()
    {
        var root = Path.Combine(Path.GetTempPath(), $"clipforge-revision-failure-{Guid.NewGuid():N}");
        Directory.CreateDirectory(root);
        try
        {
            var source = Path.Combine(root, "source.mp4");
            var currentJson = Path.Combine(root, "current.json");
            var currentSrt = Path.Combine(root, "current.srt");
            var invalidJson = Path.Combine(root, "invalid.json");
            var invalidSrt = Path.Combine(root, "invalid.srt");
            await File.WriteAllBytesAsync(source, [1, 2, 3, 4]);
            await File.WriteAllTextAsync(currentJson, "{\"stable\":true}");
            await File.WriteAllTextAsync(currentSrt, "stable srt");
            await File.WriteAllTextAsync(invalidJson, "{not-json");
            await File.WriteAllTextAsync(invalidSrt, "incomplete");
            var jsonBefore = await File.ReadAllBytesAsync(currentJson);
            var srtBefore = await File.ReadAllBytesAsync(currentSrt);

            var database = Path.Combine(root, "test.db");
            var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={database}").Options;
            var projectId = Guid.NewGuid();
            var revisionId = Guid.NewGuid();
            await using (var setup = new AppDbContext(options))
            {
                await setup.Database.MigrateAsync();
                setup.Projects.Add(new Project
                {
                    Id = projectId,
                    Name = "stable",
                    SourcePath = source,
                    DurationSeconds = 10,
                    TranscriptJsonPath = currentJson,
                    TranscriptSrtPath = currentSrt
                });
                setup.TranscriptRevisions.Add(new TranscriptRevision
                {
                    Id = revisionId,
                    ProjectId = projectId,
                    JsonPath = currentJson,
                    SrtPath = currentSrt,
                    ContentHash = "stable",
                    DurationSeconds = 10,
                    WordCount = 1,
                    IsCurrent = true,
                    IsWordAnalysisCompatible = true
                });
                await setup.SaveChangesAsync();
            }

            var service = new TranscriptRevisionService(new TestDbContextFactory(options),
                new ConfigurationBuilder().Build(), NullLogger<TranscriptRevisionService>.Instance);
            await using (var lookup = new AppDbContext(options))
            {
                var project = await lookup.Projects.AsNoTracking().SingleAsync();
                await Assert.ThrowsAnyAsync<Exception>(() =>
                    service.InspectAsync(project, Guid.NewGuid(), invalidJson, invalidSrt, true, default));
                using var cancellation = new CancellationTokenSource();
                cancellation.Cancel();
                await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                    service.InspectAsync(project, Guid.NewGuid(), invalidJson, invalidSrt, true, cancellation.Token));
            }

            Assert.Equal(jsonBefore, await File.ReadAllBytesAsync(currentJson));
            Assert.Equal(srtBefore, await File.ReadAllBytesAsync(currentSrt));
            await using var verification = new AppDbContext(options);
            var current = Assert.Single(await verification.TranscriptRevisions.Where(item => item.IsCurrent).ToListAsync());
            Assert.Equal(revisionId, current.Id);
            var projectAfter = await verification.Projects.SingleAsync();
            Assert.Equal(currentJson, projectAfter.TranscriptJsonPath);
            Assert.Equal(currentSrt, projectAfter.TranscriptSrtPath);
        }
        finally
        {
            SqliteConnection.ClearAllPools();
            Directory.Delete(root, true);
        }
    }

    private static Project RevisionProject(string name, string source, string json, string srt) => new()
    {
        Id = Guid.NewGuid(),
        Name = name,
        OriginalFileName = "source.mp4",
        SourcePath = source,
        DurationSeconds = 10,
        HasAudio = true,
        FileSizeBytes = 4,
        TranscriptJsonPath = json,
        TranscriptSrtPath = srt
    };
}

public sealed class TranscriptTests
{
    [Fact]
    public void Structured_transcription_progress_is_parsed()
    {
        Assert.True(TranscriptService.TryParseProgress(
            """{"type":"progress","stage":"transcribing","percent":42.75,"etaSeconds":180}""", out var progress));
        Assert.Equal("transcribing", progress.Stage);
        Assert.Equal(42.75, progress.Percent);
        Assert.Equal(180, progress.EtaSeconds);
        Assert.False(TranscriptService.TryParseProgress("not-json", out _));
    }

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
        Assert.All(parts, part => Assert.True(part.Text.Length <= 32));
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

    [Fact]
    public async Task Animated_ass_contains_word_highlights_title_badge_and_progress_motion()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-ass-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var transcript = Path.Combine(folder, "transcript.json");
            var ass = Path.Combine(folder, "clip.ass");
            await File.WriteAllTextAsync(transcript, JsonSerializer.Serialize(new TranscriptDocument("pt", 4,
                [new(0, 4, "Palavras em destaque", [new(0.2, 0.8, "Palavras"), new(0.9, 1.3, "em"), new(1.4, 2.2, "destaque")])], true)));

            Assert.True(await TranscriptService.CreateAnimatedClipAssAsync(transcript, ass, 0, 4, 3, "Título do corte", default));
            var content = await File.ReadAllTextAsync(ass);
            Assert.Contains("Style: Caption", content);
            Assert.Contains("\\kf", content);
            Assert.Contains("Título do corte", content);
            Assert.Contains("#03", content);
            Assert.Contains("\\p1", content);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Theory]
    [InlineData(CaptionStyles.Karaoke)]
    [InlineData(CaptionStyles.Minimal)]
    [InlineData(CaptionStyles.Tiktok)]
    [InlineData(CaptionStyles.Gaming)]
    [InlineData(CaptionStyles.MrBeast)]
    [InlineData(CaptionStyles.Clean)]
    public void Caption_presets_resolve_to_valid_visual_styles(string style)
    {
        var visual = CaptionStyles.Resolve(style, null);
        Assert.InRange(visual.FontSize, 32, 100);
        Assert.Matches("^#[0-9A-F]{6}$", visual.TextColor);
        Assert.Matches("^#[0-9A-F]{6}$", visual.HighlightColor);
        Assert.InRange(visual.PositionY, 1, 1919);
    }

    [Fact]
    public void Custom_caption_style_validates_and_normalizes_options()
    {
        var options = CaptionStyles.NormalizeOptions(CaptionStyles.Custom,
            new("Montserrat", "#abcdef", "#12AB34", 120, "center"));
        Assert.Equal("Montserrat", options.FontName);
        Assert.Equal("#ABCDEF", options.TextColor);
        Assert.Equal(100, options.FontSize);
        Assert.Equal("center", options.Position);
        Assert.Throws<ArgumentException>(() => CaptionStyles.Normalize("unknown"));
        Assert.Throws<ArgumentException>(() => CaptionStyles.NormalizeOptions(CaptionStyles.Custom, new("Arial{bad}")));
    }
}

public sealed class MediaIntegrationTests
{
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);

    [Fact]
    public async Task Generated_animated_ass_renders_with_ffmpeg()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-animated-render-" + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "source.mp4");
            var transcript = Path.Combine(folder, "transcript.json");
            var ass = Path.Combine(folder, "motion.ass");
            var output = Path.Combine(folder, "output.mp4");
            await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "color=size=320x180:duration=1.5", "-an", "-c:v", "libx264", source], default);
            await File.WriteAllTextAsync(transcript, JsonSerializer.Serialize(new TranscriptDocument("pt", 1.5,
                [new(0, 1.5, "Teste animado", [new(.1, .5, "Teste"), new(.6, 1.1, "animado")])], true)));
            await TranscriptService.CreateAnimatedClipAssAsync(transcript, ass, 0, 1.5, 1, "Título", default);

            await new MediaService(_runner).RenderVerticalAsync(source, output, 0, 1.4, ass, default);
            var media = new MediaService(_runner);
            var probe = await media.ProbeAsync(output, default);
            Assert.Equal(1080, probe.Width); Assert.Equal(1920, probe.Height);
            Assert.InRange(probe.Fps, 59, 61);
            var validation = await new RenderValidationService(media).ValidateAsync(
                output, 1.4, false, true, ass, CaptionStyles.Karaoke, null, default);
            Assert.True(validation.CaptionsValidated);
            Assert.Equal("h264", validation.VideoCodec);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Synthetic_video_renders_vertical_and_preserves_audio()
    {
        var folder = Path.Combine(Path.GetTempPath(), "ClipForge espaço ç " + Guid.NewGuid()); Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "vídeo origem.mp4"); var output = Path.Combine(folder, "corte final.mp4"); var waveform = Path.Combine(folder, "waveform.png");
            await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "2", "-c:v", "libx264", "-c:a", "aac", "-pix_fmt", "yuv420p", source], default);
            var media = new MediaService(_runner); var sourceProbe = await media.ProbeAsync(source, default);
            Assert.True(sourceProbe.HasVideo); Assert.True(sourceProbe.HasAudio); Assert.Equal(640, sourceProbe.Width);
            await media.RenderVerticalAsync(source, output, 0.2, 1.7, null, default);
            await media.GenerateWaveformAsync(source, waveform, default);
            var result = await media.ProbeAsync(output, default);
            Assert.Equal(1080, result.Width); Assert.Equal(1920, result.Height); Assert.True(result.HasAudio); Assert.Equal("h264", result.VideoCodec); Assert.Equal("aac", result.AudioCodec);
            Assert.True(new FileInfo(waveform).Length > 0);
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
    public async Task Silent_video_renders_with_subtitles_and_without_an_audio_track()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-silent-subtitles-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "silent.mp4");
            var subtitles = Path.Combine(folder, "captions.srt");
            var output = Path.Combine(folder, "rendered.mp4");
            await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i",
                "color=size=320x240:duration=1.5", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", source], default);
            await File.WriteAllTextAsync(subtitles,
                "1\n00:00:00,100 --> 00:00:01,000\nVisible subtitle\n", new UTF8Encoding(false));

            var media = new MediaService(_runner);
            await media.RenderVerticalAsync(source, output, 0, 1.2, subtitles, default);
            var result = await media.ProbeAsync(output, default);

            Assert.Equal(1080, result.Width);
            Assert.Equal(1920, result.Height);
            Assert.False(result.HasAudio);
            Assert.Equal("h264", result.VideoCodec);
        }
        finally
        {
            Directory.Delete(folder, true);
        }
    }

    [Fact]
    public async Task Caption_render_uses_the_same_mobile_safe_style_in_manual_and_edit_flows()
    {
        var runner = new StubProcessRunner((_, _, _) => Task.FromResult(new ProcessResult(0, "", "")));
        var media = new MediaService(runner);
        await media.RenderVerticalAsync("source.mp4", "manual.mp4", 0, 2, "captions.srt", default);
        var document = new EditDocument(1, 0, 2, new(), new(), new(true, [new("cue-1", 0, 1, "Caption")]));
        await media.RenderEditAsync("source.mp4", "edited.mp4", document, "captions.srt", false, default);

        Assert.Equal(2, runner.Calls.Count);
        foreach (var call in runner.Calls)
        {
            var filter = call.Arguments[Array.IndexOf(call.Arguments.ToArray(), "-filter_complex") + 1];
            Assert.Contains("FontSize=8.25", filter);
            Assert.Contains("Outline=0.55", filter);
            Assert.Contains("MarginL=32,MarginR=32,MarginV=63", filter);
        }
    }

    [Fact]
    public async Task Edit_document_drives_layout_volume_fades_and_caption_render()
    {
        var folder = Path.Combine(Path.GetTempPath(), "clipforge-edit-render-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        try
        {
            var source = Path.Combine(folder, "source.mp4");
            var subtitles = Path.Combine(folder, "captions.srt");
            var output = Path.Combine(folder, "edited.mp4");
            await _runner.RunAsync("ffmpeg", ["-y", "-v", "error", "-f", "lavfi", "-i",
                "testsrc2=size=640x360:rate=25", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                "-t", "2", "-c:v", "libx264", "-c:a", "aac", "-pix_fmt", "yuv420p", source], default);
            await TranscriptService.WriteSrtAsync(subtitles, [new TranscriptSegment(.1, 1, "Edited subtitle")], default);
            var document = new EditDocument(1, .2, 1.7, new(1.15, .2, -.1), new(.7, .2, .2),
                new(true, [new("cue-1", .1, 1, "Edited subtitle")]));

            var media = new MediaService(_runner);
            await media.RenderEditAsync(source, output, document, subtitles, true, default);
            var result = await media.ProbeAsync(output, default);

            Assert.Equal(1080, result.Width);
            Assert.Equal(1920, result.Height);
            Assert.True(result.HasAudio);
            Assert.InRange(result.DurationSeconds, 1.3, 1.7);
        }
        finally { Directory.Delete(folder, true); }
    }

    [Fact]
    public async Task Ffmpeg_errors_are_reported() => await Assert.ThrowsAsync<ProcessFailedException>(() => _runner.RunAsync("ffmpeg", ["-v", "error", "-i", "arquivo-que-nao-existe.mp4", "-f", "null", "-"], default));

    [Theory]
    [InlineData(1, "código 1)")]
    [InlineData(-1, "código -1)")]
    [InlineData(unchecked((int)0xC0000005), "código 0xC0000005)")]
    public void A_process_that_dies_without_an_error_line_still_says_how_it_ended(int code, string expected) =>
        Assert.Contains(expected, new ProcessFailedException("ffmpeg", new(code, "", "")).Message);
}

file sealed class StubProcessRunner(
    Func<string, IReadOnlyList<string>, CancellationToken, Task<ProcessResult>> run,
    Func<string, IReadOnlyList<string>, CancellationToken, Task<ProcessResult>>? stream = null,
    Func<string, IReadOnlyList<string>, Action<string>?, Action<string>?, CancellationToken, Task<ProcessResult>>? streamWithCallbacks = null) : IExternalProcessRunner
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
        return streamWithCallbacks is null
            ? (stream ?? run)(executable, materialized, ct)
            : streamWithCallbacks(executable, materialized, onStandardOutput, onStandardError, ct);
    }
}

file sealed class TestDbContextFactory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
{
    public AppDbContext CreateDbContext() => new(options);
    public Task<AppDbContext> CreateDbContextAsync(CancellationToken cancellationToken = default) => Task.FromResult(CreateDbContext());
}

file sealed class StubDiscoverySource(IReadOnlyList<DiscoveredMediaPreviewDto> items) : IChannelDiscoverySource
{
    public IReadOnlyList<DiscoveredMediaPreviewDto> Items { get; set; } = items;
    public Exception? Failure { get; set; }
    public Task<ChannelPreviewDto> PreviewAsync(string url, bool includeShorts, int limit, CancellationToken ct)
    {
        if (Failure is not null) return Task.FromException<ChannelPreviewDto>(Failure);
        return Task.FromResult(new ChannelPreviewDto(MediaProviders.Youtube, "UC", url, "Canal", Items, []));
    }
    public Task<IReadOnlyList<DiscoveredMediaPreviewDto>> ReadFeedAsync(string externalChannelId, CancellationToken ct)
        => Failure is null ? Task.FromResult(Items) : Task.FromException<IReadOnlyList<DiscoveredMediaPreviewDto>>(Failure);
}

file sealed class StubHttpClientFactory : IHttpClientFactory
{
    public HttpClient CreateClient(string name) => new(new HttpClientHandler());
}
