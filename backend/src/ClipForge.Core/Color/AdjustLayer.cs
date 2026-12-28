using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// The correction itself. Fixed order, so that two people who write the same numbers get the same picture (docs/index.html#cor):
/// 1. exposure and white, in light; 2. contrast, wheels, tones and RGB curves, on each coded channel; 3. luma curve, in light with the
/// ratio between the channels kept; 4. saturation, vibrance and the five selective curves, in OKLab, all reading the colour that
/// arrives at this step, so that moving one curve does not change what another one catches. More saturation goes towards the limit of
/// BT.709 and never past it (<see cref="GradeGamut"/>).
/// </summary>
internal sealed class AdjustLayer : GradeLayerType
{
    /// <summary>The OKLab chroma that counts as saturation 1: the most vivid colours of BT.709 are near it.</summary>
    internal const double FullChroma = .32;
    /// <summary>Below the first value a hue is only noise, and the curves of hue do nothing; from the second on they act in full.</summary>
    private const double GreyChroma = .02, HueChroma = .06;
    /// <summary>Wider for brightness: there the noise of the colour would become noise of the light, which the eye sees first.</summary>
    private const double LumaGreyChroma = .03, LumaHueChroma = .12;
    /// <summary>Colours with more chroma than this are vivid already and vibrance leaves them.</summary>
    private const double VibranceChroma = .25;
    /// <summary>The luma curve multiplies the light by at most this; the rest arrives as grey. Without it, lifted blacks would turn their noise into colour.</summary>
    private const double MostRatio = 4;
    /// <summary>The least divisor of the wheels: strong gain with strong negative lift would otherwise turn the picture over.</summary>
    private const double LeastSpan = .05;

    public override string Name => "adjust";

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(new()
    {
        ["exposure"] = new(0, -4, 4, "stops"), ["temperature"] = new(0, -100, 100, "percent"), ["tint"] = new(0, -100, 100, "percent"),
        ["contrast"] = new(1, .5, 2, "factor"), ["contrastPivot"] = new(.5, .1, .9, "level"),
        ["lift"] = new(0, -.25, .25, "offset"), ["liftRed"] = new(0, -.25, .25, "offset"),
        ["liftGreen"] = new(0, -.25, .25, "offset"), ["liftBlue"] = new(0, -.25, .25, "offset"),
        ["gamma"] = new(1, .5, 2, "factor"), ["gammaRed"] = new(1, .7, 1.4, "factor"),
        ["gammaGreen"] = new(1, .7, 1.4, "factor"), ["gammaBlue"] = new(1, .7, 1.4, "factor"),
        ["gain"] = new(1, .25, 2, "factor"), ["gainRed"] = new(1, .25, 2, "factor"),
        ["gainGreen"] = new(1, .25, 2, "factor"), ["gainBlue"] = new(1, .25, 2, "factor"),
        ["offset"] = new(0, -.25, .25, "offset"), ["offsetRed"] = new(0, -.25, .25, "offset"),
        ["offsetGreen"] = new(0, -.25, .25, "offset"), ["offsetBlue"] = new(0, -.25, .25, "offset"),
        ["highlights"] = new(0, -100, 100, "percent"), ["shadows"] = new(0, -100, 100, "percent"),
        ["whites"] = new(0, -100, 100, "percent"), ["blacks"] = new(0, -100, 100, "percent"),
        ["saturation"] = new(1, 0, 2, "factor"), ["vibrance"] = new(0, -100, 100, "percent"),
        ["skinProtection"] = new(0, 0, 100, "percent"), ["skinHue"] = new(GradeSkin.Hue, 20, 90, "deg"), ["skinWidth"] = new(40, 30, 60, "deg")
    });

    private static readonly GradeCurveSpec Tone = new(0, 1, 0, 1, null, GradeCurveEnds.Extend, .04, "level", "level");
    /// <summary>Points 35° apart: narrower, the table of 65 misses the curve by more than one level (measured, docs/index.html#cor).</summary>
    private const double HueGap = 35;

    public override IReadOnlyDictionary<string, GradeCurveSpec> Curves { get; } = new Dictionary<string, GradeCurveSpec>
    {
        ["master"] = Tone, ["red"] = Tone, ["green"] = Tone, ["blue"] = Tone, ["luma"] = Tone,
        ["hueHue"] = new(0, 360, -60, 60, 0, GradeCurveEnds.Around, HueGap, "deg", "deg", MathVersion: 2),
        ["hueSaturation"] = new(0, 360, 0, 2, 1, GradeCurveEnds.Around, HueGap, "deg", "factor"),
        ["hueLuma"] = new(0, 360, .5, 1.5, 1, GradeCurveEnds.Around, HueGap, "deg", "factor"),
        ["lumaSaturation"] = new(0, 1, 0, 2, 1, GradeCurveEnds.Hold, .1, "lightness", "factor"),
        ["saturationSaturation"] = new(0, 1, 0, 2, 1, GradeCurveEnds.Hold, .1, "chroma", "factor")
    }.AsReadOnly();

