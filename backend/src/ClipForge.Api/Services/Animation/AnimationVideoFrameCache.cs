using System.Collections.Concurrent;
using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Core;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Services.Animation;

/// <summary>What the Studio Player puts in <c>environment.assets</c>: the boot assets of the runtime contract, with API URLs.</summary>
/// <param name="Data">The parsed animation, only for <c>lottie</c>: the runtime takes it from the boot, never from the URL.</param>
public sealed record AnimationPlayerAsset(string Kind, string Url, AnimationPlayerFrames? Frames, JsonElement? Data = null);

/// <summary><c>BootVideoFrames</c> for the Player: <see cref="UrlPattern"/> has one <c>%06d</c> token (the frame route).</summary>
public sealed record AnimationPlayerFrames(string UrlPattern, int Count, int Fps);

/// <summary>One completed extraction of the cache, as written in its marker file.</summary>
internal sealed record AnimationFrameRangeMarker(int Start, int Length, int Produced);

/// <summary>
/// The Studio Player's video frames: the same range rule as the renderer (<see cref="AnimationVideoFrames"/>, twin of
/// <c>animation/render/lib/video-frames.mjs</c>) and the same FFmpeg arguments (<see cref="Arguments"/>), so the
/// Player shows the images the render shows. Unlike the renderer, which extracts into each job's work folder, the
/// frames are cached per asset (assets are immutable) next to the asset.
/// </summary>
/// <remarks>
/// <para>Layout: <c>assets/{asset}/frames-v1/f-%06d.jpg</c> (absolute index, as in the renderer) and
/// <c>frames-v1/ranges/{start}-{length}.json</c>, one marker per completed extraction. The version in the folder name
/// changes when <see cref="Arguments"/> changes, so old images are never mixed with new ones.</para>
/// <para>Atomicity: FFmpeg writes into a fresh temporary folder (<c>frames-tmp/{guid}</c>, same volume); only after it
/// exits 0 are the produced files moved into the cache (never overwriting) and then the marker written (temp file +
/// rename). A reader therefore sees complete JPEGs only, and a marker only after all of its frames. A crash leaves at
/// most a temporary folder, which no reader looks at.</para>
/// <para>Concurrency and cancellation: one extraction at a time per asset (a <see cref="SemaphoreSlim"/> per asset id,
/// held while the markers are read and the missing ranges extracted). Cancelling the request kills FFmpeg (the process
/// runner kills the tree) and the temporary folder is deleted. FFmpeg output is untrusted: only the exit code and the
/// names of the files, matched against <see cref="FrameName"/>, are used.</para>
/// </remarks>
public sealed partial class AnimationVideoFrameCache(AnimationAssetStore assets, AnimationTools tools, IExternalProcessRunner processes)
{
    /// <summary>Bump together with <see cref="Arguments"/> (and the renderer's videoFrameArgs).</summary>
    public const string CacheFolder = "frames-v1";
    /// <summary>Free bytes in the disk of a folder; replaced only by tests.</summary>
    internal Func<string, long> FreeBytes { get; set; } = AnimationDiskBudget.FreeBytes;
    private readonly ConcurrentDictionary<Guid, SemaphoreSlim> _locks = new();

    [GeneratedRegex(@"^f-(\d{6})\.jpg$", RegexOptions.CultureInvariant)]
    public static partial Regex FrameName();

    /// <summary>
    /// The horizontal has a folder of its own: the same frame of the same video is a different image there, because
    /// <see cref="Arguments"/> never makes it larger than the frame of the document.
    /// </summary>
    public string FramesFolder(Guid project, Guid asset, FrameFormat? format = null) => Path.Combine(assets.AssetFolder(project, asset),
        format is null || format == FrameFormat.Default ? CacheFolder : $"{CacheFolder}-{format.Name}");
    private static string MarkersFolder(string frames) => Path.Combine(frames, "ranges");

    /// <summary>
    /// The cached JPEG of a frame, or null: the name must match <see cref="FrameName"/> exactly, so the path stays inside
    /// the asset's cache folder.
    /// </summary>
    public string? FramePath(Guid project, Guid asset, string name, FrameFormat? format = null)
    {
        if (!FrameName().IsMatch(name)) return null;
        var file = Path.Combine(FramesFolder(project, asset, format), name);
        return File.Exists(file) ? file : null;
    }

