using System.Globalization;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>The colours of a stretch and the frames where its captions are on screen (docs/index.html#legenda-contraste).</summary>
internal sealed record CaptionLook(Guid SegmentId, CaptionColors Colors, IReadOnlyList<CaptionSample> Samples);

/// <param name="Top">Rows of the finished video that the block takes.</param>
internal sealed record CaptionSample(long Frame, double Left, double Right, double Top, double Bottom);

internal static class SequenceCaptionContrast
{
    internal const string Code = "caption-contrast";
    internal const string NotMeasured = "contrast-not-measured";
    /// <summary>Part of the identity of a quality report: a cached one from before the measure does not answer for it.</summary>
    internal const string Recipe = "caption-contrast-v1";
    internal const int PerSegment = 3;
    internal const int MaxFrames = 24;

    /// <summary>Only what someone chose is measured: a stretch with the delivered style has nothing to decide.</summary>
    internal static CaptionColors? Colors(TextFinish? text, CaptionVisualStyle delivered, bool timed)
    {
        var type = text?.CaptionStyle;
        var spoken = timed ? text?.Highlight : null;
        if (type is null && spoken is null) return null;
        // The background of the line covers the video: only the box of a word is left to compare, and it cannot exist with it.
        if (type is { Box: true }) return null;
        return new(type?.Color, spoken?.Color, type is null ? null : spoken?.Box?.Color, spoken?.Box?.Border is not null,
            type is null ? delivered.Outline : type.Outline + type.Shadow);
    }

    internal static CaptionLook[] Looks(SequenceRenderPlan plan, long from, long to)
    {
        var segments = plan.Document.Segments.ToDictionary(segment => segment.Id);
        var captions = plan.Document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items)
            .Where(item => item.Start < to && item.End > from).ToLookup(item => item.SegmentId);
        var looks = new List<CaptionLook>();
        foreach (var entry in plan.Document.Assembly?.Segments ?? [])
        {
            var id = entry.Input.Id;
            var cues = captions[id].OrderBy(item => item.Start).ToArray();
            if (cues.Length == 0) continue;
            var delivered = plan.DeliveredCaptionStyle(segments[id]);
            var text = entry.TextFinish?.Settings;
            if (Colors(text, delivered, entry.Input.Captions.Any(cue => cue.Words is not null)) is not { } colors) continue;
            looks.Add(new(id, colors, Spread(cues, PerSegment).Select(cue => Sample(cue, text!.CaptionStyle, delivered)).ToArray()));
        }
        return looks.ToArray();

        CaptionSample Sample(SequenceItem cue, FinishType? type, CaptionVisualStyle delivered)
        {
            var (size, x, y) = type is null ? (delivered.FontSize, plan.Width / 2d, (double)delivered.PositionY) : (type.Size, type.X, type.Y);
            if (cue.Position is { } position) (x, y) = (position.X, position.Y);
            // An estimate is enough: the measure is the median of the picture around the words.
            double safe = plan.Geometry.CaptionWidth;
            var width = Math.Clamp(cue.Text!.Length * size * .58, size * 2, safe);
            var lines = Math.Clamp(Math.Ceiling(cue.Text.Length * size * .58 / safe), cue.Text.Split('\n').Length, 4);
            var left = type?.Align switch { "left" => x, "right" => x - width, _ => x - width / 2 };
            var start = Math.Max(cue.Start, from);
            return new((start + Math.Min(cue.End, to)) / 2 is var middle && middle < to ? middle : start, left, left + width, y - lines * size * 1.2, y);
        }
    }

    internal static T[] Spread<T>(IReadOnlyList<T> items, int count) => items.Count <= count ? items.ToArray()
        : Enumerable.Range(0, count).Select(index => items[(int)((index + .5) * items.Count / count)]).ToArray();

    /// <summary>The median of each channel behind the block, from a raw RGB frame of the composition without captions.</summary>
    /// <param name="screen">Width of the finished video, which the sample was measured on.</param>
    internal static string Behind(ReadOnlySpan<byte> rgb, int width, int height, CaptionSample sample, int screen)
    {
        var scale = (double)width / screen;
        var left = Math.Clamp((int)(sample.Left * scale), 0, width - 1);
        var right = Math.Clamp((int)Math.Ceiling(sample.Right * scale), left + 1, width);
        var top = Math.Clamp((int)(sample.Top * scale), 0, height - 1);
        var bottom = Math.Clamp((int)Math.Ceiling(sample.Bottom * scale), top + 1, height);
        Span<int> counts = stackalloc int[3 * 256];
        for (var y = top; y < bottom; y++)
            for (var x = left; x < right; x++)
                for (var channel = 0; channel < 3; channel++) counts[channel * 256 + rgb[(y * width + x) * 3 + channel]]++;
        var half = ((bottom - top) * (right - left) + 1) / 2;
        Span<int> median = stackalloc int[3];
        for (var channel = 0; channel < 3; channel++)
            for (int value = 0, seen = 0; value < 256; value++)
                if ((seen += counts[channel * 256 + value]) >= half) { median[channel] = value; break; }
        return $"#{median[0]:X2}{median[1]:X2}{median[2]:X2}";
    }

    internal static IEnumerable<SequenceTextWarning> Warnings(CaptionLook look, IReadOnlyList<string> behind) =>
        behind.SelectMany(video => CaptionContrast.Over(look.Colors, video)).GroupBy(weak => weak.Pair)
            .Select(pair => new SequenceTextWarning(Code,
                CaptionContrast.Message(pair.MinBy(weak => weak.Contrast)!, pair.Count(), behind.Count), "captions", SegmentId: look.SegmentId));
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>The frames that are measured have a quarter of the screen on each side.</summary>
    private const int SampleShrink = 4;

    /// <summary>Compares the captions with the picture behind them, on a few frames of each stretch. It never changes a colour.</summary>
    internal async Task<SequenceTextWarning[]> MeasureContrastAsync(SequenceRenderPlan plan, string source, string work, long from, long to, CancellationToken ct)
    {
        var all = SequenceCaptionContrast.Looks(plan, from, to);
        if (all.Length == 0) return [];
        // A clip with many stretches keeps a bounded cost: fewer frames of each one and then fewer stretches.
        var looks = SequenceCaptionContrast.Spread(all, SequenceCaptionContrast.MaxFrames);
        var each = Math.Clamp(SequenceCaptionContrast.MaxFrames / looks.Length, 1, SequenceCaptionContrast.PerSegment);
        var warnings = new List<SequenceTextWarning>();
        var bare = WithoutCaptions(plan);
        var (width, height) = (plan.Width / SampleShrink, plan.Height / SampleShrink);
        var size = width * height * 3;
        foreach (var look in looks)
        {
            var samples = SequenceCaptionContrast.Spread(look.Samples, each);
            var name = $"fundo-{Guid.NewGuid():N}.rgb";
            await StillsAsync(bare, samples.Select(sample => sample.Frame).ToArray(), source, work, name,
                $"scale={width}:{height}:flags=area,format=rgb24", ["-f", "rawvideo"], ct);
            var pixels = await File.ReadAllBytesAsync(Path.Combine(work, name), ct);
            if (pixels.Length != size * samples.Length) throw new InvalidDataException("Os quadros atrás da legenda saíram incompletos.");
            var behind = samples.Select((sample, index) =>
                SequenceCaptionContrast.Behind(pixels.AsSpan(index * size, size), width, height, sample, plan.Width)).ToArray();
            warnings.AddRange(SequenceCaptionContrast.Warnings(look, behind));
        }
        if (looks.Length < all.Length)
            warnings.Add(new(SequenceCaptionContrast.NotMeasured,
                $"O contraste da legenda com o fundo do vídeo foi medido em {looks.Length} de {all.Length} trechos.", "captions"));
        return warnings.ToArray();
    }

    /// <summary>The frames where the captions of one stretch appear, without them, side by side.</summary>
    internal async Task<byte[]> CaptionBackgroundAsync(SequenceRenderPlan plan, IReadOnlyList<long> frames, string source, string work, CancellationToken ct)
    {
        await StillsAsync(WithoutCaptions(plan), frames, source, work, "fundo.jpg",
            $"scale={plan.Width / 2}:{plan.Height / 2},tile={frames.Count}x1:nb_frames={frames.Count}", ["-update", "1", "-q:v", "4"], ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, "fundo.jpg"), ct);
    }

    /// <summary>One finished frame, with captions and titles.</summary>
    internal async Task<byte[]> FinishedFrameAsync(SequenceRenderPlan plan, long frame, string source, string work, CancellationToken ct)
    {
        await StillsAsync(plan, [frame], source, work, "quadro.png", "null", ["-update", "1"], ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, "quadro.png"), ct);
    }

    /// <summary>How many frames one FFmpeg call draws. Every distinct instant of the source is one more decoder open, so a
    /// long list is drawn in batches to keep the memory of the machine bounded. Measured with 1080p (docs/index.html#api-montagem-clipe):
    /// one frame peaks near 180 MiB, 4 near 500 MiB and 8 near 930 MiB, for little more speed.</summary>
    internal const int StillBatch = 4;

    /// <summary>Finished frames, in the given order, with the pixels <see cref="FinishedFrameAsync"/> gives one at a time.</summary>
    internal async Task<byte[][]> FinishedFramesAsync(SequenceRenderPlan plan, IReadOnlyList<long> frames, string source, string work, CancellationToken ct)
    {
        var pictures = new List<byte[]>(frames.Count);
        foreach (var batch in frames.Chunk(StillBatch))
        {
            var name = $"quadros-{pictures.Count}-";
            await StillsAsync(plan, batch, source, work, name + "%03d.png", "null", ["-f", "image2", "-start_number", "0"], ct);
            for (var index = 0; index < batch.Length; index++)
                pictures.Add(await File.ReadAllBytesAsync(Path.Combine(work, FormattableString.Invariant($"{name}{index:D3}.png")), ct));
        }
        return pictures.ToArray();
    }

    private static SequenceRenderPlan WithoutCaptions(SequenceRenderPlan plan) => plan with
    {
        Document = plan.Document with { Tracks = plan.Document.Tracks.Where(track => track.Kind != "captions").ToArray() }
    };

    private async Task StillsAsync(SequenceRenderPlan plan, IReadOnlyList<long> frames, string source, string work, string output,
        string filter, string[] format, CancellationToken ct)
    {
        // Only a picture that shows a mask with the person asks for the cut-out, and nobody waits minutes for a picture: without it, the answer says how to make it.
        if (plan is { PeopleFolder: { } people, NeedsPeople: true })
            plan = await CutPeopleAsync(plan, one => one.CompileStills(source, frames, filter, [], new List<GradeFile>()), source, people, work, make: false, null, ct);
        var grades = new List<GradeFile>();
        var (arguments, graph) = plan.CompileStills(source, frames, filter, ["-frames:v", $"{frames.Count}", "-threads:v", "1", .. format, output], grades);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph, ct);
        await plan.WriteTextAsync(new("frame", frames.Min(), frames.Max() + 1, frames, null, null, null), work, ct);
        await RunGradedAsync(plan, grades, arguments, work, TimeSpan.FromMinutes(1), ct);
    }
}