    public override void Validate(GradeLayer layer)
    {
        // Falling faster than one degree per degree, the curve would send two hues past each other.
        if (Curve(layer, "hueHue") is { SteepestFall: < -.95 })
            throw EditRefusal.Of(EditRefusal.HueFolds, "hueHue: a curva desce tão depressa que um matiz passaria por cima do outro. Diminua o deslocamento ou afaste os pontos.", ("control", "hueHue"));
    }

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        double Value(string name) => Number(layer, name);
        var steps = new List<GradePixel>(4);

        var (exposure, temperature, tint) = (Value("exposure"), Value("temperature"), Value("tint"));
        if (temperature != 0 || tint != 0 || exposure != 0)
        {
            var white = temperature != 0 || tint != 0 ? GradeWhite.Matrix(temperature, tint) : new(1, 0, 0, 0, 1, 0, 0, 0, 1);
            var light = white.Times(Math.Pow(2, exposure));
            steps.Add(colour => GradeSpaces.Encode(light.Times(GradeSpaces.Decode(colour))));
        }

        var (red, green, blue) = (Channel(layer, "Red"), Channel(layer, "Green"), Channel(layer, "Blue"));
        if (red is not null || green is not null || blue is not null)
            steps.Add(colour => new(red?.Invoke(colour.R) ?? colour.R, green?.Invoke(colour.G) ?? colour.G, blue?.Invoke(colour.B) ?? colour.B));

        if (Curve(layer, "luma") is { } luma) steps.Add(colour => Luma(colour, luma));
        if (Intensity(layer, context.MathVersion) is { } intensity) steps.Add(intensity);

