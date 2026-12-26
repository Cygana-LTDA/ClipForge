using System.Collections.Concurrent;
using System.Globalization;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>What was measured of the grades of a plan. Measuring one with an imported table takes tenths of a second, and the one of the sequence is in every segment: a plan and
/// all the copies made of it by «with» share one of these.</summary>
internal sealed class GradeMemory
{
    private readonly ConcurrentDictionary<string, IReadOnlyList<GradeStage>> stages = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<GradeMaskPart, int> rangeSizes = new(ReferenceEqualityComparer.Instance);

    internal IReadOnlyList<GradeStage> Stages(GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts) =>
        stages.GetOrAdd(Grading.Signature(GradeEffects.Colours(grade)), _ => SequenceGrades.Stages(grade, luts));

    internal int RangeSize(GradeMaskPart range) => rangeSizes.GetOrAdd(range, MaskRange.Size);
}

/// <summary>What a plan says about the recording to whoever draws its colours.</summary>
/// <param name="Marks">How the pictures leave their tables. Null refuses to draw a grade.</param>
/// <param name="Silent">The recording does not say its matrix.</param>
/// <param name="Luts">The imported tables that the grades name, by SHA-256.</param>
/// <param name="Recording">The size of the picture that a segment decodes. Only a mask needs it.</param>
internal sealed record GradeInputs(SourceColor? Marks, bool Silent, IReadOnlyDictionary<string, CubeLut>? Luts, (int Width, int Height)? Recording, GradeMemory Memory);

/// <summary>Writes the colours of a plan in a graph of FFmpeg (docs/index.html#cor-render): the tables, the masks, the halo and the grain.</summary>
internal sealed class GradeGraph(GradeInputs inputs)
{
    // The mask graph, inside this class, reads it from here.
    private readonly GradeInputs inputs = inputs;

    private IReadOnlyList<GradeStage> StagesOf(GradeDocument grade) => inputs.Memory.Stages(grade, inputs.Luts);

    /// <summary>Puts the grades right after the picture of the original, before the blur, the background and the fit. All the tables follow each other in RGB:
    /// the picture only goes back to eight bits after the last one.</summary>
    /// <param name="source">The label of the picture.</param>
    /// <param name="passes">Each grade with its clock at the first frame, in the order they are applied.</param>
    /// <param name="open">Adds an input to the command and returns its number.</param>
    /// <param name="person">Adds the cut-out of the person, only when a mask asks for it.</param>
    /// <returns>The label of the graded picture.</returns>
    internal string Graded(List<string> graph, int i, string source, IReadOnlyList<(GradeDocument Grade, long Clock)> passes, long count, ICollection<GradeFile>? files, Func<string[], int> open,
        Func<PersonStream>? person = null)
    {
        if (inputs.Marks is not { } marks || files is null) throw new InvalidOperationException("O trecho tem ajuste de cor, e quem monta o render não preparou as tabelas dele.");
        var enter = Enter(passes.Select(pass => pass.Grade));
        if (passes.Any(pass => GradeSteps.HasPlaces(pass.Grade))) return Masked(graph, i, source, passes, marks, enter, count, files, open, person);
        var steps = passes.SelectMany(pass => Parts(pass.Grade).SelectMany(part => part.Halation is { } halation ? [(Table: (GradeStage?)null, Halation: halation, pass.Clock)]
            : StagesOf(part.Colours).Select(stage => (Table: (GradeStage?)stage, Halation: (GradeEffect?)null, pass.Clock)))).ToArray();
        // Only floats with haldclut: with integers in separate planes, it reads the table wrong (docs/index.html#cor-render).
        var floats = steps.Any(step => step.Table is { } table && Grading.IsAnimated(table.Part));
        var line = $"[{source}]{enter},format={(floats ? "gbrpf32le" : "gbrp16le")}";
        var (moved, spread) = (0, 0);
        foreach (var (table, halation, clock) in steps)
            line = halation is not null ? Halo(graph, line, $"{i}h{++spread}", halation, floats, files)
                : Table(graph, line, !Grading.IsAnimated(table!.Part) || moved++ == 0 ? $"{i}" : $"{i}n{moved}", table, clock, count, files, open);
        graph.Add($"{line},{marks.Back}[graded{i}]");
        return $"graded{i}";
    }

    /// <summary>A grade in the order it is drawn: its colours, or the two halves of them with the halo between. A part with a halo has nothing else.</summary>
    private static IEnumerable<(GradeDocument Colours, GradeEffect? Halation)> Parts(GradeDocument grade)
    {
        var (before, after) = GradeEffects.Halates(grade) ? GradeEffects.Split(grade) : new(GradeEffects.Colours(grade), GradeFile.Nothing);
        if (Grading.Acts(before)) yield return (before, null);
        if (GradeEffects.Halates(grade)) yield return (GradeFile.Nothing, grade.Halation);
        if (Grading.Acts(after)) yield return (after, null);
    }

