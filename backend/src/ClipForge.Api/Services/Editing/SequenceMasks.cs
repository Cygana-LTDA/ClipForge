using System.Globalization;
using ClipForge.Core.Color;

namespace ClipForge.Api.Services.Editing;

/// <summary>The pictures of the masks of a grade (docs/index.html#cor-mascaras): the windows are drawn here and handed to FFmpeg in a file, and the ranges are read
/// by FFmpeg from the picture that enters the layer, through a table like the ones of the colours.</summary>
internal static class SequenceMasks
{
    /// <summary>Added to the recipe of a result that draws a mask. Bump when the filters or the way a mask is written change.</summary>
    internal const string Recipe = "/mask-v1";

    /// <summary>Windows in a row, as one picture for each frame where they change.</summary>
    /// <param name="grade">The one the mask belongs to.</param>
    /// <param name="windows">With their keys.</param>
    /// <param name="upper">Which of the two limits of <see cref="MaskWindows.Between"/> is drawn.</param>
    /// <param name="low">What the file says where the limit is 0, and <paramref name="high"/> where it is 1.</param>
    /// <param name="clock">Of the keys, at the first frame.</param>
    internal static GradeFile Windows(GradeDocument grade, IReadOnlyList<GradeMaskPart> windows, bool upper, double low, double high, (int Width, int Height) recording, long clock, long count)
    {
        var mask = new GradeMask(windows);
        var (width, height) = MaskWindows.Size(mask, recording.Width, recording.Height);
        var clocks = new List<long> { clock };
        if (GradeMasks.Moves(mask))
            for (var (frame, before) = (clock + 1, Numbers(GradeMasks.At(mask, clock))); frame < clock + count; frame++)
            {
                var now = Numbers(GradeMasks.At(mask, frame));
                if (now == before) continue;
                clocks.Add(frame);
                before = now;
            }
        // One that stands still is the same file on any frame.
        var moment = clocks.Count > 1 ? Text($"{SequenceReviewJson.Write(windows)} {clock} {count}") : Numbers(GradeMasks.At(mask, clock));
        return File(grade, Text($"{upper} {low:R} {high:R} {recording.Width} {recording.Height} {width} {height} {string.Join(';', windows.Select(One))}\n{moment}"), width, height, clocks, (at, ct) =>
        {
            var limits = MaskWindows.Between(GradeMasks.At(mask, at).Parts, recording.Width, recording.Height, (double)recording.Width / width);
            var value = (upper ? limits.High : limits.Low)!;
            return MaskWindows.Draw((x, y) => low + (high - low) * value(x, y), width, height, recording.Width, recording.Height, ct);
        });
    }

    /// <summary>The same value on the whole picture.</summary>
    internal static GradeFile Level(GradeDocument grade, double value, (int Width, int Height) recording) =>
        File(grade, Text($"{value:R} {recording.Width} {recording.Height}"), recording.Width, recording.Height, [0],
            (_, ct) => MaskWindows.Draw((_, _) => value, recording.Width, recording.Height, recording.Width, recording.Height, ct));

    /// <summary>The table that turns the colours of a range into its mask.</summary>
    internal static GradeFile Range(GradeDocument grade, GradeMaskPart range, int size) =>
        new($"faixa-{Key(Text($"{Numbers(new([range]))} {size}"))}.cube", grade, size, []) { Pixel = MaskRange.Picture(range) };

    private static GradeFile File(GradeDocument grade, string content, int width, int height, IReadOnlyList<long> clocks, Func<long, CancellationToken, byte[]> draw) =>
        new($"mascara-{Key(content)}.g16", grade, 0, clocks) { Picture = new(width, height, draw) };

    private static string Key(string content) => SequenceReviewService.Hash($"{Recipe}\n{content}")[..32];
    private static string Text(FormattableString text) => FormattableString.Invariant(text);
    private static string One(GradeMaskPart part) => Text($"{part.Type} {part.Combine} {part.Invert} {part.Strength:R}");

