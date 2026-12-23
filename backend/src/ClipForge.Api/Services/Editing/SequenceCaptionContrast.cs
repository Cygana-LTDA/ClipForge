using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>The colours of a stretch and the frames where its captions are on screen (docs/index.html#legenda-contraste).</summary>
internal sealed record CaptionLook(Guid SegmentId, CaptionColors Colors, IReadOnlyList<CaptionSample> Samples);

/// <param name="Top">Rows of the 1080 × 1920 canvas that the block takes.</param>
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
            var delivered = plan.CaptionStyle(segments[id]);
            var text = entry.TextFinish?.Settings;
            if (Colors(text, delivered, entry.Input.Captions.Any(cue => cue.Words is not null)) is not { } colors) continue;
            looks.Add(new(id, colors, Spread(cues, PerSegment).Select(cue => Sample(cue, text!.CaptionStyle, delivered)).ToArray()));
        }
        return looks.ToArray();

        CaptionSample Sample(SequenceItem cue, FinishType? type, CaptionVisualStyle delivered)
        {
            var (size, x, y) = type is null ? (delivered.FontSize, SequenceRenderPlan.Width / 2d, (double)delivered.PositionY) : (type.Size, type.X, type.Y);
            if (cue.Position is { } position) (x, y) = (position.X, position.Y);
            // An estimate is enough: the measure is the median of the picture around the words.
            const double safe = SequenceRenderPlan.Width - 140;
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
    internal static string Behind(ReadOnlySpan<byte> rgb, int width, int height, CaptionSample sample)
    {
        var scale = (double)width / SequenceRenderPlan.Width;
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
    private const int SampleWidth = 270;
    private const int SampleHeight = 480;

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
        foreach (var look in looks)
        {
            var behind = new List<string>();
            foreach (var sample in SequenceCaptionContrast.Spread(look.Samples, each))
            {
                var name = $"fundo-{Guid.NewGuid():N}.rgb";
                await StillAsync(bare, sample.Frame, source, work, name, $"scale={SampleWidth}:{SampleHeight}:flags=area,format=rgb24", ["-f", "rawvideo"], ct);
                var pixels = await File.ReadAllBytesAsync(Path.Combine(work, name), ct);
                if (pixels.Length != SampleWidth * SampleHeight * 3) throw new InvalidDataException("O quadro atrás da legenda saiu incompleto.");
                behind.Add(SequenceCaptionContrast.Behind(pixels, SampleWidth, SampleHeight, sample));
            }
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
        for (var index = 0; index < frames.Count; index++)
            await StillAsync(WithoutCaptions(plan), frames[index], source, work, $"fundo-{index:00}.png", "scale=540:960", ["-c:v", "png"], ct);
        await RunAsync(["-framerate", "1", "-i", "fundo-%02d.png", "-vf", $"tile={frames.Count}x1:nb_frames={frames.Count}",
            "-threads:v", "1", "-frames:v", "1", "-update", "1", "-q:v", "4", "fundo.jpg"], work, ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, "fundo.jpg"), ct);
    }

    private static SequenceRenderPlan WithoutCaptions(SequenceRenderPlan plan) => plan with
    {
        Document = plan.Document with { Tracks = plan.Document.Tracks.Where(track => track.Kind != "captions").ToArray() }
    };

    private async Task StillAsync(SequenceRenderPlan plan, long frame, string source, string work, string output, string filter,
        string[] format, CancellationToken ct)
    {
        var spec = new SequenceReviewSpec("frame", frame, frame + 1, [frame], null, null, null);
        var (arguments, graph) = plan.Compile(source, spec, output, true, false, false, true, false,
            ["-map", "[still]", "-frames:v", "1", "-threads:v", "1", .. format, output]);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{filter}[still]", ct);
        await plan.WriteTextAsync(spec, work, ct);
        await runner.RunAsync("ffmpeg", arguments, ct, work, TimeSpan.FromMinutes(1));
    }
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
    internal async Task<byte[]> CaptionBackgroundAsync(SequenceDocument document, Guid segmentId, CancellationToken ct)
    {
        var segment = document.Segments.SingleOrDefault(item => item.Id == segmentId) ?? throw new KeyNotFoundException("Trecho não encontrado nesta versão.");
        var cues = document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items).Where(item => item.SegmentId == segmentId)
            .OrderBy(item => item.Start).Select(item => (item.Start + item.End) / 2).ToArray();
        var length = segment.EndFrame - segment.StartFrame;
        var frames = SequenceCaptionContrast.Spread(cues.Length != 0 ? cues : [segment.StartFrame + length / 4, segment.StartFrame + length / 2,
            segment.StartFrame + length * 3 / 4], SequenceCaptionContrast.PerSegment).Distinct().ToArray();
        try { return await OverPictureAsync(document, (plan, source, work, token) => renderer.CaptionBackgroundAsync(plan, frames, source, work, token), ct); }
        catch (Exception error) when (!ct.IsCancellationRequested && error is IOException or UnauthorizedAccessException or ProcessFailedException or OperationCanceledException)
        {
            logger.LogWarning(error, "Falha ao ler o fundo da legenda do projeto {ProjectId}.", document.Source.ProjectId);
            throw new SequenceMediaException("Não foi possível ler os quadros atrás da legenda.");
        }
    }

    // The original is not hashed here: these pixels only advise, and a long file would take minutes.
    private async Task<T> OverPictureAsync<T>(SequenceDocument document, Func<SequenceRenderPlan, string, string, CancellationToken, Task<T>> read, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromSeconds(90));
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
                new SequenceFonts(), visual, graphics) { Kept = Sources.KeptSource.Of(project)?.Ranges };
            return await read(plan, project.SourcePath, work, deadline.Token);
        }
        finally
        {
            contrastSlot.Release();
            RemoveScratch(work);
        }
    }
}
