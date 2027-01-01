using System.Globalization;
using ClipForge.Api.Models;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>A title or a caption at one instant, and the lines it draws, in pixels of the finished video.</summary>
/// <param name="From">The stretch of the clip this instant speaks for.</param>
internal sealed record TextSample(string TrackId, string? ItemId, Guid? SegmentId, string Text, long Frame, long From, long To, IReadOnlyList<FramingWindow> Lines);

/// <summary>Says which title or caption is drawn over a face (docs/index.html#texto-sobre-rosto). It advises and never refuses.</summary>
internal static class SequenceTextOverFace
{
    internal const string Code = "text-over-face";
    internal const string NotChecked = "faces-not-checked";
    /// <summary>A caption that touches a chin covers less than this.</summary>
    internal const double MinCover = .12;
    /// <summary>In heights of the screen. Smaller faces are people in the background, whom any text covers.</summary>
    internal const double MinFace = .07;
    /// <summary>One look every half second: the picture under a title may be cut in the middle of it.</summary>
    private const int PerTitle = 6;
    private const int TitleFrames = 12;
    private const double PartCover = .25;
    // Where each part of a face is in the box of the network, which goes from the hair to the chin.
    private static readonly (string Name, double From, double To)[] Parts = [("a testa", 0, .28), ("os olhos", .28, .52), ("o nariz", .52, .7), ("a boca", .7, 1)];
    private static readonly CultureInfo Portuguese = CultureInfo.GetCultureInfo("pt-BR");

    /// <summary>The same instants of the captions the contrast is measured on, so that one picture serves both, and a few of each title.</summary>
    internal static TextSample[] Samples(SequenceRenderPlan plan)
    {
        var fonts = plan.Fonts ?? new SequenceFonts();
        var segments = plan.Document.Segments.ToDictionary(segment => segment.Id);
        var entries = (plan.Document.Assembly?.Segments ?? []).ToDictionary(entry => entry.Input.Id);
        var samples = new List<TextSample>();

        var spoken = plan.Document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items).GroupBy(item => item.SegmentId)
            .Select(group => group.OrderBy(item => item.Start).ToArray()).OrderBy(cues => cues[0].Start).ToArray();
        var chosen = SequenceCaptionContrast.Spread(spoken, SequenceCaptionContrast.MaxFrames);
        foreach (var cues in chosen)
            foreach (var cue in SequenceCaptionContrast.Spread(SequenceCaptionContrast.Spread(cues, SequenceCaptionContrast.PerSegment), SequenceCaptionContrast.Each(chosen.Length)))
            {
                var delivered = plan.DeliveredCaptionStyle(segments[cue.SegmentId]);
                var type = entries.GetValueOrDefault(cue.SegmentId)?.TextFinish?.Settings.CaptionStyle;
                var place = cue.Position ?? (type is null ? new(plan.Width / 2d, delivered.PositionY) : new CaptionPosition(type.X, type.Y));
                var lines = type is null
                    ? Lines(delivered.Uppercase ? cue.Text!.ToUpperInvariant() : cue.Text!, FontMetrics.Load(InstalledFonts.BoldFile(delivered.FontName)), delivered.FontSize, 0, "center", place, plan.Geometry.CaptionWidth, 1)
                    : Lines(cue.Text!, FontMetrics.Load(fonts.Resolve(type).File), type.Size, type.Tracking, type.Align, place, plan.Geometry.CaptionWidth, 1);
                samples.Add(new("captions", null, cue.SegmentId, cue.Text!, (cue.Start + cue.End) / 2, cue.Start, cue.End, lines));
            }

