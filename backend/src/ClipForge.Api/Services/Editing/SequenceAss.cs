using System.Globalization;
using System.Text;
using ClipForge.Api.Models;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed record SequenceAssDocument(string Header, IReadOnlyList<SequenceAssEvent> Events)
{
    internal string Render() => Render(Events);

    /// <summary>The captions with a lit word, for a file of their own. FFmpeg reads a script without a matrix as the old
    /// BT.601 convention, which shifts every colour drawn over BT.709 video (#FFD400 comes out as 255, 202, 0). Naming no
    /// matrix keeps the colour that was asked for. The other captions and titles stay as they were delivered.</summary>
    internal string? RenderWords() => Events.Any(item => item.Words is not null)
        ? Render(Events.Where(item => item.Words is not null)).Replace("\nWrapStyle: 0\n", "\nWrapStyle: 0\nYCbCr Matrix: None\n", StringComparison.Ordinal) : null;

    internal string RenderOthers() => Render(Events.Where(item => item.Words is null));
    private string Render(IEnumerable<SequenceAssEvent> events) => Header + string.Concat(events.Select(item => item.Dialogue(item.Start, item.End)));
}

/// <summary>The same formatted event feeds the media composition and the alpha-mask probes.</summary>
internal sealed record SequenceAssEvent(SequenceItem Item, int Layer, long Start, long End, string Style,
    CaptionPosition? Position, bool Uppercase, string Align, double Opacity, string[]? LineColors = null, SequenceWordLayer? Words = null)
{
    internal string Dialogue(long start, long end, bool masked = false)
    {
        if (Words is not null) return WordDialogue(Words, start, end, masked);
        var text = Uppercase ? Item.Text!.ToUpperInvariant() : Item.Text!;
        var position = Position is { } pos ? TextPosition(pos.X, pos.Y, Opacity) : "";
        var mask = masked ? @"{\alpha&HFF&}" : "";
        return $"Dialogue: {Layer},{AssTime(start)},{AssTime(end)},{Style},,0,0,0,,{position}{mask}{Colored(text)}\n";
    }

    // Validation guarantees one colour for each explicit line; a line that wraps keeps its own colour.
    private string Colored(string text) => LineColors is null ? EscapeText(text) : string.Join("\\N", SequenceTitles.Lines(text)
        .Select((line, index) => $"{{\\1c{CaptionStyles.ToAssColor(LineColors[index])}&}}{EscapeText(line)}"));

    // The block is laid out once and keeps its line breaks and every other word in place: the lit word is hidden in the
    // block and drawn again, centred on its own spot. The gaps already hold the enlarged word, so nothing has to move.
    private string WordDialogue(SequenceWordLayer layer, long start, long end, bool masked)
    {
        var text = Uppercase ? Item.Text!.ToUpperInvariant() : Item.Text!;
        var lines = layer.Lines(text.Replace("\r\n", "\n", StringComparison.Ordinal).Replace('\r', '\n').Split('\n').Select(SequenceWordCaptions.Pieces)
            .Where(line => line.Length != 0).Select(line => line.Select(EscapeText).ToArray()));
        // A box needs exact widths. Without them the word only changes colour, below, as it does without a box.
        if (layer is { Boxed: true, Measurable: true }) return BoxDialogue(layer, lines, start, end, masked);
        var lit = layer.Words.Where((_, index) => layer.Measuring || index == layer.Active).ToArray();
        var color = CaptionStyles.ToAssColor(layer.Color);
        var overlays = new StringBuilder();
        var body = new List<string>();
        var plate = new List<string>();
        var first = 0;
        // The box also covers the first and last words of a line when they grow outwards.
        var ends = 0d;
        foreach (var line in lines)
        {
            ends = Math.Max(ends, layer.EndRoom(line, first));
            first += line.Length;
        }
        first = 0;
        for (var index = 0; index < lines.Count; index++)
        {
            var line = lines[index];
            var shown = line.ToArray();
            var gaps = layer.Gaps(line, first);
            foreach (var word in lit)
            {
                var from = Math.Max(0, word.FirstPiece - first);
                var to = Math.Min(line.Length, word.FirstPiece + word.Pieces - first);
                if (from >= to) continue;
                if (!layer.Measurable)
                {
                    shown[from] = $"{{\\1c{color}&}}{shown[from]}";
                    shown[to - 1] += "{\\1c}";
                    continue;
                }
                if (!layer.Measuring)
                {
                    // With a box, the block's outline is the box and is already hidden: only the letters have to leave.
                    shown[from] = (layer.Plate ? @"{\1a&HFF&}" : @"{\alpha&HFF&}") + shown[from];
                    shown[to - 1] += layer.Plate ? @"{\1a}" : @"{\alpha}";
                }
                var run = string.Join(' ', line[from..to]);
                var left = Position!.X - (layer.Width(string.Join(' ', line)) + gaps.Sum()) * (Align switch { "left" => 0, "right" => 1, _ => .5 });
                var before = from == 0 ? 0 : layer.Width(string.Join(' ', line[..from]) + " ") + gaps[..from].Sum();
                var scale = Number(layer.ScaleOf(run) * 100);
                overlays.Append($"Dialogue: {Layer},{AssTime(start)},{AssTime(end)},{Style}{SequenceWordLayer.StyleSuffix},,0,0,0,,")
                    .Append($"{{\\pos({Number(left + before + layer.Width(run) / 2)},{Number(Position.Y - (lines.Count - index - .5) * layer.Size)})")
                    .Append($"\\fscx{scale}\\fscy{scale}\\1c{color}&}}{(masked ? @"{\alpha&HFF&}" : "")}{run}\n");
            }
            body.Add(Spaced(shown, gaps, layer.Tracking));
            var whole = string.Join(' ', line);
            plate.Add($"{{\\fsp{Number(layer.Tracking + (gaps.Sum() + 2 * ends) / Math.Max(1, whole.Length))}}}{whole}");
            first += line.Length;
        }
        // A hidden peer keeps its place, so its own overrides must not bring any letter back.
        var content = masked ? @"{\alpha&HFF&}" + string.Join("\\N", Plain()) : string.Join("\\N", body);
        string Block(double x) => $"Dialogue: {Layer},{AssTime(start)},{AssTime(end)},{Style},,0,0,0,,{{\\q2\\pos({Number(x)},{Number(Position!.Y)})";
        var block = Block(Position!.X);
        // libass draws one box for each stretch with its own overrides, and they overlap in darker stripes. So the box
        // comes from hidden letters in a single stretch as wide as the line, and the visible letters bring none.
        return layer.Plate
            ? $"{Block(Position.X + ends * (Align switch { "left" => -1, "right" => 1, _ => 0 }))}{(masked ? @"\alpha&HFF&" : @"\1a&HFF&")}}}{string.Join("\\N", plate)}\n{block}\\3a&HFF&\\4a&HFF&}}{content}\n{overlays}"
            : $"{block}}}{content}\n{overlays}";

        IEnumerable<string> Plain()
        {
            var at = 0;
            foreach (var line in lines)
            {
                yield return Spaced(line, layer.Gaps(line, at), layer.Tracking);
                at += line.Length;
            }
        }
    }

    // Every line is placed on its own, at a height that leaves room for the box, and is the same event on every frame. The word
    // being spoken is hidden in it and drawn over it after its box, both centred on the word's own place.
    private string BoxDialogue(SequenceWordLayer layer, List<string[]> lines, long start, long end, bool masked)
    {
        var box = layer.Box!;
        var times = $"{Layer},{AssTime(start)},{AssTime(end)}";
        var hide = masked ? @"\alpha&HFF&" : "";
        var (lower, upper) = (new StringBuilder(), new StringBuilder());
        var first = 0;
        for (var index = 0; index < lines.Count; index++)
        {
            var line = lines[index];
            var gaps = layer.Gaps(line, first);
            var width = layer.Width(string.Join(' ', line)) + gaps.Sum();
            var ends = layer.EndRoom(line, first);
            // The room of the box stays inside the side the text is aligned to.
            var left = Position!.X + Align switch { "left" => ends, "right" => -ends - width, _ => -width / 2 };
            var bottom = Position.Y - (lines.Count - 1 - index) * layer.LineHeight;
            var shown = line.ToArray();
            for (var at = 0; at < layer.Words.Count; at++)
            {
                var word = layer.Words[at];
                var from = Math.Max(0, word.FirstPiece - first);
                var to = Math.Min(line.Length, word.FirstPiece + word.Pieces - first);
                if (from >= to || !layer.Measuring && at != layer.Active) continue;
                if (!layer.Measuring && !masked)
                {
                    shown[from] = @"{\alpha&HFF&}" + shown[from];
                    shown[to - 1] += @"{\alpha}";
                }
                var run = string.Join(' ', line[from..to]);
                var before = from == 0 ? 0 : layer.Width(string.Join(' ', line[..from]) + " ") + gaps[..from].Sum();
                var (x, y) = (left + before + layer.Width(run) / 2, bottom - layer.Size / 2d);
                var scale = layer.ScaleNow(run);
                var (halfWidth, halfHeight) = (scale * layer.HalfWidth(run), scale * layer.HalfHeight);
                upper.Append($"Dialogue: {times},{Style}{SequenceWordLayer.StyleSuffix},,0,0,0,,")
                    .Append($"{{\\an7\\pos({Number(x - halfWidth)},{Number(y - halfHeight)})\\bord0\\shad0\\1c{CaptionStyles.ToAssColor(box.Color)}&{hide}\\p4}}")
                    .Append(BoxPath(halfWidth * 2, halfHeight * 2, box.Radius * scale, box.Border * scale)).Append("{\\p0}\n")
                    // Over a filled box the outline would be a dark halo around the letters.
                    .Append($"Dialogue: {times},{Style}{SequenceWordLayer.StyleSuffix},,0,0,0,,{{\\pos({Number(x)},{Number(y)})")
                    .Append($"\\fscx{Number(scale * 100)}\\fscy{Number(scale * 100)}{(box.Border is null ? "\\bord0\\shad0" : "")}")
                    .Append($"\\1c{CaptionStyles.ToAssColor(layer.Color)}&{hide}}}{run}\n");
            }
            lower.Append($"Dialogue: {times},{Style},,0,0,0,,{{\\an1\\q2\\pos({Number(left)},{Number(bottom)}){hide}}}{Spaced(shown, gaps, layer.Tracking)}\n");
            first += line.Length;
        }
        return $"{lower}{upper}";
    }

    // Coordinates in eighths of a pixel (\p4), so growing is smooth. The inner contour of a hollow box runs the other way round.
    private static string BoxPath(double width, double height, double radius, double? border)
    {
        var path = Contour(0, radius, false);
        return border is { } inset ? path + " " + Contour(Math.Min(inset, Math.Min(width, height) / 2 - .5), radius - inset, true) : path;

        string Contour(double at, double corner, bool reversed)
        {
            var (l, t, r, b) = (at, at, width - at, height - at);
            var c = Math.Clamp(corner, 0, Math.Min(r - l, b - t) / 2);
            var k = c * (1 - .5522847498);
            var points = new (double X, double Y)[]
            {
                (l + c, t), (r - c, t), (r - k, t), (r, t + k), (r, t + c), (r, b - c), (r, b - k), (r - k, b), (r - c, b),
                (l + c, b), (l + k, b), (l, b - k), (l, b - c), (l, t + c), (l, t + k), (l + k, t), (l + c, t)
            };
            if (reversed) Array.Reverse(points);
            var text = new StringBuilder($"m {Point(points[0])}");
            for (var i = 1; i < points.Length; i += 4)
            {
                // A side and then its corner; read backwards, a corner and then its side.
                var steps = points[i..(i + 4)].Select(Point).ToArray();
                text.Append(reversed ? $" b {steps[0]} {steps[1]} {steps[2]} l {steps[3]}" : $" l {steps[0]} b {steps[1]} {steps[2]} {steps[3]}");
            }
            return text.ToString();
        }

        static string Point((double X, double Y) point) => FormattableString.Invariant($"{Math.Round(point.X * 8)} {Math.Round(point.Y * 8)}");
    }

    // The space itself is widened, so the letters keep their font and the line keeps its height.
    private static string Spaced(string[] pieces, double[] gaps, double tracking) => string.Concat(pieces.Select((piece, index) =>
        index == pieces.Length - 1 ? piece : gaps[index] < .01 ? piece + " " :
            $"{piece}{{\\fsp{Number(tracking + gaps[index])}}} {{\\fsp{Number(tracking)}}}"));

    private static string Number(double value) => value.ToString("0.#########", CultureInfo.InvariantCulture);
    private static string TextPosition(double x, double y, double opacity) =>
        $"{{\\pos({Number(x)},{Number(y)})\\alpha&H{(int)Math.Round((1 - opacity) * 255):X2}&}}";

    // ASS overrides are code. Substitute literal lookalikes before including user text.
    internal static string EscapeText(string text) => text.Replace('\\', '＼').Replace('{', '｛').Replace('}', '｝')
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
    internal const string TextFile = "sequence.ass";
    internal const string WordsFile = "words.ass";

    internal string Captions(SequenceReviewSpec spec) => Text(spec).Render();

    /// <summary>The look of a caption whose segment has no style of its own in the sequence. The size and the height of a saved cut
    /// belong to the vertical screen: another one keeps its letters and colours, and takes the size and the place from the geometry.</summary>
    internal CaptionVisualStyle DeliveredCaptionStyle(SequenceSegment segment)
    {
        var style = CaptionStyle(segment);
        if (Geometry == SequenceGeometry.Vertical) return style;
        var rest = Geometry.TextPresets["clean-caption"];
        return style with { FontSize = rest.Size, PositionY = (int)rest.Y };
    }

    /// <summary>The files <see cref="Compile"/> names in the graph for the same window.</summary>
    internal async Task WriteTextAsync(SequenceReviewSpec spec, string folder, CancellationToken ct)
    {
        var text = Text(spec);
        await File.WriteAllTextAsync(Path.Combine(folder, TextFile), text.RenderOthers(), ct);
        if (text.RenderWords() is { } words) await File.WriteAllTextAsync(Path.Combine(folder, WordsFile), words, ct);
    }

    /// <param name="spec">The window being rendered.</param>
    /// <param name="measuring">One event for each caption with every word enlarged at once: the largest area the block can
    /// take, which is what legibility has to measure.</param>
    internal SequenceAssDocument Text(SequenceReviewSpec spec, bool measuring = false)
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
        var margin = Geometry.CaptionMargin;
        var styles = captions.Select(c => c.SegmentId).Distinct().Select((id, index) => (id, name: $"Caption{index}", style: DeliveredCaptionStyle(segments[id])))
            .ToDictionary(item => item.id);
        var ass = new StringBuilder($"[Script Info]\nScriptType: v4.00+\nPlayResX: {Width}\nPlayResY: {Height}\nScaledBorderAndShadow: yes\nWrapStyle: 0\n\n[V4+ Styles]\n")
            .AppendLine("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding");
        var spoken = (Document.Assembly?.Segments ?? []).Where(s => s.TextFinish?.Settings.Highlight is not null)
            .SelectMany(s => s.Input.Captions.Where(cue => cue.Words is not null)
                .Select(cue => (Id: $"{s.Input.Id:N}:caption:{cue.Id}", Cue: cue))).ToDictionary(item => item.Id, item => item.Cue, StringComparer.Ordinal);
        foreach (var (id, name, style) in styles.Values)
        {
            if (finishing?.GetValueOrDefault(id)?.Settings.CaptionStyle is { } custom)
                ass.AppendLine(FinishStyle(name, custom, margin, title: false));
            else
                ass.AppendLine($"Style: {name},{style.FontName},{style.FontSize},{CaptionStyles.ToAssColor(style.TextColor)},{CaptionStyles.ToAssColor(style.HighlightColor)},&H90000000,&H78000000,-1,0,0,0,100,100,0,0,{Math.Max(1, style.BorderStyle)},{style.Outline},1,2,{margin},{margin},{Height - style.PositionY},1");
            if (!captions.Any(cue => cue.SegmentId == id && spoken.ContainsKey(cue.Id))) continue;
            // The lit word is drawn from its centre and never carries a second box over the block.
            if (finishing![id].Settings.CaptionStyle is { } type)
                ass.AppendLine(FinishStyle(name + SequenceWordLayer.StyleSuffix, type with { Box = false, Outline = type.Box ? 0 : type.Outline,
                    Shadow = type.Box ? 0 : type.Shadow, Align = "center" }, margin, title: true));
            else
                ass.AppendLine($"Style: {name}{SequenceWordLayer.StyleSuffix},{style.FontName},{style.FontSize},{CaptionStyles.ToAssColor(style.TextColor)},{CaptionStyles.ToAssColor(style.HighlightColor)},&H90000000,&H78000000,-1,0,0,0,100,100,0,0,1,{(style.BorderStyle == 3 ? 0 : style.Outline)},{(style.BorderStyle == 3 ? 0 : 1)},5,{margin},{margin},0,1");
        }
        foreach (var title in titles)
            ass.AppendLine(FinishStyle(TitleStyle(title), TypeFor(title), Geometry.TitleMargin, title: true));
        ass.AppendLine("\n[Events]").AppendLine("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text");
        var events = new List<SequenceAssEvent>();
        foreach (var cue in captions)
        {
            var (_, name, style) = styles[cue.SegmentId];
            var custom = finishing?.GetValueOrDefault(cue.SegmentId)?.Settings.CaptionStyle;
            var position = cue.Position ?? (custom is null ? null : new CaptionPosition(custom.X, custom.Y));
            var caption = new SequenceAssEvent(cue, 0, cue.Start, cue.End, name, position,
                custom is null && style.Uppercase, custom?.Align ?? "center", 1);
            if (spoken.TryGetValue(cue.Id, out var words))
                events.AddRange(Lit(caption with { Position = position ?? new(Width / 2d, style.PositionY) }, words,
                    segments[cue.SegmentId].StartFrame, custom, style, finishing![cue.SegmentId].Settings.Highlight!, measuring));
            else events.Add(caption);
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

        // One event while the title is still and one per frame while it moves or fades, on the same clock as every other layer.
        IEnumerable<SequenceAssEvent> TimedTitle(SequenceItem item, TimedTitle title)
        {
            var start = Math.Max(title.StartFrame, spec.StartFrame);
            var end = Math.Min(title.EndFrame, spec.EndFrame);
            for (var frame = start; frame < end;)
            {
                var (opacity, place) = (title.OpacityAt(frame), title.PlaceAt(frame));
                var next = frame + 1;
                while (next < end && title.OpacityAt(next) == opacity && title.PlaceAt(next) == place) next++;
                if (opacity > 0)
                    yield return new(item, 1, frame, next, TitleStyle(item), place, false,
                        title.Style.Align, opacity, title.LineColors);
                frame = next;
            }
        }

        string TitleStyle(SequenceItem title) => $"{(timed.ContainsKey(title.Id) ? "Timed" : "Title")}{title.SegmentId:N}";
        FinishType TypeFor(SequenceItem title) => timed.TryGetValue(title.Id, out var own) ? own.Style :
            finishing![title.SegmentId].Settings.TitleStyle ?? Geometry.TextPresets["safe-title"];
    }

    // One event for each lit word and one for each stretch between them, all with the same block underneath.
    private IEnumerable<SequenceAssEvent> Lit(SequenceAssEvent caption, SequenceCaption cue, long origin, FinishType? custom,
        CaptionVisualStyle style, CaptionHighlight highlight, bool measuring)
    {
        var file = custom is null ? InstalledFonts.BoldFile(style.FontName) : (Fonts ?? new SequenceFonts()).Resolve(custom).File;
        var words = SequenceWordCaptions.Highlights(cue, caption.Start - origin, caption.End - origin);
        var layer = new SequenceWordLayer(words, highlight.Color, highlight.Scale, FontMetrics.Load(file), custom?.Size ?? style.FontSize,
            custom?.Tracking ?? 0, custom?.Box ?? style.BorderStyle == 3, null, measuring)
        {
            Box = highlight.Box, Edge = custom is null ? 0 : custom.Outline + custom.Shadow,
            Alone = words.Count == 1, MaxWidth = Geometry.CaptionWidth
        };
        layer = layer.For(SequenceAssEvent.EscapeText(caption.Uppercase ? cue.Text.ToUpperInvariant() : cue.Text).Replace("\\N", " ", StringComparison.Ordinal));
        if (measuring)
        {
            yield return caption with { Words = layer };
            yield break;
        }
        var at = caption.Start;
        for (var index = 0; index < words.Count; index++)
        {
            var (from, to) = (words[index].From + origin, words[index].To + origin);
            if (from > at) yield return caption with { Start = at, End = from, Words = layer };
            // The entrance is one event for each frame, on the frame grid, so every render draws the same movement.
            for (var frame = 0; frame < highlight.Box?.MoveFrames && from < to && layer.Measurable; frame++, from++)
                yield return caption with { Start = from, End = from + 1, Words = layer with { Active = index, Frame = frame } };
            if (from < to) yield return caption with { Start = from, End = to, Words = layer with { Active = index } };
            at = to;
        }
        if (at < caption.End) yield return caption with { Start = at, Words = layer };
    }

    private string FinishStyle(string name, FinishType style, int margin, bool title)
    {
        var font = (Fonts ?? new SequenceFonts()).Resolve(style);
        var align = (style.Align switch { "left" => 1, "right" => 3, _ => 2 }) + (title ? 3 : 0);
        var color = CaptionStyles.ToAssColor(style.Color);
        return $"Style: {name},{font.Family},{style.Size},{color},{color},&H30000000,&H78000000," +
            $"{(font.Bold ? -1 : 0)},0,0,0,100,100,{Num(style.Tracking)},0,{(style.Box ? 3 : 1)}," +
            $"{Num(style.Outline)},{Num(style.Shadow)},{align},{margin},{margin},0,1";
    }
}

