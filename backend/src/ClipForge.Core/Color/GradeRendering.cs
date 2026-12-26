using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// From light in BT.2020 to a coded picture in BT.709, shared by the HDR and the Log conversions (docs/index.html#cor-entrada). Everything
/// is a function of one colour, so it fits the table and gives the same picture on every frame and machine.
/// </summary>
internal sealed class GradeRendering
{
    /// <summary>The controls that act on the light of the recording, before it is compressed: afterwards there is little left to recover.</summary>
    internal static Dictionary<string, FinishParameter> Controls() => new()
    {
        ["exposure"] = new(0, -4, 4, "stops"),
        ["highlights"] = new(0, -2, 2, "stops"), ["highlightsStart"] = new(1, 0, 3, "stops"),
        ["shadows"] = new(0, -2, 2, "stops"), ["shadowsStart"] = new(-1, -4, 0, "stops")
    };

    /// <summary>Distance from the start of a zone to its full effect. With 2 stops at most, the picture never turns over: 1 - 1.5 × 2 / 4 is still positive.</summary>
    private const double Zone = 4;
    /// <summary>Inside this part of the way to the edge of BT.709 no colour is pressed.</summary>
    private const double GamutKnee = .5;
    /// <summary>The chroma, in OKLab, from which a colour that does not fit goes darker rather than paler.</summary>
    private const double Vivid = .2;
    /// <summary>Above this luma, just past diffuse white, colour fades towards white. It is what film and the eye do, and it is also what the table needs: near
    /// white the screen has almost no colour left, and the edge of the gamut passes between two points of the table (error of 2 levels, against 0.7).</summary>
    private const double Fading = .7;
    private const double Gamma = 2.4;
    /// <summary>Report BT.2446-0 §3.1, target of 100 cd/m².</summary>
    private static readonly double sdr = Range(100);
    private static readonly GradeMatrix toBt709 = GradePrimaries.Bt2020.To(GradePrimaries.Bt709);

    private readonly double grey, exposure, highlights, highlightsStart, shadows, shadowsStart, peak, bend, hdr;

    /// <param name="grey">The light of the 18% card, from which the zones count their stops.</param>
    /// <param name="peak">The light that becomes white, in cd/m².</param>
    /// <param name="top">The brightest light the recording can bring. If the controls take it past the peak, what is above diffuse white bends to fit.</param>
    public GradeRendering(double grey, double exposure, double highlights, double highlightsStart, double shadows, double shadowsStart, double peak, double top)
    {
        (this.grey, this.exposure, this.highlights, this.highlightsStart, this.shadows, this.shadowsStart, this.peak) =
            (grey, exposure, highlights, highlightsStart, shadows, shadowsStart, peak);
        hdr = Range(peak);
        var highest = Math.Log2(Zones(top) / GradeHdr.White);
        var room = Math.Log2(peak / GradeHdr.White);
        bend = highest > room + 1e-9 ? 1 / (room * room) - 1 / (highest * highest) : 0;
    }

    private static double Range(double nits) => 1 + 32 * Math.Pow(nits / 10_000, 1 / Gamma);

    private double Zones(double light)
    {
        var stop = Math.Log2(light / grey) + exposure;
        var change = exposure;
        if (highlights != 0) change += highlights * GradeSpaces.Smooth(highlightsStart, highlightsStart + Zone, stop);
        if (shadows != 0) change += shadows * GradeSpaces.Smooth(-shadowsStart, -shadowsStart + Zone, -stop);
        return light * Math.Pow(2, change);
    }

    /// <summary>One brightness, in cd/m², as it goes into the curve.</summary>
    private double Light(double light)
    {
        light = Zones(light);
        if (bend > 0 && light > GradeHdr.White)
        {
            var above = Math.Log2(light / GradeHdr.White);
            light = GradeHdr.White * Math.Pow(2, above / Math.Sqrt(1 + bend * above * above));
        }
        return Math.Min(light, peak);
    }

