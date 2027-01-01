using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;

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
            var cues = Cues(captions[id]);
            if (cues.Length == 0) continue;
            var delivered = plan.DeliveredCaptionStyle(segments[id]);
            var text = entry.TextFinish?.Settings;
            if (Colors(text, delivered, entry.Input.Captions.Any(cue => cue.Words is not null)) is not { } colors) continue;
            looks.Add(new(id, colors, cues.Select(cue => Sample(cue, text!.CaptionStyle, delivered)).ToArray()));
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

    /// <summary>The captions of one stretch that are looked at, whatever the question is: the same picture then answers about the colour and about the face.</summary>
    internal static SequenceItem[] Cues(IEnumerable<SequenceItem> stretch) => Spread(stretch.OrderBy(item => item.Start).ToArray(), PerSegment);

    /// <summary>A clip with many stretches keeps a bounded cost: fewer frames of each one and then fewer stretches.</summary>
    internal static (TStretch Stretch, TFrame[] Frames)[] Bounded<TStretch, TFrame>(IReadOnlyList<TStretch> stretches, Func<TStretch, IReadOnlyList<TFrame>> frames)
    {
        var chosen = Spread(stretches, MaxFrames);
        return chosen.Select(stretch => (stretch, Spread(frames(stretch), Math.Clamp(MaxFrames / chosen.Length, 1, PerSegment)))).ToArray();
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
        var contrast = new ContrastPlan(plan, from, to);
        return contrast.Warnings(await PicturesAsync(plan, contrast.Pictures, source, work, ct));
    }

    /// <summary>Which pictures the measure needs, and what it says about them.</summary>
    private sealed class ContrastPlan
    {
        private readonly SequenceRenderPlan plan;
        private readonly int stretches;
        private readonly (CaptionLook Look, CaptionSample[] Samples)[] looks;
        private readonly HashSet<long> titled;

        internal ContrastPlan(SequenceRenderPlan plan, long from, long to)
        {
            this.plan = plan;
            var all = SequenceCaptionContrast.Looks(plan, from, to);
            stretches = all.Length;
            looks = SequenceCaptionContrast.Bounded(all, look => look.Samples);
            // A title may be what is behind the caption. Without one on the screen, the picture is the one the faces are looked for in.
            var titles = plan.Document.Tracks.Where(track => track.Kind == "titles").SelectMany(track => track.Items).ToArray();
            titled = looks.SelectMany(look => look.Samples).Select(sample => sample.Frame).Where(frame => titles.Any(title => title.Start <= frame && title.End > frame)).ToHashSet();
        }

        internal IEnumerable<(long Frame, bool Titled)> Pictures => looks.SelectMany(look => look.Samples).Select(Key);
        private (long, bool) Key(CaptionSample sample) => (sample.Frame, titled.Contains(sample.Frame));

        internal SequenceTextWarning[] Warnings(IReadOnlyDictionary<(long Frame, bool Titled), byte[]> pictures)
        {
            var warnings = looks.SelectMany(look => SequenceCaptionContrast.Warnings(look.Look, look.Samples.Select(sample =>
                SequenceCaptionContrast.Behind(pictures[Key(sample)], plan.Width / SampleShrink, plan.Height / SampleShrink, sample, plan.Width)).ToArray())).ToList();
            if (looks.Length < stretches)
                warnings.Add(new(SequenceCaptionContrast.NotMeasured,
                    $"O contraste da legenda com o fundo do vídeo foi medido em {looks.Length} de {stretches} trechos.", "captions"));
            return warnings.ToArray();
        }
    }

    /// <summary>The frames where the captions of one stretch appear, without them, side by side.</summary>
    internal async Task<byte[]> CaptionBackgroundAsync(SequenceRenderPlan plan, IReadOnlyList<long> frames, string source, string work, CancellationToken ct)
    {
        await StillsAsync(Without(plan, ["captions"]), frames, source, work, "fundo.jpg",
            $"scale={plan.Width / 2}:{plan.Height / 2},tile={frames.Count}x1:nb_frames={frames.Count}", ["-update", "1", "-q:v", "4"], ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, "fundo.jpg"), ct);
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>Adds what the picture says about the text: colours that vanish and faces that are covered. The clip was already checked, and perhaps saved:
    /// a measure that fails is reported as a warning and never turns the answer into an error.</summary>
    internal async Task<MontageResponse> WithPictureWarningsAsync(MontageResponse result, CancellationToken ct)
    {
        SequenceTextWarning[] found;
        try { found = await OverPictureAsync(result.Document, (plan, source, work, token) =>
            renderer.MeasureTextAsync(plan, source, work, token), ct); }
        catch (Exception error) when (!ct.IsCancellationRequested && error is not OutOfMemoryException)
        {
            logger.LogWarning(error, "Falha ao olhar o texto sobre a imagem no projeto {ProjectId}.", result.Document.Source.ProjectId);
            found = [new(SequenceCaptionContrast.NotMeasured, "Não foi possível comparar a legenda e os títulos com o vídeo atrás deles (contraste e rosto). Confira nos quadros.", "captions")];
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
}
