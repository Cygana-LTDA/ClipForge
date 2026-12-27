using System.Globalization;
using System.Text;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Core;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceReelsProfile(
    [property: JsonRequired] int Left, [property: JsonRequired] int Top,
    [property: JsonRequired] int Right, [property: JsonRequired] int Bottom,
    [property: JsonRequired] int MaxWidth, [property: JsonRequired] int MaxHeight,
    [property: JsonRequired] double MaxCharactersPerSecond, [property: JsonRequired] int MinFrames)
{
    // Local editorial estimate in output pixels. Reels control coverage depends on the viewing surface.
    internal static readonly SequenceReelsProfile Default = new(64, 220, 900, 1520, 820, 210, 20, 15);

    /// <summary>What the contour and the shadow of a line that rests on its place may draw past it.</summary>
    internal const int Ink = 16;

    // The caption may go anywhere the text may, down to where the bar of the player starts, and be as large as the caption area.
    private static readonly SequenceReelsProfile Lying = Landscape(FrameFormat.Horizontal.TextArea!, FrameFormat.Horizontal.CaptionArea!);

    private static SequenceReelsProfile Landscape(FrameArea text, FrameArea caption) => new(text.Left, text.Top, text.Right, caption.Bottom + Ink,
        caption.Right - caption.Left + Ink, caption.Bottom - caption.Top, Default.MaxCharactersPerSecond, Default.MinFrames);

    /// <summary>What a request without a profile is measured with, on each screen.</summary>
    internal static SequenceReelsProfile For(SequenceGeometry screen) => screen == SequenceGeometry.Vertical ? Default : Lying;

    /// <param name="screen">The screen of the sequence; null is the vertical.</param>
    internal void Validate(SequenceGeometry? screen = null)
    {
        screen ??= SequenceGeometry.Vertical;
        if (Left < 0 || Top < 0 || Right > screen.Width || Bottom > screen.Height ||
            Right - (long)Left < 120 || Bottom - (long)Top < 120 ||
            MaxWidth < 24 || MaxWidth > screen.Width || MaxHeight < 24 || MaxHeight > screen.Height ||
            !double.IsFinite(MaxCharactersPerSecond) || MaxCharactersPerSecond is < 1 or > 100 ||
            MinFrames is < 1 or > SequenceReviewRequest.MaxPreviewFrames)
            throw new ArgumentException($"O perfil local de legibilidade tem limites inválidos para {screen.Size}.");
    }
}

internal sealed record TextBounds(int X, int Y, int Width, int Height)
{
    internal int Right => X + Width;
    internal int Bottom => Y + Height;

    internal int Intersection(TextBounds other) =>
        Math.Max(0, Math.Min(Right, other.Right) - Math.Max(X, other.X)) *
        Math.Max(0, Math.Min(Bottom, other.Bottom) - Math.Max(Y, other.Y));

    internal static TextBounds Union(TextBounds first, TextBounds second)
    {
        var x = Math.Min(first.X, second.X);
        var y = Math.Min(first.Y, second.Y);
        return new(x, y, Math.Max(first.Right, second.Right) - x, Math.Max(first.Bottom, second.Bottom) - y);
    }
}

internal sealed record TextFinding(string Code, long Frame, string? RelatedItemId = null);
internal sealed record TextLayoutProposal(AssemblyOperation Operation, long PreviewFrame,
    TextBounds? Bounds, IReadOnlyList<string> RemainingGeometryFindings);
internal sealed record CaptionLegibility(string ItemId, Guid SegmentId, string CueId, string Text,
    long StartFrame, long EndFrame, double CharactersPerSecond, int MaxWidth, int MaxHeight, TextBounds? Bounds,
    long PreviewFrame, IReadOnlyList<TextFinding> Findings, TextLayoutProposal? Proposal);
internal sealed record TitleLegibility(string ItemId, string Text, long StartFrame, long EndFrame,
    int MeasuredSamples, TextBounds? Bounds);