internal sealed partial record SequenceRenderPlan
{
    /// <summary>Several frames, in the given order, from one FFmpeg call. Each one keeps the graph it would have alone, so the
    /// pixels are the same; what they share is the reading of the video, which is what takes time.</summary>
    internal (IReadOnlyList<string> Arguments, string Graph) CompileStills(string source, IReadOnlyList<long> frames, string filter, IReadOnlyList<string> output,
        ICollection<GradeFile>? grades = null)
    {
        var arguments = new List<string>();
        var graphs = new List<string>();
        var opened = new Dictionary<string, int>(StringComparer.Ordinal);
        for (var index = 0; index < frames.Count; index++)
        {
            var (own, graph) = Compile(source, new("frame", frames[index], frames[index] + 1, [frames[index]], null, null, null),
                "", true, false, false, true, false, [], grades: grades);
            var list = own.ToList();
            var from = list.IndexOf("-filter_complex_threads") + 2;
            if (index == 0) arguments.AddRange(list[..from]);
            var places = new List<int>();
            for (var end = list.IndexOf("-i", from); end >= 0; from = end + 2, end = list.IndexOf("-i", from))
            {
                // The same file opened at the same instant is decoded once, for every layer and frame that reads it.
                var input = list[from..(end + 2)];
                var key = string.Join('\n', input);
                if (opened.TryAdd(key, opened.Count))
                {
                    if (input[0] == "-threads") input[1] = "4";
                    arguments.AddRange(input);
                }
                places.Add(opened[key]);
            }
            // [0:0] and [1:V:0] name an input and are renumbered; every other label is private to its frame.
            graphs.Add(Label().Replace(graph, match => match.Groups[1].Success
                ? $"[{places[int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture)]}:{match.Groups[2].Value}]" : $"[q{index}{match.Groups[3].Value}]"));
        }
        graphs.Add($"{string.Concat(frames.Select((_, index) => $"[q{index}video]"))}concat=n={frames.Count},{filter}[still]");
        arguments.AddRange(["-/filter_complex", "sequence.ffgraph", "-map", "[still]", "-fps_mode", "passthrough", .. output]);
        return (arguments, string.Join(";\n", graphs));
    }