        var timed = (plan.Document.Assembly?.Titles ?? []).ToDictionary(SequenceTitles.ItemId, StringComparer.Ordinal);
        var titles = SequenceCaptionContrast.Spread(plan.Document.Tracks.Where(track => track.Kind == "titles").SelectMany(track => track.Items.Select(item => (Track: track.Id, Item: item))).ToArray(), TitleFrames);
        foreach (var (track, title) in titles)
        {
            var own = timed.GetValueOrDefault(title.Id);
            var type = own?.Style ?? entries[title.SegmentId].TextFinish!.Settings.TitleStyle ?? plan.Geometry.TextPresets["safe-title"];
            var length = title.End - title.Start;
            var count = Math.Clamp((int)Math.Ceiling(2d * length / SequenceRenderPlan.Fps), 1, Math.Min(PerTitle, TitleFrames / titles.Length));
            for (var index = 0; index < count; index++)
            {
                var (from, to) = (title.Start + length * index / count, title.Start + length * (index + 1) / count);
                var frame = (from + to) / 2;
                // The event of the frame says where a title that moves is, and has none while it cannot be seen.
                if (plan.Text(new("frame", frame, frame + 1, [frame], null, null, null)).Events.FirstOrDefault(one => one.Layer == 1 && one.Item.Id == title.Id) is not { Opacity: > .2 } drawn) continue;
                samples.Add(new(track, title.Id, own is null ? title.SegmentId : null, title.Text!, frame, from, to, Lines(title.Text!, FontMetrics.Load(fonts.Resolve(type).File), type.Size, type.Tracking, type.Align,
                    drawn.Position ?? new(type.X, type.Y), plan.Width - 2 * plan.Geometry.TitleMargin, .5)));
            }
        }
        return samples.ToArray();
    }

    /// <param name="above">Which part of the block is above its anchor: all of a caption, half of a title.</param>
    private static FramingWindow[] Lines(string text, FontMetrics? metrics, double size, double tracking, string align, CaptionPosition place, double room, double above)
    {
        var widths = SequenceTitles.Lines(text).SelectMany(line =>
        {
            var width = metrics?.Width(line, size, tracking) ?? line.Length * size * .55;
            // libass breaks a long line into lines of about the same width.
            var rows = Math.Max(1, (int)Math.Ceiling(width / room));
            return Enumerable.Repeat(width / rows, rows);
        }).ToArray();
        var top = place.Y - widths.Length * size * above;
        // The size of a line includes the room for accents and tails, where most letters draw nothing.
        return widths.Select((width, index) => new FramingWindow(align switch { "left" => place.X, "right" => place.X - width, _ => place.X - width / 2 },
            top + (index + .15) * size, width, .7 * size)).ToArray();
    }

    /// <param name="faces">The faces of the picture of each sample, without any text, in fractions of it.</param>
    internal static SequenceTextWarning[] Warnings(IReadOnlyList<TextSample> samples, IReadOnlyList<IReadOnlyList<ShotFace>> faces, int width, int height)
    {
        var covered = samples.Select((sample, index) => (Sample: sample, Worst: faces[index].Where(face => face.Height >= MinFace)
            .Select(face => Cover(sample.Lines, new(face.X * width, face.Y * height, face.Width * width, face.Height * height))).DefaultIfEmpty().MaxBy(found => found.Share)))
            .Where(one => one.Worst.Share >= MinCover).ToArray();
        return covered.GroupBy(one => (one.Sample.TrackId, one.Sample.ItemId, one.Sample.SegmentId)).Select(group =>
        {
            var worst = group.MaxBy(one => one.Worst.Share).Worst;
            var title = group.Key.ItemId is not null;
            var looked = samples.Count(sample => (sample.TrackId, sample.ItemId, sample.SegmentId) == group.Key);
            return new SequenceTextWarning(Code, $"{(title ? $"O título «{group.First().Sample.Text.ReplaceLineEndings(" ")}»" : "A legenda")} cobre {worst.Parts} de um rosto " +
                $"({worst.Share.ToString("P0", Portuguese)} dele) {Times(group.Select(one => (one.Sample.From, one.Sample.To)))} do clipe" +
                $"{(title ? "" : $", em {group.Count()} de {looked} legendas conferidas neste trecho")}. Veja o quadro; para resolver, mude a altura, o tempo do texto ou a janela.",
                group.Key.TrackId, group.Key.ItemId, group.Key.SegmentId);
        }).ToArray();
    }

    private static (double Share, string Parts) Cover(IReadOnlyList<FramingWindow> lines, FramingWindow face)
    {
        double Share(double from, double to)
        {
            var (top, bottom) = (face.Top + from * face.Height, face.Top + to * face.Height);
            return lines.Sum(line => Math.Max(0, Math.Min(line.Left + line.Width, face.Left + face.Width) - Math.Max(line.Left, face.Left)) *
                Math.Max(0, Math.Min(line.Top + line.Height, bottom) - Math.Max(line.Top, top))) / (face.Width * (bottom - top));
        }
        var names = Parts.Where(part => Share(part.From, part.To) >= PartCover).Select(part => part.Name).ToArray();
        return (Share(0, 1), names.Length == 0 ? "um pedaço" : names.Length == 1 ? names[0] : string.Join(", ", names[..^1]) + " e " + names[^1]);
    }

    /// <summary>«de 0,6 a 2,9 s», with what touches put together.</summary>
    private static string Times(IEnumerable<(long From, long To)> parts)
    {
        var joined = new List<(long From, long To)>();
        foreach (var part in parts.OrderBy(part => part.From))
            if (joined.Count != 0 && part.From <= joined[^1].To) joined[^1] = (joined[^1].From, Math.Max(joined[^1].To, part.To));
            else joined.Add(part);
        return string.Join(" e ", joined.Select(part => $"de {Second(part.From)} a {Second(part.To)} s"));

        static string Second(long frame) => (frame / (double)SequenceRenderPlan.Fps).ToString("0.0", Portuguese);
    }
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>What the picture says about the text of a clip: colours that vanish and faces that are covered. Both look at the same few pictures.</summary>
    internal async Task<SequenceTextWarning[]> MeasureTextAsync(SequenceRenderPlan plan, string source, string work, CancellationToken ct)
    {
        var contrast = new ContrastPlan(plan, 0, plan.Document.DurationFrames);
        var texts = faces is null ? [] : SequenceTextOverFace.Samples(plan);
        var pictures = await PicturesAsync(plan, [.. contrast.Pictures, .. texts.Select(text => (text.Frame, false))], source, work, ct);
        var warnings = contrast.Warnings(pictures);
        if (texts.Length == 0) return warnings;
        var file = Path.Combine(work, "rostos.rgb");
        var frames = texts.Select(text => text.Frame).Distinct().ToArray();
        await using (var all = File.Create(file))
            foreach (var frame in frames) await all.WriteAsync(pictures[(frame, false)], ct);
        try
        {
            var found = await faces!.FacesAsync(file, plan.Width / SampleShrink, plan.Height / SampleShrink, work, ct);
            if (found.Problem is not null) return [.. warnings, NotChecked(found.Problem)];
            if (found.Pictures.Count != frames.Length) throw new SequenceMediaException("A procura de rostos não respondeu por todos os quadros.");
            return [.. warnings, .. SequenceTextOverFace.Warnings(texts, texts.Select(text => found.Pictures[Array.IndexOf(frames, text.Frame)]).ToArray(), plan.Width, plan.Height)];
        }
        // The colours were measured, and that answer does not depend on this one.
        catch (SequenceMediaException error) { return [.. warnings, NotChecked(error.Message)]; }

        static SequenceTextWarning NotChecked(string why) => new(SequenceTextOverFace.NotChecked, $"Não conferi se um título ou uma legenda cobre um rosto: {why}", "captions");
    }

    /// <summary>Small raw pictures of the clip without captions, and without titles when nobody asked for them: a face under a title has to be seen.</summary>
    private async Task<Dictionary<(long Frame, bool Titled), byte[]>> PicturesAsync(SequenceRenderPlan plan, IEnumerable<(long Frame, bool Titled)> wanted, string source, string work, CancellationToken ct)
    {
        var (width, height) = (plan.Width / SampleShrink, plan.Height / SampleShrink);
        var size = width * height * 3;
        var pictures = new Dictionary<(long, bool), byte[]>();
        foreach (var kind in wanted.Distinct().GroupBy(one => one.Titled))
            foreach (var batch in kind.Select(one => one.Frame).Order().Chunk(StillBatch))
            {
                var name = $"fundo-{Guid.NewGuid():N}.rgb";
                await StillsAsync(Without(plan, kind.Key ? ["captions"] : ["captions", "titles"]), batch, source, work, name, $"scale={width}:{height}:flags=area,format=rgb24", ["-f", "rawvideo"], ct);
                var pixels = await File.ReadAllBytesAsync(Path.Combine(work, name), ct);
                if (pixels.Length != size * batch.Length) throw new InvalidDataException("Os quadros atrás do texto saíram incompletos.");
                for (var index = 0; index < batch.Length; index++) pictures[(batch[index], kind.Key)] = pixels[(index * size)..((index + 1) * size)];
            }
        return pictures;
    }

    private static SequenceRenderPlan Without(SequenceRenderPlan plan, string[] kinds) => plan with
    {
        Document = plan.Document with { Tracks = plan.Document.Tracks.Where(track => !kinds.Contains(track.Kind)).ToArray() }
    };
}
