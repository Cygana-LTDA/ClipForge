using System.Globalization;
using System.Text;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed record SequenceAssDocument(string Header, IReadOnlyList<SequenceAssEvent> Events)
{
    internal string Render() => Header + string.Concat(Events.Select(item => item.Dialogue(item.Start, item.End)));
}

/// <summary>The same formatted event feeds the media composition and the alpha-mask probes.</summary>
internal sealed record SequenceAssEvent(SequenceItem Item, int Layer, long Start, long End, string Style,
    CaptionPosition? Position, bool Uppercase, string Align, double Opacity, string[]? LineColors = null)
{
    internal string Dialogue(long start, long end, bool masked = false)
    {
        var text = Uppercase ? Item.Text!.ToUpperInvariant() : Item.Text!;
        var position = Position is { } pos ? TextPosition(pos.X, pos.Y, Opacity) : "";
        var mask = masked ? @"{\alpha&HFF&}" : "";
        return $"Dialogue: {Layer},{AssTime(start)},{AssTime(end)},{Style},,0,0,0,,{position}{mask}{Colored(text)}\n";
    }

    // Validation guarantees one colour for each explicit line; a line that wraps keeps its own colour.
    private string Colored(string text) => LineColors is null ? EscapeText(text) : string.Join("\\N", SequenceTitles.Lines(text)
        .Select((line, index) => $"{{\\1c{CaptionStyles.ToAssColor(LineColors[index])}&}}{EscapeText(line)}"));

    private static string Number(double value) => value.ToString("0.#########", CultureInfo.InvariantCulture);
    private static string TextPosition(double x, double y, double opacity) =>
        $"{{\\pos({Number(x)},{Number(y)})\\alpha&H{(int)Math.Round((1 - opacity) * 255):X2}&}}";

    // ASS overrides are code. Substitute literal lookalikes before including user text.
    private static string EscapeText(string text) => text.Replace('\\', '＼').Replace('{', '｛').Replace('}', '｝')
        .Replace("\r\n", "\n", StringComparison.Ordinal).Replace('\r', '\n').Replace("\n", "\\N", StringComparison.Ordinal);

    private static string AssTime(long frame)
    {
        // Floor both endpoints to ASS centiseconds. Every 30 fps PTS then falls on
        // the correct side of a half-open cue, even when PTS is converted to integer ms.
        var centiseconds = frame * 100 / SequenceRenderPlan.Fps;
        return FormattableString.Invariant($"{centiseconds / 360000}:{centiseconds / 6000 % 60:00}:{centiseconds / 100 % 60:00}.{centiseconds % 100:00}");
    }
}

internal sealed partial record SequenceRenderPlan
{
    internal string Captions(SequenceReviewSpec spec) => Text(spec).Render();