internal sealed record SequenceTextLegibilityReport(string Schema, int Version, Guid RevisionId, string Signature,
    long StartFrame, long EndFrame, int Width, int Height, SequenceReelsProfile Profile,
    int OmittedCaptions, int OmittedTitleSamples, IReadOnlyList<CaptionLegibility> Captions,
    IReadOnlyList<TitleLegibility> Titles);

internal static partial class SequenceTextLegibility
{
    internal const int MaxCaptions = 80;
    private const int MaxTitleSamples = 1800;
    private const int MaxCaptionContexts = 12;
    private const int MaxPeers = 16;
    private const int MaxProbeBatch = 128;
    private const string CueMarker = ":caption:";
    private static readonly HashSet<string> Connectors = new(StringComparer.OrdinalIgnoreCase)
    {
        "mas", "porque", "quando", "então", "enquanto", "embora", "porém", "e", "para",
        "but", "because", "when", "then", "while", "although", "however", "and", "so"
    };
    private static readonly HashSet<string> WeakLineEndings = new(Connectors, StringComparer.OrdinalIgnoreCase)
    {
        "a", "o", "as", "os", "um", "uma", "de", "do", "da", "com", "em", "por", "no", "na",
        "an", "the", "every", "of", "to", "for", "with", "in", "at", "can", "will"
    };

    internal static async Task<SequenceTextLegibilityReport> InspectAsync(IExternalProcessRunner runner,
        SequenceRenderPlan plan, SequenceReviewSpec spec, Guid revisionId, string signature,
        string work, Func<int, Task> progress, CancellationToken ct)
    {
        var profile = spec.TextProfile!;
        var screen = plan.Geometry;
        var document = plan.Text(spec, measuring: true);
        var captions = document.Events.Where(item => item.Layer == 0).ToArray();
        var titles = document.Events.Where(item => item.Layer == 1).ToArray();
        var titleProbe = new Probe(document.Header, screen);
        var titleSamples = titles.Take(MaxTitleSamples).Select(title =>
            new TitleSample(title, titleProbe.Add(title, [title]))).ToArray();
        await titleProbe.RunAsync(runner, work, ct);

        var baselineProbe = new Probe(document.Header, screen);
        var inspections = captions.Take(MaxCaptions).Select(caption =>
            BuildContexts(captions, caption, spec, baselineProbe)).ToArray();
        await baselineProbe.RunAsync(runner, work, ct);
        await progress(55);

        var proposalProbe = new Probe(document.Header, screen);
        var drafts = inspections.Select(inspection =>
        {
            ct.ThrowIfCancellationRequested();
            var relevantTitles = titleSamples.Where(title => Overlap(title.Event, inspection.Event, spec)).ToArray();
            var omittedTitle = titles.Skip(MaxTitleSamples).Any(title => Overlap(title, inspection.Event, spec));
            var outcome = ReadGeometry(inspection, baselineProbe, relevantTitles, titleProbe, profile, screen);
            var options = inspection.Incomplete || inspection.Simultaneous || omittedTitle || outcome.Findings.Count == 0
                ? []
                : Options(inspection.Event, outcome.Bounds, profile)
                    .Select(option => new LayoutOption(option, proposalProbe.Add(option, [option]))).ToArray();
            return new CaptionDraft(inspection, outcome, relevantTitles, omittedTitle, options);
        }).ToArray();
        await proposalProbe.RunAsync(runner, work, ct);
        await progress(85);

        var captionResults = drafts.Select(draft =>
            DescribeCaption(draft, proposalProbe, titleProbe, profile, spec, screen)).ToArray();
        var titleResults = titleSamples.GroupBy(title => title.Event.Item.Id).Select(group =>
        {
            var first = group.First().Event.Item;
            return new TitleLegibility(first.Id, first.Text!, first.Start, first.End, group.Count(),
                Merge(group.Select(sample => titleProbe[sample.ProbeId])));
        }).ToArray();
        return new("clipforge.sequence-text-legibility", 1, revisionId, signature, spec.StartFrame, spec.EndFrame,
            screen.Width, screen.Height, profile, captions.Length - captionResults.Length,
            titles.Length - titleSamples.Length, captionResults, titleResults);
    }

