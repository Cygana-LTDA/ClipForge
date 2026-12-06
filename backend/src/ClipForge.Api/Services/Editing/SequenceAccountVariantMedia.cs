using System.Globalization;
using System.Text.Json;
using ClipForge.Api.Services.Publication;

namespace ClipForge.Api.Services.Editing;

internal sealed class SequenceAccountVariantMedia(IExternalProcessRunner processes)
{
    private static readonly HashSet<string> ContainerTags =
        new(StringComparer.Ordinal) { "major_brand", "minor_version", "compatible_brands", "encoder" };
    private static readonly TimeSpan ProcessTimeout = TimeSpan.FromMinutes(2);

    internal async Task<SequenceVariantStream[]> CopyMovieAsync(string folder, FileStream movie, SequenceVariantPlan plan,
        CancellationToken ct)
    {
        var tagged = plan.Mp4Tags.Count != 0;
        const string snapshot = "approved.mp4";
        var input = Path.Combine(folder, tagged ? snapshot : SequenceVariantRequest.MovieName);
        await using (var copy = new FileStream(input, FileMode.CreateNew, FileAccess.Write, FileShare.None, 128 * 1024, useAsync: true))
            await movie.CopyToAsync(copy, ct);
        var verifiedCopy = await DescribeAsync(folder, Path.GetFileName(input), "video/mp4", ct);
        if (verifiedCopy.Sha256 != plan.Movie.Artifact.Sha256 || verifiedCopy.Bytes != plan.Movie.Artifact.Bytes)
            throw new SequenceMediaException("A cópia local não corresponde ao MP4 aprovado.");
        if (!tagged) return [];

        // Snapshot the opened stream so FFmpeg consumes the same verified bytes even if a file is
        // moved or replaced between hash verification and the subprocess opening its input path.
        var arguments = new List<string> { "-protocol_whitelist", "file", "-i", snapshot, "-map", "0:v", "-map", "0:a",
            "-map_metadata", "-1", "-map_metadata:s", "-1", "-map_chapters", "-1", "-c", "copy",
            "-movflags", "+faststart+use_metadata_tags" };
        foreach (var (key, value) in plan.Mp4Tags)
            arguments.AddRange(["-metadata", $"{key}={value}"]);
        arguments.Add(SequenceVariantRequest.MovieName);

        var before = await ProbeMovieAsync(folder, snapshot, ct);
        await FfmpegAsync(folder, arguments, ct);
        var after = await ProbeMovieAsync(folder, SequenceVariantRequest.MovieName, ct);
        if (!before.Streams.SequenceEqual(after.Streams) || !before.State.SequenceEqual(after.State))
            throw new SequenceMediaException("As propriedades ou os dados dos streams mudaram no remux.");
        if (!after.Tags.OrderBy(pair => pair.Key, StringComparer.Ordinal).SequenceEqual(
                plan.Mp4Tags.OrderBy(pair => pair.Key, StringComparer.Ordinal)))
            throw new SequenceMediaException("As tags lidas pelo ffprobe diferem dos valores confirmados.");
        File.Delete(input);
        return after.Streams;
    }

    internal async Task CaptureCoverAsync(string folder, long frame, CancellationToken ct)
    {
        // These are constant-rate exports. Seek just before the chosen frame's presentation timestamp
        // so a rounding difference does not advance to its successor during accurate seek.
        var timestamp = (Math.Max(0m, frame - .05m) / SequenceRenderPlan.Fps).ToString("0.000000", CultureInfo.InvariantCulture);
        await FfmpegAsync(folder, ["-protocol_whitelist", "file", "-ss", timestamp, "-i", SequenceVariantRequest.MovieName,
            "-map", "0:v:0", "-an", "-frames:v", "1", "-vf", "scale=540:960:flags=lanczos", "-threads:v", "1",
            "-map_metadata", "-1", "-c:v", "png", "-update", "1", SequenceVariantRequest.CoverName], ct);
        using var probe = await ProbeAsync(folder, SequenceVariantRequest.CoverName, "stream=codec_name,width,height", ct);
        if (!probe.RootElement.TryGetProperty("streams", out var streams) || streams.GetArrayLength() != 1 ||
            streams[0].GetProperty("codec_name").GetString() != "png" ||
            streams[0].GetProperty("width").GetInt32() != 540 || streams[0].GetProperty("height").GetInt32() != 960)
            throw new SequenceMediaException("O FFmpeg não produziu a capa vertical no quadro solicitado.");
    }