    /// <summary>The luma of the ordinary picture, by the three steps of BT.2446-0 method A (Table 1, read in the Report).</summary>
    internal static double Tone(double luma, double hdr)
    {
        var perceived = Math.Log(1 + (hdr - 1) * luma) / Math.Log(hdr);
        var pressed = perceived <= .7399 ? 1.0770 * perceived
            : perceived < .9909 ? (-1.1510 * perceived + 2.7811) * perceived - .6302
            : .5 * perceived + .5;
        return (Math.Pow(sdr, pressed) - 1) / (sdr - 1);
    }

    /// <param name="light">BT.2020, in cd/m², no channel below zero.</param>
    public Rgb Show(Rgb light)
    {
        var before = GradeHdr.Luminance(light);
        if (before <= 1e-9) return default;
        // The same factor on the three channels: the zones and the peak never change the hue.
        var scaled = light.Times(Light(before) / before / peak);
        var (red, green, blue) = (Math.Pow(scaled.R, 1 / Gamma), Math.Pow(scaled.G, 1 / Gamma), Math.Pow(scaled.B, 1 / Gamma));
        var luma = GradeHdr.Luminance(new(red, green, blue));
        var tone = Tone(luma, hdr);
        // Table 2: less colour, because a darker picture looks more saturated, and darker reds. Cb and Cr are written as differences.
        var factor = tone / (1.1 * luma);
        var up = Math.Clamp((tone - Fading) / (1 - Fading), 0, 1);
        factor *= 1 - up * up;
        var (blueness, redness) = ((blue - luma) * factor, (red - luma) * factor);
        var adjusted = tone - Math.Max(.1 * redness / 1.4746, 0);
        var picture = new Rgb(Linear(adjusted + redness), Linear(adjusted - (.2627 * redness + .0593 * blueness) / .6780), Linear(adjusted + blueness));
        var narrow = Fit(toBt709.Times(picture));
        return new(Coded(narrow.R), Coded(narrow.G), Coded(narrow.B));
    }

    private static double Linear(double value) => Math.CopySign(Math.Pow(Math.Abs(value), Gamma), value);
    private static double Coded(double light) => Math.CopySign(Math.Pow(Math.Abs(light), 1 / Gamma), light);

    /// <summary>
    /// Brings a colour the ordinary screen does not have to one it has, with the hue of OKLab kept: along a straight line to a grey, and only the outer part of the
    /// way is pressed, so that two different colours stay different and no channel is cut. The grey has the lightness of the colour when it is pale and goes
    /// to the middle one when it is vivid, the idea of Björn Ottosson's adaptive clipping (https://bottosson.github.io/posts/gamutclipping/). Here
    /// it goes there with no corner at white, because a table cannot follow one.
    /// </summary>
    internal static Rgb Fit(Rgb light)
    {
        var lab = GradeSpaces.ToOklab(light);
        var chroma = Math.Sqrt(lab.A * lab.A + lab.B * lab.B);
        if (chroma < 1e-9) return light;
        var middle = .5 + (lab.L - .5) / (1 + chroma * chroma / (Vivid * Vivid));
        var hue = Math.Atan2(lab.B, lab.A);

        // How far along the line the screen ends, as a part of the way to the colour.
        var (inside, outside) = (0d, 1 / GamutKnee);
        if (Holds(outside)) return light;
        for (var i = 0; i < 20; i++)
        {
            var part = (inside + outside) / 2;
            if (Holds(part)) inside = part; else outside = part;
        }
        var way = Knee(1 / Math.Max(inside, 1e-9), GamutKnee) * inside;
        return GradeSpaces.FromOklab(new(middle + way * (lab.L - middle), lab.A * way, lab.B * way));

        bool Holds(double part) => part * chroma <= GradeGamut.Limit(middle + part * (lab.L - middle), hue);
    }

    /// <summary>Nothing up to <paramref name="from"/>, and from there on always growing and never reaching 1.</summary>
    internal static double Knee(double value, double from)
    {
        if (value <= from) return value;
        var past = (value - from) / (1 - from);
        return from + (1 - from) * past / Math.Sqrt(1 + past * past);
    }
}