    private static CaptionInspection BuildContexts(SequenceAssEvent[] captions, SequenceAssEvent target,
        SequenceReviewSpec spec, Probe maskedProbe)
    {
        var start = Math.Max(spec.StartFrame, target.Start);
        var end = Math.Min(spec.EndFrame, target.End);
        var peers = captions.Where(peer => peer.Start < end && peer.End > start).ToArray();
        var edges = peers.SelectMany(peer => new[] { Math.Max(start, peer.Start), Math.Min(end, peer.End) })
            .Distinct().Order().Take(MaxCaptionContexts + 2).ToArray();
        var incomplete = edges.Length > MaxCaptionContexts + 1;
        var contexts = new List<CaptionContext>();
        for (var index = 0; index < Math.Min(edges.Length - 1, MaxCaptionContexts); index++)
        {
            var active = peers.Where(peer => peer.Start <= edges[index] && peer.End > edges[index]).Take(MaxPeers + 1).ToArray();
            if (active.Length > MaxPeers)
            {
                incomplete = true;
                continue;
            }
            contexts.Add(new(edges[index], edges[index + 1], maskedProbe.Add(target, active)));
        }
        return new(target, contexts, peers.Length > 1, incomplete);
    }

    private static CaptionLegibility DescribeCaption(CaptionDraft draft, Probe layouts, Probe titleProbe,
        SequenceReelsProfile profile, SequenceReviewSpec spec, SequenceGeometry screen)
    {
        var (inspection, baseline, titles, omittedTitle, options) = draft;
        var item = inspection.Event.Item;
        var cueId = item.Id[(item.Id.IndexOf(CueMarker, StringComparison.Ordinal) + CueMarker.Length)..];
        var duration = item.End - item.Start;
        var text = inspection.Event.Uppercase ? item.Text!.ToUpperInvariant() : item.Text!;
        var characters = new StringInfo(Regex.Replace(text.Trim(), @"\s+", " ")).LengthInTextElements;
        var speed = (double)characters * SequenceRenderPlan.Fps / duration;
        var findings = baseline.Findings.ToList();
        var start = Math.Max(item.Start, spec.StartFrame);
        var end = Math.Min(item.End, spec.EndFrame);
        if (speed > profile.MaxCharactersPerSecond) findings.Add(new("fast", start));
        if (duration < profile.MinFrames) findings.Add(new("short", start));
        if (inspection.Simultaneous) findings.Add(new("simultaneous_captions", start));
        if (inspection.Incomplete || omittedTitle) findings.Add(new("sample_limit", start));
        var previewFrame = baseline.Findings.FirstOrDefault(finding => finding.Code == "title_overlap")?.Frame ??
            start + (end - start) / 2;

        TextLayoutProposal? proposal = null;
        var previousCodes = baseline.Findings.Select(finding => finding.Code).ToHashSet(StringComparer.Ordinal);
        var score = baseline.Score;
        foreach (var option in options)
        {
            var context = inspection.Contexts[0] with { ProbeId = option.ProbeId };
            var outcome = ReadGeometry(inspection with { Contexts = [context] }, layouts, titles, titleProbe, profile, screen);
            // A suggestion must improve a measured issue without introducing a new one.
            if (outcome.Score >= score || outcome.Findings.Any(finding => !previousCodes.Contains(finding.Code)) ||
                (baseline.MaxWidth > profile.MaxWidth && outcome.MaxWidth > baseline.MaxWidth) ||
                (baseline.MaxHeight > profile.MaxHeight && outcome.MaxHeight > baseline.MaxHeight))
                continue;
            score = outcome.Score;
            proposal = new(new LayoutCaption(item.SegmentId, cueId,
                    option.Event.Item.Text == item.Text ? null : option.Event.Item.Text,
                    option.Event.Position == inspection.Event.Position ? null : option.Event.Position),
                previewFrame, outcome.Bounds, outcome.Findings.Select(finding => finding.Code).ToArray());
        }

        return new(item.Id, item.SegmentId, cueId, item.Text!, item.Start, item.End, Math.Round(speed, 2),
            baseline.MaxWidth, baseline.MaxHeight, baseline.Bounds, previewFrame, findings, proposal);
    }