    /// <summary>
    /// Twin of <c>videoFrameArgs</c> in <c>animation/render/lib/video-frames.mjs</c>: same filters, quality and numbering,
    /// so a cached index is the same image the renderer extracts. The reason for the whole-second origin with
    /// <c>-copyts</c> is explained there: the index → image mapping must not depend on where a range starts.
    /// </summary>
    public static IReadOnlyList<string> Arguments(string input, string outputDir, int start, int length, FrameFormat? format = null)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(start);
        ArgumentOutOfRangeException.ThrowIfLessThan(length, 1);
        var (seconds, skip) = AnimationVideoFrames.Origin(start);
        var origin = seconds.ToString(CultureInfo.InvariantCulture);
        var frame = format ?? FrameFormat.Default;
        var scale = string.Create(CultureInfo.InvariantCulture, $@"scale=w=min({frame.Width}\,iw):h=min({frame.Height}\,ih):force_original_aspect_ratio=decrease") +
            ":in_color_matrix=auto:in_range=auto:out_color_matrix=bt601:out_range=pc:flags=bicubic+accurate_rnd";
        return
        [
            "-hide_banner", "-nostdin", "-v", "error", "-y",
            "-ss", origin, "-noaccurate_seek", "-copyts", "-i", input,
            "-an", "-vf", $"fps={AnimationVideoFrames.Fps}:start_time={origin},trim=start_frame={skip.ToString(CultureInfo.InvariantCulture)},setpts=PTS-STARTPTS,{scale},format=yuvj420p",
            "-fps_mode", "passthrough", "-frames:v", length.ToString(CultureInfo.InvariantCulture),
            "-q:v", "3", "-start_number", start.ToString(CultureInfo.InvariantCulture),
            Path.Combine(outputDir, "f-%06d.jpg"),
        ];
    }

    /// <summary>
    /// The Player's boot assets for a validated composition of <paramref name="project"/>: every project asset the
    /// composition references (lowercase id → kind, content URL), the parsed animation of a Lottie and, for the videos it
    /// shows, the frames, extracted on demand. Throws <see cref="AnimationVideoFramesException"/> (limit, start after the end) and
    /// <see cref="ProcessFailedException"/> (FFmpeg failed).
    /// </summary>
    public async Task<(IReadOnlyDictionary<string, AnimationPlayerAsset> Assets, int ExtractedFrames)> PlayerAssetsAsync(Guid project,
        AnimationComposition composition, IReadOnlyList<AnimationAssetFile> projectAssets, CancellationToken ct)
    {
        var byId = projectAssets.ToDictionary(file => file.Asset.AssetId.ToString(), StringComparer.Ordinal);
        var referenced = AnimationAssetReferences.Find(composition, byId.Keys);
        var usages = AnimationVideoFrames.Usages(composition, byId.ToDictionary(pair => pair.Key, pair => pair.Value.Asset.Kind));
        AnimationVideoFrames.CheckLimit(usages, AnimationVideoFrames.MaxExtractedFramesOf(composition.GetFormat()));
        var counts = new Dictionary<string, int>(StringComparer.Ordinal);
        var extracted = 0;
        foreach (var group in usages.GroupBy(usage => usage.AssetId, StringComparer.Ordinal).OrderBy(group => group.Key, StringComparer.Ordinal))
        {
            var file = byId[group.Key];
            var resolution = await EnsureAsync(file, group.ToArray(), composition.GetFormat(), ct);
            counts[group.Key] = resolution.Count;
            extracted += resolution.Extracted.Sum(item => item.Produced);
        }
        var root = $"/api/animation/projects/{project}/assets";
        // The vertical keeps the URL it always had.
        var query = composition.GetFormat() == FrameFormat.Default ? "" : $"?format={composition.GetFormat().Name}";
        var result = new SortedDictionary<string, AnimationPlayerAsset>(StringComparer.Ordinal);
        foreach (var id in referenced)
        {
            var asset = byId[id].Asset;
            result[id] = new(asset.Kind, $"{root}/{asset.AssetId}/content",
                counts.TryGetValue(id, out var count) ? new($"{root}/{asset.AssetId}/frames/f-%06d.jpg{query}", count, AnimationVideoFrames.Fps) : null,
                asset.Kind == "lottie" ? await ReadLottieAsync(byId[id], ct) : null);
        }
        return (result, extracted);
    }

    private async Task<JsonElement> ReadLottieAsync(AnimationAssetFile file, CancellationToken ct)
    {
        assets.Verify(file);
        var bytes = await File.ReadAllBytesAsync(file.Path, ct);
        // Validated at import; the hash above says it is still that file. A UTF-8 BOM is accepted there and skipped here.
        using var json = JsonDocument.Parse(bytes.AsMemory(bytes.AsSpan().StartsWith("\uFEFF"u8) ? 3 : 0));
        return json.RootElement.Clone();
    }

    /// <summary>Makes sure the cache holds every frame <paramref name="usages"/> (all of one asset) show; one asset at a time.</summary>
    internal async Task<AnimationVideoFramesResolution> EnsureAsync(AnimationAssetFile file, IReadOnlyList<AnimationVideoUsage> usages,
        FrameFormat format, CancellationToken ct)
    {
        var gate = _locks.GetOrAdd(file.Asset.AssetId, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            assets.Verify(file);
            var frames = FramesFolder(file.Asset.ProjectId, file.Asset.AssetId, format);
            var known = new Dictionary<string, IReadOnlyList<AnimationVideoExtraction>>(StringComparer.Ordinal)
            {
                [file.Asset.AssetId.ToString()] = await ReadMarkersAsync(frames, ct),
            };
            var resolved = await AnimationVideoFrames.ResolveAsync(usages,
                (_, start, length, token) => ExtractAsync(file, frames, format, start, length, token), known, ct,
                AnimationVideoFrames.MaxExtractedFramesOf(format));
            return resolved[file.Asset.AssetId.ToString()];
        }
        finally { gate.Release(); }
    }

    private static async Task<IReadOnlyList<AnimationVideoExtraction>> ReadMarkersAsync(string frames, CancellationToken ct)
    {
        var folder = MarkersFolder(frames);
        if (!Directory.Exists(folder)) return [];
        var results = new List<AnimationVideoExtraction>();
        foreach (var path in Directory.EnumerateFiles(folder, "*.json"))
        {
            // A marker that does not parse or is out of range is ignored: the range is simply extracted again.
            if (await AnimationStore.ReadAsync<AnimationFrameRangeMarker>(path, ct) is { } marker && marker.Start >= 0 && marker.Length > 0 &&
                marker.Produced >= 0 && marker.Produced <= marker.Length)
                results.Add(new(marker.Start, marker.Length, marker.Produced));
        }
        return results;
    }

    private async Task<int> ExtractAsync(AnimationAssetFile file, string frames, FrameFormat format, int start, int length, CancellationToken ct)
    {
        AnimationDiskBudget.Require(format, length * AnimationDiskBudget.VideoFrameBytes, frames, FreeBytes);
        var staging = Path.Combine(assets.AssetFolder(file.Asset.ProjectId, file.Asset.AssetId), "frames-tmp");
        // Left by an API that stopped in the middle; the asset is locked, so none of them is in use here.
        await AnimationRendering.DeleteOldAsync(staging);
        var temporary = Path.Combine(staging, Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temporary);
        try
        {
            await processes.RunAsync(tools.RequireFfmpeg(), Arguments(file.Path, temporary, start, length, format), ct, timeout: AnimationRendering.LongLimit(TimeSpan.FromMinutes(10), length));
            ct.ThrowIfCancellationRequested();
            var produced = new HashSet<int>();
            foreach (var path in Directory.EnumerateFiles(temporary))
                if (FrameName().Match(Path.GetFileName(path)) is { Success: true } match)
                    produced.Add(int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture));
            var count = 0;
            while (count < length && produced.Contains(start + count)) count++;
            Directory.CreateDirectory(frames);
            for (var index = start; index < start + count; index++)
            {
                var name = $"f-{index:D6}.jpg";
                var target = Path.Combine(frames, name);
                // Never overwrite: an index already cached is the same image (same arguments) and may be being served.
                if (!File.Exists(target)) File.Move(Path.Combine(temporary, name), target, false);
            }
            // The marker comes last: it promises that every frame of the range is in place.
            await AnimationStore.WriteAsync(Path.Combine(MarkersFolder(frames), $"{start}-{length}.json"),
                new AnimationFrameRangeMarker(start, length, count), ct);
            return count;
        }
        finally { await AnimationRendering.DeleteDirectoryAsync(temporary); }
    }
}
