using System.Globalization;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>How the halation and the grain of a grade are written for FFmpeg (docs/index.html#cor-halo-grao). The numbers come from
/// <see cref="GradeHalation"/> and <see cref="GradeGrain"/>. Every filter here gives the same pixels with any number of threads.</summary>
internal static class SequenceEffects
{
    /// <summary>Added to the recipe of a result with halation or grain. Bump when the filters or the plate change.</summary>
    internal const string Recipe = "/film-v1";
    /// <summary>Tells the live preview which effects its tables do not have: <c>halation</c>, <c>grain</c>.</summary>
    internal const string MissingHeader = "X-Color-Effects";

    internal static bool Act(SequenceDocument document) => SequenceGrades.Of(document).Any(grade => GradeEffects.Halates(grade) || GradeEffects.Grains(grade));

    internal static string Missing(GradeDocument grade) =>
        string.Join(',', new[] { GradeEffects.Halates(grade) ? "halation" : null, GradeEffects.Grains(grade) ? "grain" : null }.OfType<string>());

    /// <summary>The grain of a segment: its own, also one that is switched off, takes the place of the one of the sequence. Two grains on the same film do not exist.</summary>
    internal static GradeEffect? Grain(SequenceDocument document, AssemblySegment? segment) =>
        (segment?.VideoFinish?.Settings.Grade?.Grain ?? document.Assembly?.Grade?.Grain) is { } grain && GradeGrain.Acts(grain) ? grain : null;

    // What the grain adds to a frame of 1080 lines in H.264 (veryfast, crf 18), in bytes: five recordings, 26/12/2026. The size of the grain changes it little,
    // and its colour adds a tenth.
    private static readonly (double Amount, double Usual, double Most)[] Growth = [(0, 0, 0), (12, 4_000, 9_000), (25, 28_000, 48_000), (50, 81_000, 118_000), (100, 162_000, 213_000)];

    /// <summary>How much larger one frame of the file gets with this grain: what is usual and the most that was measured.</summary>
    internal static (double Usual, double Most) FrameGrowth(GradeEffect? grain)
    {
        if (!GradeGrain.Acts(grain)) return default;
        var (shadows, midtones, highlights) = GradeGrain.Zones(grain!);
        var amount = 100 * GradeGrain.Level(grain!) / GradeGrain.Strongest * Math.Max(shadows, Math.Max(midtones, highlights));
        var index = Array.FindIndex(Growth, 1, point => amount <= point.Amount) is > 0 and var found ? found : Growth.Length - 1;
        var (low, high) = (Growth[index - 1], Growth[index]);
        var part = (amount - low.Amount) / (high.Amount - low.Amount);
        var colour = GradeGrain.ChromaLevel(grain!) > 0 ? 1.1 : 1;
        return (colour * (low.Usual + part * (high.Usual - low.Usual)), colour * (low.Most + part * (high.Most - low.Most)));
    }

    /// <summary>The same for a whole sequence, each segment with the grain it has.</summary>
    internal static (long Usual, long Most) Grown(SequenceDocument document)
    {
        var assembly = document.Assembly?.Segments.ToDictionary(segment => segment.Input.Id);
        var parts = document.Segments.Select(segment => (Frames: segment.EndFrame - segment.StartFrame, Growth: FrameGrowth(Grain(document, assembly?.GetValueOrDefault(segment.Id))))).ToArray();
        return ((long)parts.Sum(part => part.Frames * part.Growth.Usual), (long)parts.Sum(part => part.Frames * part.Growth.Most));
    }

    /// <summary>What to tell the person before a grain is chosen. Null without one.</summary>
    internal static GradeNotice? SizeNotice(GradeDocument grade)
    {
        var (usual, most) = FrameGrowth(GradeEffects.Grains(grade) ? grade.Grain : null);
        const double minute = 60 * 30 / 1e6;
        return usual == 0 ? null : new(null, "grain-size", FormattableString.Invariant(
            $"O grão deve aumentar o arquivo em cerca de {Math.Max(1, Math.Round(usual * minute))} MB por minuto de vídeo, e em até {Math.Max(1, Math.Round(most * minute))} MB numa cena lisa."));
    }

    private static string Num(double value) => value.ToString("0.############", CultureInfo.InvariantCulture);
    private static string Hash(string text) => SequenceReviewService.Hash($"{Recipe}\n{text}")[..32];
    private const string Exact = "accurate_rnd+bitexact";

    /// <summary>The filters that spread the light, from one label to another.</summary>
    /// <param name="source">A picture of <c>gbrp16le</c> after the corrections and before the style.</param>
    /// <param name="name">Makes the labels of this one its own.</param>
    /// <param name="table">Receives the table that says how much light each colour gives.</param>
    internal static IEnumerable<string> Halo(GradeEffect halation, string source, string target, string name, ICollection<GradeFile> table)
    {
        var controls = new[] { GradeHalation.Threshold, GradeHalation.Hue, GradeHalation.Saturation }.Select(control => Num(GradeEffects.Number(halation, GradeHalation.Parameters, control)));
        var glow = new GradeFile($"brilho-{Hash(string.Join(' ', controls))}.cube", GradeFile.Nothing, GradeTable.DefaultSize, [])
        {
            Content = ct => SequenceGrades.Cube(GradeTable.Bake(GradeHalation.Source(halation), GradeTable.DefaultSize, ct: ct), ct)
        };
        table.Add(glow);
        var side = GradeHalation.Side(halation);
        // A whole-number convolution along the lines, twice, with the picture turned in between. FFmpeg's own Gaussian is recursive: its glow is not round and leaves steps.
        var line = $"convolution=0m='{string.Join(' ', GradeHalation.Kernel(halation))}':0rdiv=1/{GradeHalation.KernelSum}:0mode=row,transpose";
        var blur = $"{line},{line}";
        var (gain, ceiling) = GradeHalation.Force(halation);
        var tint = GradeHalation.Tint(halation);
        // Everything counts the light that is missing up to white: two of those multiplied are the light and the glow together, and no channel is ever cut.
        // «lutrgb» writes no more than 65280, and «blend» multiplies in 32 bits with a sign: 65280 × 32896 is as far as it goes, and leaves 32768 for black. What is lost
        // is a tenth of a level of 255 at the most.
        string Amount(double channel) => channel <= 0 ? "32896" : $"32896-round(32896*{Num(channel * ceiling)}*(1-exp(-{Num(gain / ceiling)}*val/65535)))";
        const string decode = "65280-round(65280*if(lte(val/65535,.04045),val/65535/12.92,pow((val/65535+.055)/1.055,2.4)))";
        const string encode = "round(65535*if(lte((32768-val)/32768,.0031308),max(0,32768-val)/32768*12.92,1.055*pow((32768-val)/32768,1/2.4)-.055))";
        static string Every(string formula) => $"lutrgb=r='{formula}':g='{formula}':b='{formula}'";
        string L(string part) => $"[{part}{name}]";
        const string down = "min(1,1920/max(iw,ih))";

        // Every segment of a window keeps the pictures of its own chain, fifty megabytes each in 4K, so what can be done on a small picture is done there.
        yield return $"[{source}]split{L("picture")}{L("given")}";
        yield return $"{L("picture")}{Every(decode)},split{L("light")}{L("shape")}";
        yield return $"{L("given")}scale=w='round(iw*{down})':h='round(ih*{down})':flags=area+{Exact},format=gbrp16le,lut3d=file={glow.Name}:interp=tetrahedral,extractplanes=g," +
            $"scale=w='max(18,round({side}*min(1,iw/ih)))':h='max(18,round({side}*min(1,ih/iw)))':flags=area+{Exact},split{L("small")}{L("smaller")}";
        yield return $"{L("small")}{blur},split{L("near")}{L("size")}";
        yield return $"{L("smaller")}scale=w='max(18,round(iw/{Num(GradeHalation.Far)}))':h='max(18,round(ih/{Num(GradeHalation.Far)}))':flags=area+{Exact},{blur}{L("wide")}";
        yield return $"{L("wide")}{L("size")}scale=w=rw:h=rh:flags=bicubic+{Exact}{L("far")}";
        yield return $"{L("near")}{L("far")}blend=all_expr='A*{Num(GradeHalation.Near)}+B*{Num(1 - GradeHalation.Near)}'{L("spread")}";
        // Grey while it grows: «scale» takes an RGB picture through YUV on the way, and black would come out as a haze.
        yield return $"{L("spread")}{L("shape")}scale=w=rw:h=rh:flags=bicubic+{Exact},format=gray16le,mergeplanes=format=gbrp16le:map0p=0:map1p=0:map2p=0," +
            $"lutrgb=r='{Amount(tint.R)}':g='{Amount(tint.G)}':b='{Amount(tint.B)}'{L("amount")}";
        yield return $"{L("light")}{L("amount")}blend=all_mode=multiply,{Every(encode)}[{target}]";
    }

    /// <summary>What makes two grains the same drawing.</summary>
    internal static string Identity(GradeEffect grain) => string.Join(' ', GradeGrain.Parameters.Keys.Select(control => Num(GradeEffects.Number(grain, GradeGrain.Parameters, control))));

    /// <summary>The plate of a grain for a screen: only its size and whether it has colour count.</summary>
    internal static GradeFile Plate(GradeEffect grain, int width, int height)
    {
        var size = Num(GradeEffects.Number(grain, GradeGrain.Parameters, GradeGrain.Size));
        return new($"grao-{Hash($"{size} {GradeGrain.ChromaLevel(grain) > 0} {width} {height}")}.yuv", GradeFile.Nothing, 0, [])
        { Content = ct => GradeGrain.Plate(grain, width, height, ct: ct) };
    }

    /// <summary>The filters that lay the grain over a picture of <c>yuv420p</c>.</summary>
    /// <param name="input">The number of the input with the plate.</param>
    /// <param name="start">The frame of the sequence that the first one of this picture is.</param>
    /// <param name="marks">How the picture writes its colours.</param>
    /// <param name="enable">The option that limits it to some frames, empty takes them all.</param>
    internal static IEnumerable<string> Grain(GradeEffect grain, string source, string target, string name, int input, int width, int height, int fps, long start, SourceColor marks, string enable)
    {
        string L(string part) => $"[{part}{name}]";
        // The same marks on the two sides, or FFmpeg converts one of them to the marks of the other.
        var tags = marks.Tags;
        var (black, luma, chroma) = tags.Range == "pc" ? (0, 255, 255) : (16, 219, 224);
        var alike = $"setparams=colorspace={tags.Matrix}:range={tags.Range}";
        var noise = $"(y-{GradeGrain.Middle})/{GradeGrain.Deviation}";
        // The same formula as GradeGrain.Offset.
        static string Place(int step, int start) => $"2*floor(mod(mod(mod(st(0,mod(mod(n+ld(9),65521)*{step}+{start},65521))*ld(0),65521)*ld(0),65521)*96/65521,100000))";
        string Corner(string quarter, int step, int seed) => $"st(9,{start})*0+{GradeGrain.Margin / 2}*mod({quarter},2)+{Place(step, seed)}";
        yield return $"[{input}:0]{alike},settb=1/{fps},loop=loop=-1:size=1,setpts=N,crop=w={width}:h={height}:x='{Corner("floor((n+ld(9)+1)/2)", 7919, 24_593)}':y='{Corner("n+ld(9)", 6007, 49_157)}':exact=1{L("plate")}";
        var light = $"x+round({Num(luma * GradeGrain.Level(grain))}*{Weight(grain, $"(x-{black})/{luma}")}*{noise})";
        if (GradeGrain.ChromaLevel(grain) <= 0)
        {
            yield return $"[{source}]format=yuv420p,{alike}{L("bare")}";
            yield return $"{L("bare")}{L("plate")}lut2=c0='{light}':c1=x:c2=x:shortest=1{(enable == "" ? "" : ":" + enable)}[{target}]";
            yield break;
        }
        // How much each chroma takes depends on the luma there, which «lut2» cannot see: the grain goes whole into a copy, and a mask brings it back.
        var tone = $"x+round({Num(chroma * GradeGrain.ChromaLevel(grain))}*{noise})";
        yield return $"[{source}]format=yuv420p,{alike},split=3{L("bare")}{L("under")}{L("read")}";
        yield return $"{L("bare")}{L("plate")}lut2=c0='{light}':c1='{tone}':c2='{tone}':shortest=1{L("grained")}";
        yield return $"{L("read")}extractplanes=y,split{L("all")}{L("half")}";
        yield return $"{L("all")}lut=y=255{L("lumas")}";
        yield return $"{L("half")}scale=w={width / 2}:h={height / 2}:flags=area+{Exact},lut=y='round(255*{Weight(grain, $"(val-{black})/{luma}")})',split{L("blues")}{L("reds")}";
        yield return $"{L("lumas")}{L("blues")}{L("reds")}mergeplanes=format=yuv420p:map0s=0:map0p=0:map1s=1:map1p=0:map2s=2:map2p=0{L("mask")}";
        yield return $"{L("under")}{L("grained")}{L("mask")}maskedmerge{(enable == "" ? "" : "=" + enable)}[{target}]";
    }

    /// <summary><see cref="GradeGrain.Weight"/> in the language of FFmpeg.</summary>
    private static string Weight(GradeEffect grain, string luma)
    {
        static string Smooth(string from, string length) => $"(st(1,clip((ld(0)-{from})/{length},0,1))*ld(1)*(3-2*ld(1)))";
        var (shadows, midtones, highlights) = GradeGrain.Zones(grain);
        return $"(st(0,{luma})*0+st(2,1-{Smooth(".15", ".35")})*0+st(3,{Smooth(".5", ".35")})*0+" +
            $"({Num(shadows)}*ld(2)+{Num(highlights)}*ld(3)+{Num(midtones)}*(1-ld(2)-ld(3)))*clip(min(ld(0),1-ld(0))/.15,0,1))";
    }
}

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The grain goes over the composed picture and not over each segment: what is held, faded or slid by a transition then gets the grain of its own
    /// frame once, and never an enlarged one.</summary>
    /// <param name="shown">The stretches of <see cref="Uppermost"/>.</param>
    /// <returns>The label of the picture with grain.</returns>
    private string Grained(List<string> graph, string picture, IEnumerable<(SequenceItem Item, long From, long To)> shown, SequenceReviewSpec spec, ICollection<GradeFile>? files, Func<string[], int> open)
    {
        var assembly = Document.Assembly?.Segments.ToDictionary(segment => segment.Input.Id);
        var grains = shown.Select(part => (part.From, part.To, Grain: SequenceEffects.Grain(Document, assembly?.GetValueOrDefault(part.Item.SegmentId))))
            .Where(entry => entry.Grain is not null).GroupBy(entry => SequenceEffects.Identity(entry.Grain!));
        var index = 0;
        foreach (var same in grains)
        {
            if (Marks is not { } marks || files is null) throw new InvalidOperationException("A sequência tem grão, e quem monta o render não preparou a chapa dele.");
            var grain = same.First().Grain!;
            var plate = SequenceEffects.Plate(grain, Width, Height);
            files.Add(plate);
            var input = open(["-threads", "1", "-protocol_whitelist", "file", "-f", "rawvideo", "-pixel_format", "yuv420p",
                "-video_size", $"{Width + GradeGrain.Margin}x{Height + GradeGrain.Margin}", "-framerate", $"{Fps}", "-i", plate.Name]);
            var spans = new List<(long From, long To)>();
            foreach (var (from, to) in same.Select(entry => (entry.From - spec.StartFrame, entry.To - spec.StartFrame)).Order())
                if (spans.Count > 0 && from <= spans[^1].To) spans[^1] = (spans[^1].From, Math.Max(to, spans[^1].To));
                else spans.Add((from, to));
            // The half-frame margins, as in the other layers: a time on the edge never falls to the wrong side.
            var enable = spans is [(0, var end)] && end == spec.EndFrame - spec.StartFrame ? ""
                : $"enable='{string.Join('+', spans.Select(span => $"between(t,({span.From}-0.5)/{Fps},({span.To}-0.5)/{Fps})"))}'";
            var next = $"grained{index}";
            graph.AddRange(SequenceEffects.Grain(grain, picture, next, $"g{index++}", input, Width, Height, Fps, spec.StartFrame, marks, enable));
            picture = next;
        }
        return picture;
    }

    /// <summary>Which filmed item says the grain of each stretch of the window: the one on the highest track, because only one grain is drawn over all of them.</summary>
    /// <param name="tracks">From the bottom to the top.</param>
    private static List<(SequenceItem Item, long From, long To)> Uppermost(IReadOnlyList<SequenceTrack> tracks, SequenceReviewSpec spec)
    {
        var free = new List<(long From, long To)> { (spec.StartFrame, spec.EndFrame) };
        var shown = new List<(SequenceItem Item, long From, long To)>();
        foreach (var track in tracks.Reverse())
        {
            var items = track.Items.Where(item => item.Start < spec.EndFrame && item.End > spec.StartFrame && item.Source is not null).ToArray();
            foreach (var item in items)
                shown.AddRange(free.Select(gap => (item, From: Math.Max(item.Start, gap.From), To: Math.Min(item.End, gap.To))).Where(part => part.From < part.To));
            foreach (var item in items)
                free = [.. free.SelectMany(gap => new[] { (gap.From, To: Math.Min(gap.To, item.Start)), (From: Math.Max(gap.From, item.End), gap.To) }).Where(gap => gap.From < gap.To)];
        }
        return shown;
    }
}