    private static Geometry ReadGeometry(CaptionInspection inspection, Probe probe,
        IReadOnlyList<TitleSample> titles, Probe titleProbe, SequenceReelsProfile profile, SequenceGeometry screen)
    {
        var findings = new Dictionary<string, TextFinding>(StringComparer.Ordinal);
        var worst = 0;
        var measured = new List<TextBounds>();
        foreach (var context in inspection.Contexts)
        {
            var box = probe[context.ProbeId];
            if (box is null)
            {
                findings.TryAdd("not_visible", new("not_visible", context.Start));
                worst = Math.Max(worst, 100_000);
                continue;
            }

            measured.Add(box);
            var score = 0;
            Add("width", box.Width - profile.MaxWidth, context.Start);
            Add("height", box.Height - profile.MaxHeight, context.Start);
            Add("edge", box.X == 0 || box.Y == 0 || box.Right == screen.Width ||
                box.Bottom == screen.Height ? 1000 : 0, context.Start);
            Add("controls", Math.Max(0, profile.Left - box.X) + Math.Max(0, profile.Top - box.Y) +
                Math.Max(0, box.Right - profile.Right) + Math.Max(0, box.Bottom - profile.Bottom), context.Start);
            foreach (var title in titles)
            {
                if (title.Event.Start >= context.End || title.Event.End <= context.Start ||
                    titleProbe[title.ProbeId] is not { } titleBox) continue;
                Add("title_overlap", (int)Math.Ceiling(Math.Sqrt(box.Intersection(titleBox))),
                    Math.Max(context.Start, title.Event.Start), title.Event.Item.Id);
            }
            worst = Math.Max(worst, score);

            void Add(string code, int weight, long frame, string? relatedItem = null)
            {
                if (weight <= 0) return;
                findings.TryAdd(code, new(code, frame, relatedItem));
                score += weight;
            }
        }
        return new(Merge(measured), measured.Select(box => box.Width).DefaultIfEmpty().Max(),
            measured.Select(box => box.Height).DefaultIfEmpty().Max(), worst, findings.Values.ToArray());
    }

    private static IEnumerable<SequenceAssEvent> Options(SequenceAssEvent caption, TextBounds? bounds, SequenceReelsProfile profile)
    {
        var text = caption.Item.Text!;
        var breaks = LineBreaks(text).ToArray();
        foreach (var wrapped in breaks)
            yield return caption with { Item = caption.Item with { Text = wrapped } };

        var centerX = (profile.Left + profile.Right) / 2;
        if (caption.Align == "left") centerX = profile.Left + 16;
        if (caption.Align == "right") centerX = profile.Right - 16;
        var y = profile.Bottom - 16;
        // Prefer an adjacent safe position, then try additional heights to avoid concurrent titles.
        var yPositions = new[] { Math.Clamp(bounds?.Bottom ?? y, profile.Top + 90, y),
            y, (profile.Top + 2 * profile.Bottom) / 3, (profile.Top + profile.Bottom) / 2 }.Distinct();
        foreach (var anchorY in yPositions)
        {
            var position = new CaptionPosition(centerX, anchorY);
            if (position != caption.Position)
                yield return caption with { Position = position };
            foreach (var wrapped in breaks)
                yield return caption with { Position = position, Item = caption.Item with { Text = wrapped } };
        }
    }