    internal SequenceAssDocument Text(SequenceReviewSpec spec)
    {
        var tracks = Tracks(spec.TrackId, spec.ItemId).ToArray();
        var captions = tracks.Where(t => t.Kind == "captions").SelectMany(t => t.Items)
            .Where(i => i.Start < spec.EndFrame && i.End > spec.StartFrame).ToArray();
        var titles = tracks.Where(t => t.Kind == "titles").SelectMany(t => t.Items)
            .Where(i => i.Start < spec.EndFrame && i.End > spec.StartFrame).ToArray();
        if (captions.Length == 0 && titles.Length == 0) return new("", []);
        var segments = Document.Segments.ToDictionary(s => s.Id);
        var finishing = Document.Assembly?.Segments.Where(s => s.TextFinish is not null)
            .ToDictionary(s => s.Input.Id, s => s.TextFinish!);
        var timed = (Document.Assembly?.Titles ?? []).ToDictionary(SequenceTitles.ItemId, StringComparer.Ordinal);
        var styles = captions.Select(c => c.SegmentId).Distinct().Select((id, index) => (id, name: $"Caption{index}", style: CaptionStyle(segments[id])))
            .ToDictionary(item => item.id);
        var ass = new StringBuilder("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\nWrapStyle: 0\n\n[V4+ Styles]\n")
            .AppendLine("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding");
        foreach (var (id, name, style) in styles.Values)
        {
            if (finishing?.GetValueOrDefault(id)?.Settings.CaptionStyle is { } custom)
                ass.AppendLine(FinishStyle(name, custom, title: false));
            else
                ass.AppendLine($"Style: {name},{style.FontName},{style.FontSize},{CaptionStyles.ToAssColor(style.TextColor)},{CaptionStyles.ToAssColor(style.HighlightColor)},&H90000000,&H78000000,-1,0,0,0,100,100,0,0,{Math.Max(1, style.BorderStyle)},{style.Outline},1,2,70,70,{Height - style.PositionY},1");
        }
        foreach (var title in titles)
            ass.AppendLine(FinishStyle(TitleStyle(title), TypeFor(title), title: true));
        ass.AppendLine("\n[Events]").AppendLine("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text");
        var events = new List<SequenceAssEvent>();
        foreach (var cue in captions)
        {
            var (_, name, style) = styles[cue.SegmentId];
            var custom = finishing?.GetValueOrDefault(cue.SegmentId)?.Settings.CaptionStyle;
            var position = cue.Position ?? (custom is null ? null : new CaptionPosition(custom.X, custom.Y));
            events.Add(new(cue, 0, cue.Start, cue.End, name, position,
                custom is null && style.Uppercase, custom?.Align ?? "center", 1));
        }
        foreach (var title in titles)
        {
            if (timed.TryGetValue(title.Id, out var own))
            {
                events.AddRange(TimedTitle(title, own));
                continue;
            }
            var finish = finishing![title.SegmentId];
            var style = TypeFor(title);
            var keys = finish.Settings.Keys;
            var name = TitleStyle(title);
            var animated = keys?.Values.Any(points => points.Length > 1) == true;
            var start = Math.Max(title.Start, spec.StartFrame);
            var end = Math.Min(title.End, spec.EndFrame);
            for (var frame = start; frame < end; frame++)
            {
                var clock = finish.Offset + frame - title.Start;
                var x = SequenceFinishing.Sample(keys?.GetValueOrDefault("x"), clock, style.X);
                var y = SequenceFinishing.Sample(keys?.GetValueOrDefault("y"), clock, style.Y);
                var opacity = SequenceFinishing.Sample(keys?.GetValueOrDefault("opacity"), clock, 1);
                events.Add(new(title, 1, frame, animated ? frame + 1 : end, name, new(x, y), false, style.Align, opacity));
                if (!animated) break;
            }
        }
        return new(ass.ToString(), events);

        // One event while the opacity is constant and one per frame along each ramp, on the same clock as every other layer.
        IEnumerable<SequenceAssEvent> TimedTitle(SequenceItem item, TimedTitle title)
        {
            var start = Math.Max(title.StartFrame, spec.StartFrame);
            var end = Math.Min(title.EndFrame, spec.EndFrame);
            for (var frame = start; frame < end;)
            {
                var opacity = title.OpacityAt(frame);
                var next = frame + 1;
                while (next < end && title.OpacityAt(next) == opacity) next++;
                if (opacity > 0)
                    yield return new(item, 1, frame, next, TitleStyle(item), new(title.Style.X, title.Style.Y), false,
                        title.Style.Align, opacity, title.LineColors);
                frame = next;
            }
        }

        string TitleStyle(SequenceItem title) => $"{(timed.ContainsKey(title.Id) ? "Timed" : "Title")}{title.SegmentId:N}";
        FinishType TypeFor(SequenceItem title) => timed.TryGetValue(title.Id, out var own) ? own.Style :
            finishing![title.SegmentId].Settings.TitleStyle ?? SequenceFinishing.TextPresets["safe-title"];
    }

    private string FinishStyle(string name, FinishType style, bool title)
    {
        var font = (Fonts ?? new SequenceFonts()).Resolve(style.Font, style.Bold);
        var align = (style.Align switch { "left" => 1, "right" => 3, _ => 2 }) + (title ? 3 : 0);
        var color = CaptionStyles.ToAssColor(style.Color);
        return $"Style: {name},{font},{style.Size},{color},{color},&H30000000,&H78000000," +
            $"{(style.Bold ? -1 : 0)},0,0,0,100,100,{Num(style.Tracking)},0,{(style.Box ? 3 : 1)}," +
            $"{Num(style.Outline)},{Num(style.Shadow)},{align},70,70,0,1";
    }
}