    [GeneratedRegex(@"\[(?:(\d+):([\w:]+)|(\w+))\]")]
    private static partial Regex Label();
}

public sealed partial class SequenceReviewService
{
    private readonly SemaphoreSlim contrastSlot = new(1, 1);

    /// <summary>Adds what the picture says about the colours of the captions. The clip was already checked, and perhaps saved:
    /// a measure that fails is reported as a warning and never turns the answer into an error.</summary>
    internal async Task<MontageResponse> WithContrastAsync(MontageResponse result, CancellationToken ct)
    {
        SequenceTextWarning[] found;
        try { found = await OverPictureAsync(result.Document, (plan, source, work, token) =>
            renderer.MeasureContrastAsync(plan, source, work, 0, result.Document.DurationFrames, token), ct); }
        catch (Exception error) when (!ct.IsCancellationRequested && error is not OutOfMemoryException)
        {
            logger.LogWarning(error, "Falha ao medir o contraste da legenda do projeto {ProjectId}.", result.Document.Source.ProjectId);
            found = [new(SequenceCaptionContrast.NotMeasured, "Não foi possível medir o contraste da legenda com o fundo do vídeo. Confira nos quadros.", "captions")];
        }
        return found.Length == 0 ? result : result with { Warnings = [.. result.Warnings ?? [], .. found] };
    }