/// <summary>What a block of words needs to light one of them without moving the others.</summary>
internal sealed record SequenceWordLayer(IReadOnlyList<WordHighlight> Words, string Color, double Scale, FontMetrics? Metrics,
    int Size, double Tracking, bool Plate, int? Active, bool Measuring, bool Measurable = false)
{
    /// <summary>The box around the lit word. <see cref="Plate"/> is the other one, behind the whole line.</summary>
    internal CaptionWordBox? Box { get; init; }
    /// <summary>How far the outline and the shadow of the other words go past their letters.</summary>
    internal double Edge { get; init; }
    /// <summary>Frames since the word was lit, while it is coming in. Null is a word that has settled.</summary>
    internal long? Frame { get; init; }
    internal bool Alone { get; init; }
    internal bool Boxed => Box is not null;
    // What is left between a box at the peak of its movement and the next letters.
    private const double Clearance = 6;
    internal const string StyleSuffix = "Word";
    /// <summary>The widest line: the screen without the margins of the caption style.</summary>
    internal double MaxWidth { get; init; } = SequenceGeometry.Vertical.CaptionWidth;

    /// <summary>Without exact widths (a font that cannot be read, or letters it does not have) the word only changes
    /// colour, inside the block: scaling it there would push the rest of the line on every word.</summary>
    internal SequenceWordLayer For(string text) => this with { Measurable = Metrics is not null &&
        SequenceWordCaptions.Pieces(text).All(piece => Metrics.Width(piece, Size, Tracking) is not null) };

    internal double Width(string text) => Metrics!.Width(text, Size, Tracking) ?? 0;

    /// <summary>The enlargement of one word: the one asked for, or less when that would not fit the safe width even alone.</summary>
    internal double ScaleOf(string run) => Math.Max(1, Math.Min(Scale, MaxWidth / Math.Max(1, 2 * HalfWidth(run))));

    /// <summary>Half of the word with the padding of its box, at rest. A word almost as wide as the safe area gets less padding.</summary>
    internal double HalfWidth(string run) => Width(run) / 2 +
        (Box is null ? 0 : Math.Min(Box.PaddingX, Math.Max(2, (MaxWidth - Width(run)) / 2)));
    internal double HalfHeight => Size / 2d + Box!.PaddingY;

    private double Overshoot(string run) => Box is null ? 0 :
        Math.Clamp(MaxWidth / Math.Max(1, 2 * HalfWidth(run)) - ScaleOf(run), 0, Box.Overshoot);

    /// <summary>The scale on this frame. Measuring takes the largest one of the movement.</summary>
    internal double ScaleNow(string run) => Measuring ? ScaleOf(run) + Overshoot(run) : Frame is not { } frame ? ScaleOf(run) :
        SequenceWordCaptions.EntranceScale(Alone ? Box!.EnterScale ?? 1 : 1, ScaleOf(run), Overshoot(run), Box!.MoveFrames, frame);

    /// <summary>Distance between two lines: a box at its largest does not reach the letters of the line beside it.</summary>
    internal double LineHeight => Math.Max(Size, Size / 2d + (Scale + Box!.Overshoot) * HalfHeight + Edge);

    /// <summary>What to add after each piece so that whichever word is lit, the space beside it is never narrower than the
    /// font's own. Only one word grows at a time, so a gap holds the larger of its two sides, not both.</summary>
    internal double[] Gaps(string[] line, int first)
    {
        var gaps = new double[line.Length];
        if (!Measurable) return gaps;
        foreach (var (from, to, growth) in Growth(line, first))
        {
            var room = growth;
            if (Box is not null)
            {
                // Settled, a box has the whole space of the font beside it. The peak of the movement may use part of that space.
                var run = string.Join(' ', line[from..to]);
                room = Math.Max(ScaleOf(run) * HalfWidth(run) - Width(run) / 2 + Edge, growth + Edge + Clearance - Width(" "));
            }
            if (from > 0) gaps[from - 1] = Math.Max(gaps[from - 1], room);
            if (to < line.Length) gaps[to - 1] = Math.Max(gaps[to - 1], room);
        }
        return gaps;
    }

    // How far each word of a line goes past its own place, on each side, while it is lit.
    private IEnumerable<(int From, int To, double Growth)> Growth(string[] line, int first)
    {
        foreach (var word in Words)
        {
            var from = Math.Max(0, word.FirstPiece - first);
            var to = Math.Min(line.Length, word.FirstPiece + word.Pieces - first);
            if (from >= to) continue;
            var run = string.Join(' ', line[from..to]);
            yield return (from, to, (ScaleOf(run) + Overshoot(run)) * HalfWidth(run) - Width(run) / 2);
        }
    }

    /// <summary>How far the first or the last word of a line goes past the line's own end while it is lit.</summary>
    internal double EndRoom(string[] line, int first) => !Measurable ? 0 : Growth(line, first)
        .Where(word => word.From == 0 || word.To == line.Length).Select(word => word.Growth).DefaultIfEmpty().Max();

    // The width the line needs whichever word is lit: its ends may grow outwards, and the text stays on its point.
    private double Reserved(string[] line, int first) => Width(string.Join(' ', line)) + Gaps(line, first).Sum() + 2 * EndRoom(line, first);

    /// <summary>Explicit lines stay; a line too wide is divided into the fewest lines, as even as possible.</summary>
    internal List<string[]> Lines(IEnumerable<string[]> lines)
    {
        if (!Measurable) return lines.ToList();
        var result = new List<string[]>();
        var first = 0;
        foreach (var line in lines)
        {
            var count = line.Length;
            // best[i]: fewest lines, then least uneven, for the pieces from i on.
            var best = new (int Lines, double Slack, int Next)[count + 1];
            for (var from = count - 1; from >= 0; from--)
            {
                best[from] = (int.MaxValue, 0, from + 1);
                for (var next = from + 1; next <= count; next++)
                {
                    var width = Reserved(line[from..next], first + from);
                    // Not a stop: the room kept at the ends depends on which word is there, so a longer line can need less.
                    if (width > MaxWidth && next > from + 1) continue;
                    var option = (Lines: best[next].Lines + 1, Slack: best[next].Slack + Math.Pow(MaxWidth - width, 2), Next: next);
                    if (option.Lines < best[from].Lines || option.Lines == best[from].Lines && option.Slack < best[from].Slack) best[from] = option;
                }
            }
            for (var from = 0; from < count; from = best[from].Next) result.Add(line[from..best[from].Next]);
            first += count;
        }
        return result;
    }
}