    /// <summary>What the drawing of a mask without keys depends on, always written the same way.</summary>
    private static string Numbers(GradeMask mask) => string.Join('\n', mask.Parts.Select(part =>
        Text($"{One(part)} {string.Join(' ', GradeMasks.Kinds[part.Type].Values.Keys.Select(name => GradeMasks.Number(part, name).ToString("R", CultureInfo.InvariantCulture)))} ") +
        string.Join(' ', (part.Points ?? []).Select(point => Text($"{point.X:R},{point.Y:R}")))));
}

/// <summary>Grey pictures of 16 bits, one for each clock of their file.</summary>
internal sealed record MaskPicture(int Width, int Height, Func<long, CancellationToken, byte[]> Draw)
{
    internal long Bytes => 2L * Width * Height;
}

/// <summary>The person cut out of the recording, already sampled as the picture of the segment is.</summary>
/// <param name="Label">A grey stream with one picture a frame, white on the person.</param>
internal sealed record PersonStream(string Label, int Width, int Height);

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The size of the picture that a segment decodes, turned as the file asks. Read only when some mask is drawn: its places are places of the recording.</summary>
    internal (int Width, int Height)? Recording { get; init; }

    /// <summary>Some segment draws a mask.</summary>
    internal bool HasMasks => SequenceGrades.Of(Document).Any(grade => GradeSteps.HasPlaces(grade));

    /// <summary>The same as <see cref="Graded"/>, for grades that change only a part of the picture.</summary>
    private string Masked(List<string> graph, int i, string source, IReadOnlyList<(GradeDocument Grade, long Clock)> passes, SourceColor marks, string enter, long count,
        ICollection<GradeFile> files, Func<string[], int> open, Func<PersonStream>? person)
    {
        var drawing = new MaskGraph(this, graph, $"{i}", passes.Any(pass => Grading.IsAnimated(pass.Grade)) ? "gbrpf32le" : "gbrp16le", count, files, open, person);
        var original = drawing.Open(source);
        var now = drawing.Add($"[{original.Take()}]{enter},format={drawing.Format}");
        foreach (var (grade, clock) in passes) now = drawing.Grade(now, grade, clock);
        if (marks.Converted || drawing.Everywhere) return drawing.Close(now, marks.Back, $"graded{i}");

        // To RGB and back, a hard edge of colour changes by tens of levels, and outside of the masks nobody asked for a change: there the picture is the one that arrived.
        var back = drawing.Add($"[{now.Take()}]{marks.Back}");
        var touched = drawing.Touched(marks);
        return drawing.Close(original, marks.Same, $"graded{i}", $"[{back.Take()}][{touched.Take()}]maskedmerge,settb=1/{Fps}");
    }

    /// <summary>The mask of one layer as a grey picture, also when the layer is off or would not change a colour yet.</summary>
    /// <param name="whole">The grade that the render draws. How it reads the recording may depend on what comes after the layer.</param>
    /// <param name="before">What makes the picture that enters the layer, with the halo when it comes before.</param>
    /// <returns>A label with 16 bits, at the size of the recording.</returns>
    internal string MaskOnly(List<string> graph, string source, GradeDocument whole, GradeDocument before, GradeMask mask, long clock, ICollection<GradeFile> files, Func<string[], int> open, Func<PersonStream>? person)
    {
        var drawing = new MaskGraph(this, graph, "only", Grading.IsAnimated(before) ? "gbrpf32le" : "gbrp16le", 1, files, open, person);
        var now = drawing.Add($"[{source}]{Enter([whole])},format={drawing.Format}");
        var drawn = drawing.Draw(before, mask, 1, drawing.Grade(now, before, clock), clock);
        return drawing.Close(drawn.Picture, "null", "mask");
    }

    /// <summary>Writes the part of a graph that divides the picture, colours it and joins it again. FFmpeg gives each output to one input only, so every use of a
    /// picture is counted and the copies are written at the end.</summary>
    private sealed class MaskGraph(SequenceRenderPlan plan, List<string> graph, string name, string format, long count, ICollection<GradeFile> files, Func<string[], int> open, Func<PersonStream>? person)
    {
        internal sealed class Pad(string label)
        {
            internal string Label => label;
            internal int Uses { get; private set; }
            internal string Take() => $"{label}u{Uses++}";
        }

        /// <param name="Every">One picture a frame. Otherwise only the frames where it changes, which FFmpeg holds until the next: a mask that stands still is made once.</param>
        internal sealed record Mask(Pad Picture, bool Every);

        private readonly List<Pad> pads = [];
        private readonly List<Mask> masks = [];
        private int tables, halos;
        /// <summary>Something was drawn on the whole picture, and not only inside the masks.</summary>
        internal bool Everywhere { get; private set; }
        private readonly Lazy<PersonStream> cut = new(() => (person ?? throw new InvalidOperationException("A máscara usa a pessoa, e quem monta o render não preparou o recorte dela."))());
        private Pad? cutPad;
        internal string Format => format;
        private (int Width, int Height) Recording => plan.Recording ?? throw new InvalidOperationException("A máscara precisa do tamanho da gravação, e quem monta o render não o leu.");

        internal Pad Open(string label)
        {
            var pad = new Pad(label);
            pads.Add(pad);
            return pad;
        }

        internal Pad Add(string chain)
        {
            var pad = Open($"mask{name}n{pads.Count}");
            graph.Add($"{chain}[{pad.Label}]");
            return pad;
        }

        /// <summary>The last picture, under the name the rest of the composition knows, and the copies of all the others.</summary>
        internal string Close(Pad last, string chain, string label, string? joined = null)
        {
            var enter = $"[{last.Take()}]";
            if (joined is null) graph.Add($"{enter}{chain}[{label}]");
            else
            {
                var plain = Add($"{enter}{chain}");
                graph.Add($"[{plain.Take()}]{joined}[{label}]");
            }
            foreach (var pad in pads.Where(pad => pad.Uses > 0))
                graph.Add($"[{pad.Label}]{(pad.Uses == 1 ? "null" : $"split={pad.Uses}")}{string.Concat(Enumerable.Range(0, pad.Uses).Select(use => $"[{pad.Label}u{use}]"))}");
            foreach (var pad in pads.Where(pad => pad.Uses == 0)) graph.Add($"[{pad.Label}]nullsink");
            return label;
        }

        /// <summary>A whole grade over a picture. The light of a halo spreads between two parts of it, and what reads the base after the halo reads the picture with it.</summary>
        internal Pad Grade(Pad now, GradeDocument grade, long clock)
        {
            foreach (var (colours, halation) in Parts(grade))
            {
                if (halation is not null)
                {
                    now = Add(Halo(graph, $"[{now.Take()}]null", $"mask{name}h{halos++}", halation, format != "gbrp16le", files));
                    Everywhere = true;
                    continue;
                }
                var plan = GradeSteps.Of(colours);
                var start = now;
                for (var index = 0; index < plan.Steps.Count; index++)
                {
                    if (index == plan.Base) start = now;
                    var step = plan.Steps[index];
                    var read = step.FromBase ? start : now;
                    var made = Through(read, step.Part, clock);
                    if (step.Mixes)
                    {
                        var mask = Draw(step.Part, step.Mask, step.Strength, read, clock);
                        if (step.Mask is not null) masks.Add(mask);
                        made = Mix(now, made, mask);
                    }
                    Everywhere |= step.Mask is null;
                    now = made;
                }
            }
            return now;
        }

        private Pad Through(Pad read, GradeDocument part, long clock)
        {
            var line = $"[{read.Take()}]null";
            foreach (var stage in plan.StagesOf(part)) line = plan.Table(graph, line, $"mask{name}t{tables++}", stage, clock, count, files, open);
            return Add(line);
        }

        /// <summary>Joined in 16 bits also when the tables move: fractions keep what passes white, and half of a colour far above it would come out white. A still grade,
        /// the browser and the Core cut from 0 to 1 before they mix (docs/index.html#cor-mascaras).</summary>
        private Pad Mix(Pad below, Pad made, Mask mask) => Add($"[{Whole(below).Take()}][{Whole(made).Take()}][{Add($"[{mask.Picture.Take()}]{Grey}").Take()}]maskedmerge,settb=1/{Fps}" +
            (format == "gbrp16le" ? "" : $",scale=flags=bicubic,format={format}"));

        private Pad Whole(Pad picture) => format == "gbrp16le" ? picture : Add($"[{picture.Take()}]scale=flags=bicubic,format=gbrp16le");

        // The mask in the three planes of a picture in RGB. «format» would pass by a matrix and round.
        private const string Grey = "mergeplanes=format=gbrp16le:map0s=0:map0p=0:map1s=0:map1p=0:map2s=0:map2p=0";

        /// <param name="mask">Null is the whole picture.</param>
        /// <param name="read">What the ranges look at.</param>
        internal Mask Draw(GradeDocument grade, GradeMask? mask, double strength, Pad read, long clock)
        {
            // A part with no strength leaves every value as it was.
            var parts = (mask?.Parts ?? []).Where(part => part.Strength != 0).ToArray();
            var (low, high) = mask is null ? (0d, strength) : mask.Invert ? (strength, 0d) : (0d, strength);
            if (mask is null) return File(SequenceMasks.Level(grade, strength, Recording));
            if (parts.All(part => GradeMasks.Kinds[part.Type].IsWindow) && parts.Any(part => part.Combine == GradeMasks.Add))
                return File(SequenceMasks.Windows(grade, parts, upper: false, low, high, Recording, clock, count));

            Mask? made = null;
            for (var index = 0; index < parts.Length;)
            {
                var part = parts[index];
                if (GradeMasks.Kinds[part.Type].IsWindow)
                {
                    var row = parts.Skip(index).TakeWhile(one => GradeMasks.Kinds[one.Type].IsWindow).ToArray();
                    index += row.Length;
                    // Nothing yet is 0 everywhere, and only an addition changes that.
                    if (made is not null && row.Any(one => one.Combine != GradeMasks.Add)) made = Blend(made, "darken", File(SequenceMasks.Windows(grade, row, true, 0, 1, Recording, clock, count)));
                    if (!row.Any(one => one.Combine == GradeMasks.Add)) continue;
                    var adds = File(SequenceMasks.Windows(grade, row, false, 0, 1, Recording, clock, count));
                    made = made is null ? adds : Blend(made, "lighten", adds);
                    continue;
                }
                index++;
                if (made is null && part.Combine != GradeMasks.Add) continue;
                // What Join does to the value before it, as a straight line from the part at 0 to the part at 1.
                var (none, whole) = part.Combine switch
                {
                    GradeMasks.Subtract => (1d, 1 - part.Strength), GradeMasks.Intersect => (1 - part.Strength, 1d), _ => (0d, part.Strength)
                };
                if (part.Invert) (none, whole) = (whole, none);
                var drawn = part.Type == GradeMasks.Range ? Range(grade, part, read, none, whole) : Person(part, none, whole);
                made = made is null ? drawn : Blend(drawn, part.Combine == GradeMasks.Add ? "lighten" : "darken", made);
            }
            return made is null ? File(SequenceMasks.Level(grade, low, Recording)) : (low, high) == (0, 1) ? made : new(Add($"[{made.Picture.Take()}]{Line(low, high)}"), made.Every);
        }

        /// <param name="first">The one with a picture for every frame, if any: the other is held.</param>
        private Mask Blend(Mask first, string mode, Mask second)
        {
            if (second.Every && !first.Every) (first, second) = (second, first);
            return new(Add($"[{first.Picture.Take()}][{second.Picture.Take()}]blend=all_mode={mode},settb=1/{Fps}"), first.Every);
        }

        private Mask File(GradeFile file)
        {
            files.Add(file);
            var picture = file.Picture!;
            var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "gray16le",
                "-video_size", $"{picture.Width}x{picture.Height}", "-framerate", $"{Fps}", "-i", file.Name]);
            return new(Add($"[{input}:0]settb=1/{Fps},setpts='{SequenceGrades.Times(file)}'{Whole(picture.Width, picture.Height)}"), false);
        }

        private Mask Range(GradeDocument grade, GradeMaskPart part, Pad read, double none, double whole)
        {
            var (width, height) = Recording;
            var finish = MaskRange.Finishing(part, width, height);
            var (across, down) = (Math.Max(2, (int)Math.Round((double)width / finish.Divide)), Math.Max(2, (int)Math.Round((double)height / finish.Divide)));
            var table = SequenceMasks.Range(grade, part, plan.rangeSizes.GetOrAdd(part, MaskRange.Size));
            files.Add(table);
            var chain = $"[{read.Take()}]{((across, down) == (width, height) ? "" : $"scale={across}:{down}:flags=area,")}format=gbrp16le,{Lookup(table)}";
            if (finish.Spread > 0) chain += Soft(finish.Spread / finish.Divide, ":planes=1") + $",colorlevels=gimin={Num(.5 - .5 / MaskRange.CleanContrast)}:gimax={Num(.5 + .5 / MaskRange.CleanContrast)}";
            if (finish.Blur > 0) chain += Soft(finish.Blur / finish.Divide, ":planes=1");
            // The green plane of a grey picture is the picture.
            return new(Add($"{chain},extractplanes=g{Bent(none, whole)}{Whole(across, down)}"), true);
        }

        private Mask Person(GradeMaskPart part, double none, double whole)
        {
            var (label, width, height) = cut.Value;
            cutPad ??= Open(label);
            var blur = GradeMasks.Number(part, "blur") * Math.Min(width, height);
            return new(Add($"[{cutPad.Take()}]format=gray16le{(blur > 0 ? Soft(blur, "") : "")}{Bent(none, whole)}{Whole(width, height)}"), true);
        }

        private static string Soft(double sigma, string planes) => $",gblur=sigma={Num(sigma)}:steps=2{planes}";

        /// <summary>To the size of the recording. Straight lines between the points keep 0 and 1 where the mask is empty and whole.</summary>
        private string Whole(int width, int height) => ((width, height) == Recording ? "" : $",scale={Recording.Width}:{Recording.Height}:flags=bilinear") + ",setsar=1";

        private static string Bent(double none, double whole) => (none, whole) == (0, 1) ? "" : "," + Line(none, whole);

        /// <summary>A grey picture whose 0 becomes one value and whose 1 becomes another. «lut» would be shorter, and cuts 16 bits at 65,280.</summary>
        private static string Line(double none, double whole) => (none, whole) == (1, 0) ? "negate" : $"{Grey},colorlevels=gomin={Num(none)}:gomax={Num(whole)},extractplanes=g";

        /// <summary>Where some mask is more than nothing, as a mask of the picture with the marks of the original. A sample of colour belongs to four of brightness: it counts
        /// when one of them does.</summary>
        internal Pad Touched(SourceColor marks)
        {
            var all = masks.Select(mask => masks.Count == 1 || mask.Every ? mask : new Mask(Add($"[{mask.Picture.Take()}]fps={Fps}:start_time=0,tpad=stop={count}:stop_mode=clone,trim=end_frame={count},settb=1/{Fps}"), true))
                .Aggregate((one, two) => Blend(one, "lighten", two));
            // Steep, not a step: FFmpeg overflows above some thirty thousand times. What stays below it is a five-thousandth of the effect.
            var (width, height) = Recording;
            var grey = Add($"[{all.Picture.Take()}]{Grey},colorlevels=gimax={Num(1d / 4096)},extractplanes=g,format=gray");
            const string one = "lut=c0='if(gt(val,0),255,0)'";
            if (marks.Rgb)
                return Add($"[{grey.Take()}]{one},mergeplanes=format=gbrp:map0s=0:map0p=0:map1s=0:map1p=0:map2s=0:map2p=0");
            var (light, colour) = (Add($"[{grey.Take()}]{one}"), Add($"[{grey.Take()}]scale={(width + 1) / 2}:{(height + 1) / 2}:flags=area,setsar=1,{one}"));
            return Add($"[{light.Take()}][{colour.Take()}]mergeplanes=format=yuv420p:map0s=0:map0p=0:map1s=1:map1p=0:map2s=1:map2p=0,{marks.Named}");
        }
    }
}