    /// <summary>Spreads the light over the picture of a line of filters.</summary>
    /// <param name="floats">The line has fractions. The filters of the halo take whole numbers only.</param>
    /// <returns>The line, which goes on.</returns>
    private static string Halo(List<string> graph, string line, string name, GradeEffect halation, bool floats, ICollection<GradeFile> files)
    {
        graph.Add($"{line}{(floats ? ",scale=flags=bicubic,format=gbrp16le" : "")}[corrected{name}]");
        graph.AddRange(SequenceEffects.Halo(halation, $"corrected{name}", $"halo{name}", name, files));
        return $"[halo{name}]{(floats ? "scale=flags=bicubic,format=gbrpf32le" : "null")}";
    }

    /// <summary>From the original to RGB. The number of bits comes after it.</summary>
    private string Enter(IEnumerable<GradeDocument> grades) => $"scale=flags=bicubic{(inputs.Silent && grades.Any(SequenceGrades.FromLog) ? LogMatrix : "")}";

    /// <summary>Adds one table to the line of filters.</summary>
    /// <param name="name">Of the labels of a table that moves, only its own in the graph.</param>
    /// <returns>The line, which goes on.</returns>
    private string Table(List<string> graph, string line, string name, GradeStage stage, long clock, long count, ICollection<GradeFile> files, Func<string[], int> open)
    {
        if (!Grading.IsAnimated(stage.Part))
        {
            var still = SequenceGrades.Still(stage.Part, stage.Size, inputs.Luts);
            files.Add(still);
            return $"{line},{Lookup(still)}";
        }
        var moving = SequenceGrades.Moving(stage.Part, clock, count, stage.Size, inputs.Luts);
        files.Add(moving);
        var side = (int)Math.Round(Math.Pow(moving.Size, 1.5));
        // A raw file and not a pipe: FFmpeg opens every input before it draws, and a pipe that waits for its turn would lock the run.
        var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "gbrpf32le",
            "-video_size", $"{side}x{side}", "-framerate", $"{SequenceRenderPlan.Fps}", "-i", moving.Name]);
        graph.Add($"{line}[plain{name}]");
        graph.Add($"[{input}:0]settb=1/{SequenceRenderPlan.Fps},setpts='{SequenceGrades.Times(moving)}'[tables{name}]");
        return $"[plain{name}][tables{name}]haldclut=interp=tetrahedral,settb=1/{SequenceRenderPlan.Fps}";
    }

    /// <summary>The picture in RGB with sixteen bits. FFmpeg goes straight from video to eight bits of RGB by a shortcut that takes the colour of the nearest
    /// sample, and an edge comes out tens of levels away from the same edge through a table (docs/index.html#cor-previa).</summary>
    internal const string Rgb = "scale=flags=bicubic,format=gbrp16le";
    internal const string LogMatrix = ":in_color_matrix=bt709";

    private static string Lookup(GradeFile still) => $"lut3d=file={still.Name}:interp=tetrahedral";

    /// <summary>The picture in RGB through still tables, one after the other. With none, it only goes to RGB.</summary>
    internal static string ThroughTables(IEnumerable<GradeFile> still, bool log = false) => $"scale=flags=bicubic{(log ? LogMatrix : "")},format=gbrp16le{Lookups(still)}";

    /// <summary>The same tables, to go on from a picture that is already in RGB. Nothing without any.</summary>
    internal static string Lookups(IEnumerable<GradeFile> still) => string.Concat(still.Select(table => "," + Lookup(table)));

    /// <summary>The grain goes over the composed picture and not over each segment: what is held, faded or slid by a transition then gets the grain of its own
    /// frame once, and never an enlarged one.</summary>
    /// <param name="shown">The stretches of <see cref="SequenceRenderPlan.Uppermost"/>.</param>
    /// <returns>The label of the picture with grain.</returns>
    internal string Grained(List<string> graph, string picture, SequenceDocument document, IEnumerable<(SequenceItem Item, long From, long To)> shown, SequenceReviewSpec spec, ICollection<GradeFile>? files, Func<string[], int> open)
    {
        var (width, height) = (document.Geometry.Width, document.Geometry.Height);
        var assembly = document.Assembly?.Segments.ToDictionary(segment => segment.Input.Id);
        var grains = shown.Select(part => (part.From, part.To, Grain: SequenceEffects.Grain(document, assembly?.GetValueOrDefault(part.Item.SegmentId))))
            .Where(entry => entry.Grain is not null).GroupBy(entry => SequenceEffects.Identity(entry.Grain!));
        var index = 0;
        foreach (var same in grains)
        {
            if (inputs.Marks is not { } marks || files is null) throw new InvalidOperationException("A sequência tem grão, e quem monta o render não preparou a chapa dele.");
            var grain = same.First().Grain!;
            var plate = SequenceEffects.Plate(grain, width, height);
            files.Add(plate);
            var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "yuv420p",
                "-video_size", $"{width + GradeGrain.Margin}x{height + GradeGrain.Margin}", "-framerate", $"{SequenceRenderPlan.Fps}", "-i", plate.Name]);
            var spans = new List<(long From, long To)>();
            foreach (var (from, to) in same.Select(entry => (entry.From - spec.StartFrame, entry.To - spec.StartFrame)).Order())
                if (spans.Count > 0 && from <= spans[^1].To) spans[^1] = (spans[^1].From, Math.Max(to, spans[^1].To));
                else spans.Add((from, to));
            // The half-frame margins, as in the other layers: a time on the edge never falls to the wrong side.
            var enable = spans is [(0, var end)] && end == spec.EndFrame - spec.StartFrame ? ""
                : $"enable='{string.Join('+', spans.Select(span => $"between(t,({span.From}-0.5)/{SequenceRenderPlan.Fps},({span.To}-0.5)/{SequenceRenderPlan.Fps})"))}'";
            var next = $"grained{index}";
            graph.AddRange(SequenceEffects.Grain(grain, picture, next, $"g{index++}", input, width, height, SequenceRenderPlan.Fps, spec.StartFrame, marks, enable));
            picture = next;
        }
        return picture;
    }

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
        return drawing.Close(original, marks.Same, $"graded{i}", $"[{back.Take()}][{touched.Take()}]maskedmerge,settb=1/{SequenceRenderPlan.Fps}");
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
    private sealed class MaskGraph(GradeGraph owner, List<string> graph, string name, string format, long count, ICollection<GradeFile> files, Func<string[], int> open, Func<PersonStream>? person)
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
        private (int Width, int Height) Recording => owner.inputs.Recording ?? throw new InvalidOperationException("A máscara precisa do tamanho da gravação, e quem monta o render não o leu.");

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
            foreach (var stage in owner.StagesOf(part)) line = owner.Table(graph, line, $"mask{name}t{tables++}", stage, clock, count, files, open);
            return Add(line);
        }

        /// <summary>Joined in 16 bits also when the tables move: fractions keep what passes white, and half of a colour far above it would come out white. A still grade,
        /// the browser and the Core cut from 0 to 1 before they mix (docs/index.html#cor-mascaras).</summary>
        private Pad Mix(Pad below, Pad made, Mask mask) => Add($"[{Whole(below).Take()}][{Whole(made).Take()}][{Add($"[{mask.Picture.Take()}]{Grey}").Take()}]maskedmerge,settb=1/{SequenceRenderPlan.Fps}" +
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
            return new(Add($"[{first.Picture.Take()}][{second.Picture.Take()}]blend=all_mode={mode},settb=1/{SequenceRenderPlan.Fps}"), first.Every);
        }

        private Mask File(GradeFile file)
        {
            files.Add(file);
            var picture = file.Picture!;
            var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "gray16le",
                "-video_size", $"{picture.Width}x{picture.Height}", "-framerate", $"{SequenceRenderPlan.Fps}", "-i", file.Name]);
            return new(Add($"[{input}:0]settb=1/{SequenceRenderPlan.Fps},setpts='{SequenceGrades.Times(file)}'{Whole(picture.Width, picture.Height)}"), false);
        }

        private Mask Range(GradeDocument grade, GradeMaskPart part, Pad read, double none, double whole)
        {
            var (width, height) = Recording;
            var finish = MaskRange.Finishing(part, width, height);
            var (across, down) = (Math.Max(2, (int)Math.Round((double)width / finish.Divide)), Math.Max(2, (int)Math.Round((double)height / finish.Divide)));
            var table = SequenceMasks.Range(grade, part, owner.inputs.Memory.RangeSize(part));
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
            var all = masks.Select(mask => masks.Count == 1 || mask.Every ? mask : new Mask(Add($"[{mask.Picture.Take()}]fps={SequenceRenderPlan.Fps}:start_time=0,tpad=stop={count}:stop_mode=clone,trim=end_frame={count},settb=1/{SequenceRenderPlan.Fps}"), true))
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

    /// <summary>With nine places, as the plan writes its own numbers. <see cref="SequenceEffects"/> writes twelve: another number of places is another graph.</summary>
    private static string Num(double value) => value.ToString("0.#########", CultureInfo.InvariantCulture);
}