    internal static async Task<PublicationManifestEntry> DescribeAsync(string folder, string name, string type, CancellationToken ct)
    {
        var artifact = await SequenceReviewService.DescribeArtifactAsync(Path.Combine(folder, name), name, type, ct);
        return new(artifact.Name, artifact.ContentType, artifact.Bytes, artifact.Sha256);
    }

    private async Task<MovieProbe> ProbeMovieAsync(string folder, string name, CancellationToken ct)
    {
        using var info = await ProbeAsync(folder, name,
            "stream=codec_type,codec_name,extradata_hash,profile,level,pix_fmt,width,height,sample_aspect_ratio,field_order," +
            "color_range,color_space,color_transfer,color_primaries,avg_frame_rate,r_frame_rate,time_base,start_pts,duration_ts," +
            "nb_frames,sample_rate,channels,channel_layout:stream_side_data:format_tags", ct);
        var streams = info.RootElement.GetProperty("streams").EnumerateArray().ToArray();
        if (streams.Length != 2 || streams[0].GetProperty("codec_type").GetString() != "video" ||
            streams[1].GetProperty("codec_type").GetString() != "audio")
            throw new SequenceMediaException("A exportação deve conter um stream de vídeo e um de áudio.");
        var hashes = await FfmpegAsync(folder, ["-protocol_whitelist", "file", "-i", name, "-map", "0:v", "-map", "0:a",
            "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-"], ct);
        var lines = hashes.StandardOutput.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (lines.Length != 2) throw new SequenceMediaException("O FFmpeg não identificou os hashes dos streams esperados.");
        var identities = new[]
        {
            StreamIdentity(streams[0], lines[0], "0,v,SHA256=", "video"),
            StreamIdentity(streams[1], lines[1], "1,a,SHA256=", "audio")
        };
        var tags = new Dictionary<string, string>(StringComparer.Ordinal);
        if (info.RootElement.GetProperty("format").TryGetProperty("tags", out var formatTags))
            foreach (var tag in formatTags.EnumerateObject())
                if (!ContainerTags.Contains(tag.Name)) tags.Add(tag.Name, tag.Value.GetString()!);
        return new(identities, streams.Select(stream => stream.GetRawText()).ToArray(), tags);
    }

    private static SequenceVariantStream StreamIdentity(JsonElement stream, string line, string prefix, string kind)
    {
        if (!line.StartsWith(prefix, StringComparison.Ordinal) || line.Length != prefix.Length + 64 ||
            line.AsSpan(prefix.Length).ContainsAnyExcept("0123456789abcdef"))
            throw new SequenceMediaException("O FFmpeg retornou um hash de stream inválido.");
        return new(kind, stream.GetProperty("codec_name").GetString()!, line[prefix.Length..]);
    }

    private async Task<JsonDocument> ProbeAsync(string folder, string name, string entries, CancellationToken ct)
    {
        var output = await processes.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-show_data_hash",
            "sha256", "-show_entries", entries, "-of", "json", name], ct, folder, ProcessTimeout);
        return JsonDocument.Parse(output.StandardOutput);
    }

    private Task<ProcessResult> FfmpegAsync(string folder, IEnumerable<string> arguments, CancellationToken ct) =>
        processes.RunAsync("ffmpeg", new[] { "-hide_banner", "-v", "error", "-nostdin", "-n" }.Concat(arguments),
            ct, folder, ProcessTimeout);

    private sealed record MovieProbe(SequenceVariantStream[] Streams, string[] State, Dictionary<string, string> Tags);
}