    private static IEnumerable<string> LineBreaks(string text)
    {
        var words = Regex.Matches(text, @"\S+").Select(match => match.Value).ToArray();
        if (words.Length < 4) yield break;
        var breaks = new HashSet<string>(StringComparer.Ordinal) { text };
        // Prefer punctuation or the start of a connective phrase near a balanced break.
        // Longer cues also get three- and four-line candidates, measured with their actual style.
        for (var lineCount = 2; lineCount <= Math.Min(4, words.Length / 2); lineCount++)
        {
            var choice = BalancedLines(words, lineCount, preferPunctuation: true);
            if (breaks.Add(choice)) yield return choice;
            var balanced = BalancedLines(words, lineCount, preferPunctuation: false);
            if (breaks.Add(balanced)) yield return balanced;
        }
    }

    private static string BalancedLines(string[] words, int lineCount, bool preferPunctuation)
    {
        var lines = new List<string>(lineCount);
        var index = 0;
        for (var remaining = lineCount; remaining > 1; remaining--)
        {
            var target = (double)(words.Skip(index).Sum(word => word.Length + 1) - 1) / remaining;
            var end = index;
            var length = -1;
            var best = double.MaxValue;
            for (var next = index + 1; next <= words.Length - (remaining - 1); next++)
            {
                length += words[next - 1].Length + 1;
                var score = Math.Abs(length - target);
                if (preferPunctuation)
                {
                    if (".,;:!?–—".Contains(words[next - 1][^1])) score -= target * .18;
                    else if (Connectors.Contains(words[next])) score -= target * .12;
                    else if (WeakLineEndings.Contains(words[next - 1])) score += target * .25;
                }
                if (Connectors.Contains(words[next - 1])) score += target;
                if (score >= best) continue;
                best = score;
                end = next;
            }
            lines.Add(string.Join(' ', words[index..end]));
            index = end;
        }
        lines.Add(string.Join(' ', words[index..]));
        return string.Join('\n', lines);
    }

    private static bool Overlap(SequenceAssEvent a, SequenceAssEvent b, SequenceReviewSpec spec) =>
        Math.Max(spec.StartFrame, Math.Max(a.Start, b.Start)) < Math.Min(spec.EndFrame, Math.Min(a.End, b.End));

    private static TextBounds? Merge(IEnumerable<TextBounds?> boxes)
    {
        TextBounds? result = null;
        foreach (var box in boxes.OfType<TextBounds>()) result = result is null ? box : TextBounds.Union(result, box);
        return result;
    }

    private sealed record TitleSample(SequenceAssEvent Event, int ProbeId);
    private sealed record CaptionContext(long Start, long End, int ProbeId);
    private sealed record CaptionInspection(SequenceAssEvent Event, IReadOnlyList<CaptionContext> Contexts,
        bool Simultaneous, bool Incomplete);
    private sealed record LayoutOption(SequenceAssEvent Event, int ProbeId);
    private sealed record Geometry(TextBounds? Bounds, int MaxWidth, int MaxHeight, int Score, IReadOnlyList<TextFinding> Findings);
    private sealed record CaptionDraft(CaptionInspection Inspection, Geometry Baseline, TitleSample[] Titles,
        bool OmittedTitle, LayoutOption[] Options);

    private sealed class Probe(string header, SequenceGeometry screen)
    {
        private readonly Dictionary<string, int> indexes = new(StringComparer.Ordinal);
        private readonly List<(SequenceAssEvent Target, SequenceAssEvent[] Active)> requests = [];
        private readonly List<TextBounds?> boxes = [];

        internal TextBounds? this[int index] => boxes[index];

        internal int Add(SequenceAssEvent target, SequenceAssEvent[] active)
        {
            var key = string.Concat(active.Select(item => item.Dialogue(0, 1, !ReferenceEquals(item, target))));
            if (indexes.TryGetValue(key, out var index)) return index;
            index = requests.Count;
            indexes.Add(key, index);
            requests.Add((target, active));
            return index;
        }