        return steps.Count switch
        {
            0 => null,
            1 => steps[0],
            _ => steps.Aggregate((first, second) => colour => second(first(colour)))
        };
    }

    /// <summary>What happens to one coded channel, or null when nothing does.</summary>
    private Func<double, double>? Channel(GradeLayer layer, string channel)
    {
        double Value(string name) => Number(layer, name);
        var steps = new List<Func<double, double>>(4);

        // Around the pivot in a straight line, like the contrast the editor already had.
        var (contrast, pivot) = (Value("contrast"), Value("contrastPivot"));
        if (contrast != 1) steps.Add(x => (x - pivot) * contrast + pivot);

        // The video style of OpenColorIO's GradingPrimary, with black at 0 and white at 1: lift leaves white, gain leaves black, gamma
        // leaves both and offset moves everything.
        var lift = Value("lift") + Value("lift" + channel);
        var shift = lift + Value("offset") + Value("offset" + channel);
        var slope = 1 / Math.Max(LeastSpan, 1 / (Value("gain") * Value("gain" + channel)) + lift);
        var power = 1 / (Value("gamma") * Value("gamma" + channel));
        if (shift != 0 || slope != 1) steps.Add(x => (x + shift) * slope);
        if (power != 1) steps.Add(x => Math.CopySign(Math.Pow(Math.Abs(x), power), x));

        var (highlights, whites, shadows, blacks) = (Value("highlights") / 100, Value("whites") / 100, Value("shadows") / 100, Value("blacks") / 100);
        if (highlights != 0) steps.Add(new Bend(.2, 1, 1, 1 - .8 * Math.Abs(highlights), highlights < 0).At);
        if (whites != 0) steps.Add(x => End(x, x - .5, .5, .9 * whites));
        if (shadows != 0) steps.Add(new Bend(0, .6, 1 - .8 * Math.Abs(shadows), 1, shadows > 0).At);
        if (blacks != 0) steps.Add(x => End(x, .4 - x, .4, .9 * blacks));

        if (Curve(layer, channel.ToLowerInvariant()) is { } own) steps.Add(own.At);
        if (Curve(layer, "master") is { } master) steps.Add(master.At);

        return steps.Count switch
        {
            0 => null,
            1 => steps[0],
            _ => steps.Aggregate((first, second) => x => second(first(x)))
        };
    }

    /// <summary>Whites and blacks: nothing changes up to where <paramref name="inside"/> is 0, and from there the slope goes evenly to
    /// <c>1 ± bend</c> at the end of the range, which moves. Past the end it goes on straight.</summary>
    private static double End(double x, double inside, double width, double bend) => inside <= 0 ? x
        : x + bend * (inside < width ? inside * inside / (2 * width) : inside - width / 2);

    /// <summary>Highlights and shadows: two parabolas between two points that stay where they are, from one slope to the other. It is the curve
    /// of OpenColorIO's GradingTone; going the other way uses its inverse, so that -50 undoes +50 exactly.</summary>
    private readonly struct Bend
    {
        private readonly double from, half, to, middle, slopeFrom, slopeTo;
        private readonly bool back;

        public Bend(double from, double to, double slopeFrom, double slopeTo, bool back)
        {
            (this.from, this.to, this.slopeFrom, this.slopeTo, this.back) = (from, to, slopeFrom, slopeTo, back);
            half = (to - from) / 2;
            middle = (from + to) / 2 + (slopeFrom - slopeTo) * half / 4;
        }

        public double At(double x)
        {
            // Whiter than white and blacker than black are not part of the tone being bent.
            if (x <= from || x >= to) return x;
            if (!back)
            {
                var t = (x - from) / half;
                if (t < 1) return from + t * (slopeFrom * half + t * (middle - from - slopeFrom * half));
                t = 2 - t;
                return to - t * (slopeTo * half + t * (to - middle - slopeTo * half));
            }
            return x < middle ? from + half * Root(middle - from - slopeFrom * half, slopeFrom * half, x - from)
                : to - half * Root(to - middle - slopeTo * half, slopeTo * half, to - x);
        }

        // a·t² + b·t = value, in the form that does not divide by an a close to zero.
        private static double Root(double a, double b, double value) => 2 * value / (b + Math.Sqrt(b * b + 4 * a * value));
    }

    private static Rgb Luma(Rgb colour, GradeCurve curve)
    {
        var light = GradeSpaces.Decode(colour);
        var before = GradeSpaces.Luminance(light);
        var after = GradeSpaces.Decode(curve.At(GradeSpaces.Encode(before)));
        var ratio = Math.Abs(before) < 1e-12 ? 1 : Math.Clamp(after / before, 0, MostRatio);
        var grey = after - before * ratio;
        return GradeSpaces.Encode(new Rgb(light.R * ratio + grey, light.G * ratio + grey, light.B * ratio + grey));
    }

    private GradePixel? Intensity(GradeLayer layer, int mathVersion)
    {
        var (saturation, vibrance) = (Number(layer, "saturation"), Number(layer, "vibrance") / 100);
        var (turn, vivid, bright) = (Curve(layer, "hueHue"), Curve(layer, "hueSaturation"), Curve(layer, "hueLuma"));
        var (byLuma, bySaturation) = (Curve(layer, "lumaSaturation"), Curve(layer, "saturationSaturation"));
        // From version 2 on, a turned colour fits what its new hue has. Version 1 let it out of the picture, and what was saved with it keeps that.
        var fits = turn is not null && mathVersion >= Curves["hueHue"].MathVersion;
        var hues = turn is not null || vivid is not null || bright is not null;
        if (saturation == 1 && vibrance == 0 && !hues && byLuma is null && bySaturation is null) return null;
        // Only vibrance spares skin; whoever asks for saturation asks it of everything.
        var skin = new GradeSkin(Number(layer, "skinHue"), Number(layer, "skinWidth"), Number(layer, "skinProtection") / 100);
        return colour =>
        {
            var lab = GradeSpaces.ToOklab(GradeSpaces.Decode(colour));
            var chroma = Math.Sqrt(lab.A * lab.A + lab.B * lab.B);
            var (factor, light, angle, darker) = (saturation, lab.L, 0d, 1d);
            if (vibrance != 0)
                factor *= 1 + vibrance * skin.Keep(lab) * GradeSpaces.Smooth(0, GreyChroma, chroma) * (1 - GradeSpaces.Smooth(0, VibranceChroma, chroma));
            if (byLuma is not null) factor *= byLuma.At(lab.L);
            if (bySaturation is not null) factor *= bySaturation.At(chroma / FullChroma);
            if (hues && chroma > GreyChroma)
            {
                var hue = Math.Atan2(lab.B, lab.A) * (180 / Math.PI);
                var part = GradeSpaces.Smooth(GreyChroma, HueChroma, chroma);
                if (vivid is not null) factor *= 1 + part * (vivid.At(hue) - 1);
                if (turn is not null) angle = part * turn.At(hue) * (Math.PI / 180);
                if (bright is not null)
                {
                    var brighter = 1 + GradeSpaces.Smooth(LumaGreyChroma, LumaHueChroma, chroma) * (bright.At(hue) - 1);
                    light *= brighter;
                    // Darker is less light of the same colour, which always exists; brighter with the chroma growing too often would not.
                    darker = Math.Min(1, brighter);
                }
            }
            // The limit is the one of the hue and of the light where the colour arrives. Darker needs none of its own: it takes light and chroma away together.
            if (fits)
            {
                // Less saturation counts before the fit, so that a colour that already fits because of it is not taken down twice.
                var (most, hue) = (Math.Max(light, lab.L), Math.Atan2(lab.B, lab.A));
                var (lit, fitted) = GradeGamut.Turn(most, hue, angle, chroma, Math.Min(factor, 1));
                if (chroma > 0) factor = fitted / chroma * (factor > 1 ? GradeGamut.Push(factor, fitted, GradeGamut.Edge(lit, hue + angle)) : 1);
                if (lit != most) light *= lit / most;
            }
            else if (factor > 1) factor = GradeGamut.Push(factor, chroma, GradeGamut.Limit(Math.Max(light, lab.L), Math.Atan2(lab.B, lab.A) + angle));
            factor *= darker;
            var (sin, cos) = angle == 0 ? (0d, factor) : (Math.Sin(angle) * factor, Math.Cos(angle) * factor);
            return GradeSpaces.Encode(GradeSpaces.FromOklab(new(light, lab.A * cos - lab.B * sin, lab.A * sin + lab.B * cos)));
        };
    }
}