    /// <summary>What is behind the captions of a stretch, for choosing colours over the video itself.</summary>
    internal Task<byte[]> CaptionBackgroundAsync(SequenceDocument document, Guid segmentId, CancellationToken ct)
    {
        var segment = document.Segments.SingleOrDefault(item => item.Id == segmentId) ?? throw new KeyNotFoundException("Trecho não encontrado nesta versão.");
        var cues = document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items).Where(item => item.SegmentId == segmentId)
            .OrderBy(item => item.Start).Select(item => (item.Start + item.End) / 2).ToArray();
        var length = segment.EndFrame - segment.StartFrame;
        var frames = SequenceCaptionContrast.Spread(cues.Length != 0 ? cues : [segment.StartFrame + length / 4, segment.StartFrame + length / 2,
            segment.StartFrame + length * 3 / 4], SequenceCaptionContrast.PerSegment).Distinct().ToArray();
        return ImageAsync(document, (plan, source, work, token) => renderer.CaptionBackgroundAsync(plan, frames, source, work, token),
            "Não foi possível ler os quadros atrás da legenda.", ct);
    }

    /// <summary>A frame of a clip that was only simulated, so a look can be compared before any version exists.</summary>
    internal Task<byte[]> FinishedFrameAsync(SequenceDocument document, long frame, CancellationToken ct) =>
        frame < 0 || frame >= document.DurationFrames
            ? throw new ArgumentException($"frame: escolha um quadro de 0 a {document.DurationFrames - 1}.")
            : ImageAsync(document, (plan, source, work, token) => renderer.FinishedFrameAsync(plan, frame, source, work, token),
                "Não foi possível montar este quadro.", ct);

    /// <summary>Frames one request may ask for: the answer carries them all at once.</summary>
    internal const int MaxStills = 24;

    internal static long[] StillFrames(string list)
    {
        var parts = list.Split(',');
        var frames = new long[parts.Length];
        if (parts.Length > MaxStills || parts.Select((part, index) => long.TryParse(part, NumberStyles.None, CultureInfo.InvariantCulture, out frames[index]))
            .Any(read => !read))
            throw new ArgumentException($"frames: envie de 1 a {MaxStills} quadros separados por vírgula, como 0,45,90.");
        return frames;
    }

    /// <summary>Several frames of a clip from one reading of the project and of its video.</summary>
    internal Task<byte[][]> FinishedFramesAsync(SequenceDocument document, IReadOnlyList<long> frames, CancellationToken ct) =>
        frames.Any(frame => frame < 0 || frame >= document.DurationFrames)
            ? throw new ArgumentException($"frames: escolha quadros de 0 a {document.DurationFrames - 1}.")
            : ImageAsync(document, (plan, source, work, token) => renderer.FinishedFramesAsync(plan, frames, source, work, token),
                "Não foi possível montar estes quadros.", ct, StillDeadline + TimeSpan.FromSeconds(3) * frames.Count);

    private static readonly TimeSpan StillDeadline = TimeSpan.FromSeconds(90);

    internal async Task<T> ImageAsync<T>(SequenceDocument document, Func<SequenceRenderPlan, string, string, CancellationToken, Task<T>> read,
        string failure, CancellationToken ct, TimeSpan? limit = null)
    {
        try { return await OverPictureAsync(document, read, ct, limit); }
        catch (Exception error) when (!ct.IsCancellationRequested && error is IOException or UnauthorizedAccessException or ProcessFailedException or OperationCanceledException)
        {
            logger.LogWarning(error, "Falha ao ler quadros da montagem do projeto {ProjectId}.", document.Source.ProjectId);
            throw new SequenceMediaException(failure);
        }
    }

    // The original is not hashed here: these pixels only advise, and a long file would take minutes.
    private async Task<T> OverPictureAsync<T>(SequenceDocument document, Func<SequenceRenderPlan, string, string, CancellationToken, Task<T>> read, CancellationToken ct,
        TimeSpan? limit = null)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(limit ?? StillDeadline);
        await contrastSlot.WaitAsync(deadline.Token);
        var work = Directory.CreateTempSubdirectory("clipforge-caption-contrast-").FullName;
        try
        {
            var projectId = document.Source.ProjectId;
            await using var db = await factory.CreateDbContextAsync(deadline.Token);
            var project = await db.Projects.AsNoTracking().SingleAsync(row => row.Id == projectId, deadline.Token);
            var edits = await ReadRenderEditsAsync(db, projectId, document.Segments.Select(item => item.EditRevisionId).OfType<Guid>().Distinct().ToArray(), deadline.Token);
            await using var visual = await brollAssets.VerifyAsync(document.Broll?.Items ?? [], deadline.Token);
            await using var graphics = await SequenceGraphicsAssets.VerifyAsync(graphicsAssets, document.Graphics?.Items ?? [], deadline.Token);
            var plan = new SequenceRenderPlan(document, edits.ToDictionary(row => row.Key, row => EditRevisionService.Parse(row.Value)),
                new SequenceFonts(), visual, graphics) { Kept = KeptSource.Of(project)?.Ranges };
            plan = await renderer.ReadRangeAsync(plan, project.SourcePath, deadline.Token) with { Luts = await ColorLuts.OpenAsync(luts, SequenceGrades.Of(document), deadline.Token), PeopleFolder = PersonCut.Folder(paths, projectId) };
            return await read(plan, project.SourcePath, work, deadline.Token);
        }
        finally
        {
            contrastSlot.Release();
            RemoveScratch(work);
        }
    }
}