        internal async Task RunAsync(IExternalProcessRunner runner, string work, CancellationToken ct)
        {
            foreach (var batch in requests.Chunk(MaxProbeBatch))
            {
                var script = new StringBuilder(header);
                for (var index = 0; index < batch.Length; index++)
                {
                    var (target, active) = batch[index];
                    // Transparent peers retain normal libass collision placement while one event's alpha is measured.
                    foreach (var item in active)
                        script.Append(item.Dialogue(index, index + 1, !ReferenceEquals(item, target)));
                }

                await File.WriteAllTextAsync(Path.Combine(work, "text-mask.ass"), script.ToString(), ct);
                var process = await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-nostats", "-xerror",
                    "-loglevel", "info", "-filter_threads", "1", "-f", "lavfi", "-i",
                    $"color=black@0:s={screen.Width}x{screen.Height}:r={SequenceRenderPlan.Fps},format=yuva420p",
                    "-vf", "subtitles=text-mask.ass:alpha=1,alphaextract,bbox=min_val=1",
                    "-frames:v", batch.Length.ToString(CultureInfo.InvariantCulture), "-f", "null", "-"],
                    ct, work, TimeSpan.FromMinutes(1));
                ReadBatch(process.StandardError, batch.Length);
            }
        }

        private void ReadBatch(string diagnostics, int count)
        {
            var found = new Dictionary<int, TextBounds?>();
            foreach (Match match in Bbox().Matches(diagnostics))
            {
                int Value(string key) => int.Parse(match.Groups[key].Value, CultureInfo.InvariantCulture);
                var frame = Value("index");
                if (frame >= count) continue; // FFmpeg can evaluate one additional frame at end of stream.
                TextBounds? box = null;
                if (match.Groups["width"].Success)
                {
                    box = new(Value("x"), Value("y"), Value("width"), Value("height"));
                    if (box.Width <= 0 || box.Height <= 0 || box.Right > screen.Width ||
                        box.Bottom > screen.Height)
                        throw new InvalidDataException("O FFmpeg devolveu uma caixa de texto fora do quadro.");
                }
                if (!found.TryAdd(frame, box))
                    throw new InvalidDataException("O FFmpeg repetiu uma amostra de geometria de texto.");
            }
            if (found.Count != count)
                throw new InvalidDataException("O FFmpeg não devolveu todas as amostras de geometria de texto.");
            boxes.AddRange(Enumerable.Range(0, count).Select(frame => found[frame]));
        }
    }

    [GeneratedRegex(@"^\[Parsed_bbox_\d+ @ [^\]\r\n]+\] n:(?<index>\d+) pts:\d+ pts_time:[^\s]+(?: x1:(?<x>\d+) x2:\d+ y1:(?<y>\d+) y2:\d+ w:(?<width>\d+) h:(?<height>\d+)[^\r\n]*)?\r?$",
        RegexOptions.Multiline | RegexOptions.CultureInvariant)]
    private static partial Regex Bbox();
}

public sealed partial class SequenceReviewRenderer
{
    internal const string TextLegibilityRecipe = Recipe + "/text-legibility-v1";

    internal Task<SequenceTextLegibilityReport> MeasureTextAsync(SequenceRenderPlan plan, SequenceReviewSpec spec,
        Guid revisionId, string signature, string work, Func<int, Task> progress, CancellationToken ct) =>
        SequenceTextLegibility.InspectAsync(runner, plan, spec, revisionId, signature, work, progress, ct);
}

public sealed partial class SequenceReviewService
{
    /// <summary>Size, contrast, safe area and reading time of the text.</summary>
    private sealed class TextLegibilitySteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync("legibilidade.json",
            await run.Renderer.MeasureTextAsync(run.Plan, run.Spec, run.RevisionId, run.Signature, run.Scratch, run.ProgressAsync, run.Ct));
    }
}
