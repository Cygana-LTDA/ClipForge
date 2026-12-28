using static ClipForge.Core.Color.ProposalSolver;

namespace ClipForge.Core.Color;

/// <summary>Auto Color Correction (docs/index.html#cor-automatico): from the measure of a shot, a careful starting point in <c>adjust</c>. A picture that is fine
/// gets nothing. A night, a sunset, a coloured light and a game look the same as a mistake to any measure, so the limits below leave them alone and say so.</summary>
public static class AutoColor
{
    /// <summary>The luminance at which a tint of the light is judged, so that it does not depend on how bright the picture is.</summary>
    private const double TintLight = .35;
    /// <summary>In OKLab chroma. Below the first the white is good; past the last the light has a colour of its own, which may be the intention.</summary>
    private const double GoodTint = .012, ColouredLight = .027;
    /// <summary>How close two tints are to be the same surface colour, and how far from grey a grey may arrive.</summary>
    private const double SameTint = .018, MostGreyTint = .11;
    /// <summary>The greys have to be this part of the picture and this spread from dark to bright: a wall alone is not evidence of the light.</summary>
    private const double LeastGreys = .15, LeastSpread = .7;

    private const double DarkTop = .78, WantedTop = .88, DarkMiddle = .30, BrightMiddle = .72, WantedMiddle = .64;
    /// <summary>A middle this close to the darkest point is a dark scene too, under a veil.</summary>
    private const double LeastRise = .26;
    private const double VeilBlack = .15, WantedBlack = .06, FlatTop = .90;
    private const double MostExposure = 1, LeastExposure = -.7, MostContrast = 1.35, LeastLift = -.12;

    /// <param name="shot">The whole shot.</param>
    /// <param name="neutral">Something the person says is white, grey or black, in the same shot. It decides the white alone, whatever the light.</param>
    /// <param name="skin">The skin in the same shot. It only holds back a white that would take the skin away from the colours of skin; its brightness is never judged.</param>
    /// <exception cref="ArgumentException">A measure of another version.</exception>
    public static GradeProposal Propose(ShotMeasure shot, ShotMeasure? neutral = null, ShotMeasure? skin = null)
    {
        shot.Check();
        neutral?.Check();
        skin?.Check();
        var (controls, notes) = (new List<ProposedControl>(), new List<string>());
        // A shot whose light changes is measured as a mean, which may suit none of its parts.
        var steady = 1 - .5 * GradeSpaces.Smooth(.1, .35, shot.Drift);
        if (shot.Drift > .2) notes.Add("A luz muda bastante dentro da tomada, ou há mais de uma cena nela. A proposta vale para a média; confira o começo e o fim.");
        White(shot, neutral, skin, controls, notes);
        Tones(shot, controls, notes);
        if (controls.Count == 0 && notes.Count == 0) notes.Add("Luz e branco já estão bons. Nada a propor.");
        return new([.. controls.Select(control => control with { Confidence = Math.Round(control.Confidence * steady, 2) })], notes);
    }

    internal static void White(ShotMeasure shot, ShotMeasure? neutral, ShotMeasure? skin, List<ProposedControl> controls, List<string> notes)
    {
        (double A, double B) tint;
        double confidence;
        string reason;
        if (neutral is not null)
        {
            if (neutral.Light.At(50) is < .1 || neutral.Clipping.MostHigh > .3)
            {
                notes.Add("A região marcada como branca ou cinza está escura demais ou estourada. Marque outra para acertar o branco.");
                return;
            }
            tint = Mean(neutral);
            (confidence, reason) = (.9, "para a região marcada ficar sem cor");
            if (Size(tint.A, tint.B) < GoodTint / 3) return;
        }
        else
        {
            var (found, greys, spread) = Tint(shot);
            var size = Size(found.A, found.B);
            if (greys < LeastGreys || spread < LeastSpread)
            {
                notes.Add("Não há cinza ou branco suficiente na imagem para saber a cor da luz. O branco ficou como está. Para acertar, marque algo que devia ser branco ou cinza.");
                return;
            }
            if (size < GoodTint) return;
            if (size > ColouredLight)
            {
                notes.Add($"A luz é {Colour(found)}. Pode ser de propósito, então o branco ficou como está. Para corrigir, marque algo que devia ser branco ou cinza.");
                return;
            }
            tint = found;
            confidence = .75 * (1 - .4 * GradeSpaces.Smooth(.018, ColouredLight, size)) * GradeSpaces.Smooth(LeastGreys / 2, 2 * LeastGreys, greys);
            reason = "os cinzas prováveis da imagem";
        }

        var (temperature, green) = Neutralise(OfTint(tint));
        // Towards green a wrong guess makes skin look ill, so a guess goes only half the way there.
        if (neutral is null && green < 0) green = Math.Round(green / 2);
        if (skin is not null)
        {
            var before = SkinTone.Of(skin);
            var after = SkinTone.Of(skin, Pixel([("temperature", temperature), ("tint", green)]));
            if (after.Away > before.Away + 3)
            {
                (temperature, green, confidence) = (Math.Round(temperature / 2), Math.Round(green / 2), confidence / 2);
                notes.Add("O branco pela metade: inteiro, ele afastaria a pele das cores de pele.");
            }
        }
        var why = neutral is null ? $"A imagem está {Colour(tint)}: {reason} mostram isso." : $"A região marcada está {Colour(tint)}. O ajuste é o que falta {reason}.";
        if (temperature != 0) controls.Add(new("temperature", temperature, why, confidence));
        if (green != 0) controls.Add(new("tint", green, why, confidence));
    }

    /// <summary>The tint of the light on which three independent readings agree: the brightest colours (Shades of Gray), the steps between neighbours (Grey Edge) and the
    /// most common near-grey. Each is wrong by itself when one colour rules the scene, and each in its own way, so only what they have in common counts:
    /// the point nearest to grey inside the triangle they make.</summary>
    internal static ((double A, double B) Tint, double Greys, double Spread) Tint(ShotMeasure shot)
    {
        var colours = shot.Colours.Select(colour => (Light: GradeSpaces.Decode(new Rgb(colour.R, colour.G, colour.B)), Top: Math.Max(colour.R, Math.Max(colour.G, colour.B)), colour.Share))
            .Select(colour => (colour.Light, Level: GradeSpaces.Encode(GradeSpaces.Luminance(colour.Light)), colour.Top, colour.Share))
            .Where(colour => colour.Top < .985 && colour.Level > .12).Select(colour => (colour.Light, colour.Level, colour.Share, Tint: TintOf(colour.Light))).ToArray();
        if (colours.Length == 0 || shot.Edges.G <= 0) return default;
        const double norm = 6;
        double Bright(Func<Rgb, double> channel) => Math.Pow(colours.Sum(colour => colour.Share * Math.Pow(channel(colour.Light), norm)), 1 / norm);
        var brightest = TintOf(new(Bright(light => light.R), Bright(light => light.G), Bright(light => light.B)));
        var edges = TintOf(shot.Edges);

        var (common, greys, spread) = ((A: 0d, B: 0d), 0d, 0d);
        foreach (var centre in colours.Where(colour => Size(colour.Tint.A, colour.Tint.B) < MostGreyTint))
        {
            var bands = new double[4];
            var (sum, a, b) = (0d, 0d, 0d);
            foreach (var other in colours)
            {
                var (da, db) = (other.Tint.A - centre.Tint.A, other.Tint.B - centre.Tint.B);
                var near = other.Share * Math.Exp(-(da * da + db * db) / (2 * SameTint * SameTint));
                (sum, a, b) = (sum + near, a + near * other.Tint.A, b + near * other.Tint.B);
                bands[Math.Min(3, (int)(other.Level * 4))] += near;
            }
            var reach = bands.Sum(Math.Sqrt);
            if (reach > spread) (common, greys, spread) = ((a / sum, b / sum), sum, reach);
        }
        return (Nearest(brightest, edges, common), greys, spread);
    }

    private static (double A, double B) TintOf(Rgb light)
    {
        var luminance = GradeSpaces.Luminance(light);
        if (luminance <= 0) return default;
        var lab = GradeSpaces.ToOklab(new(light.R * TintLight / luminance, light.G * TintLight / luminance, light.B * TintLight / luminance));
        return (lab.A, lab.B);
    }

    /// <summary>The coded colour of a grey under this light.</summary>
    private static Rgb OfTint((double A, double B) tint) => Coded(new(Math.Cbrt(TintLight), tint.A, tint.B));

    private static (double A, double B) Mean(ShotMeasure region)
    {
        var (r, g, b) = (0d, 0d, 0d);
        foreach (var colour in region.Colours)
        {
            var light = GradeSpaces.Decode(new Rgb(colour.R, colour.G, colour.B));
            (r, g, b) = (r + colour.Share * light.R, g + colour.Share * light.G, b + colour.Share * light.B);
        }
        return TintOf(new(r, g, b));
    }

    /// <summary>The point of a triangle nearest to the origin; the origin itself when it is inside.</summary>
    internal static (double A, double B) Nearest(params (double A, double B)[] corners)
    {
        var (best, least, sides) = ((0d, 0d), double.MaxValue, new double[3]);
        for (var i = 0; i < 3; i++)
        {
            var (from, to) = (corners[i], corners[(i + 1) % 3]);
            var (da, db) = (to.A - from.A, to.B - from.B);
            var length = da * da + db * db;
            var part = length == 0 ? 0 : Math.Clamp(-(from.A * da + from.B * db) / length, 0, 1);
            var point = (A: from.A + part * da, B: from.B + part * db);
            if (Size(point.A, point.B) < least) (best, least) = (point, Size(point.A, point.B));
            sides[i] = from.A * to.B - from.B * to.A;
        }
        return sides.All(side => side > 0) || sides.All(side => side < 0) ? (0, 0) : best;
    }

    private static string Colour((double A, double B) tint) => ((Math.Atan2(tint.B, tint.A) / GradeStyling.Degree + 360) % 360) switch
    {
        < 20 or >= 320 => "rosada", < 60 => "alaranjada", < 115 => "amarelada", < 175 => "esverdeada", < 230 => "azul-esverdeada", < 290 => "azulada", _ => "arroxeada"
    };

    private static void Tones(ShotMeasure shot, List<ProposedControl> controls, List<string> notes)
    {
        var (black, middle, top) = (shot.Light.At(.5), shot.Light.At(50), shot.Light.At(99.5));
        var cut = shot.Clipping.MostHigh;
        var made = new List<(string Name, double Value)>();
        // A grey through the controls chosen so far, by the layer itself.
        double After(double level) => Pixel(made)(new(level, level, level)).G;
        double Stops(double from, double to) => Solve([Exposure with { Least = LeastExposure, Most = MostExposure }], 0,
            at => [100 * (Pixel([.. made, ("exposure", at[0])])(new(from, from, from)).G - to)])[0];

        // The veil first: a washed picture has a low top too, and brightening it would be the wrong cure.
        if (black > VeilBlack && top < FlatTop)
        {
            // Around the pivot of the layer: the first end to arrive decides.
            var contrast = Math.Round(Math.Min(MostContrast, Math.Min((.5 - WantedBlack) / Math.Max(.05, .5 - black), (WantedTop + .06 - .5) / Math.Max(.05, top - .5))), 2);
            if (contrast > 1.02) Add("contrast", contrast, $"A imagem usa só de {Percent(black)} a {Percent(top)} da escala: está sem contraste.", .55);
        }
        var (brightest, half) = (After(top), After(middle));
        if (brightest < DarkTop && (half < DarkMiddle || half - After(black) < LeastRise))
            notes.Add("A cena é escura. Pode ser de propósito, como noite ou luz baixa, então a exposição ficou como está. Se devia ser clara, suba a exposição.");
        else if (brightest < DarkTop)
            // The top reaches its place, unless the middle would become a bright picture first.
            Add("exposure", Math.Max(0, Math.Min(Stops(top, WantedTop), Stops(middle, WantedMiddle))), $"A parte mais clara chega só a {Percent(brightest)} do branco: a gravação está escura.",
                .8 * GradeSpaces.Smooth(DarkMiddle - .1, DarkMiddle + .15, half));
        else if (half > BrightMiddle)
        {
            if (shot.Colours.Where(colour => Math.Min(colour.R, Math.Min(colour.G, colour.B)) > .88).Sum(colour => colour.Share) is > .4 and var white)
                notes.Add($"{Percent(white)} da imagem é quase branca. Pode ser um fundo branco, então a exposição ficou como está.");
            else
                Add("exposure", Math.Min(0, Stops(middle, WantedMiddle)), $"Metade da imagem está acima de {Percent(half)} do branco: a gravação está clara demais.", .5);
        }
        if (cut > .02) notes.Add($"{Percent(cut)} da imagem está estourada. O detalhe que se perdeu ali não volta com ajuste.");
        if (ProposalWarnings.Harsh(shot) is { } harsh) notes.Add(harsh);
        if (black > VeilBlack && After(black) is > VeilBlack and var left)
            Add("lift", Math.Round(Math.Max(LeastLift, (WantedBlack - left) / (1 - WantedBlack)), 3), $"O ponto mais escuro está em {Percent(left)}: há um véu cinza sobre os pretos.", .5);

        if (shot.Chroma < .012)
            notes.Add("A imagem quase não tem cor. Não dá para saber se a cena é cinza ou se a gravação perdeu a cor, então a saturação ficou como está. Se foi gravada em Log, falta converter antes de medir.");
        else if (made.Any(control => control.Name is "contrast" or "lift"))
        {
            var pixel = Pixel(made);
            var chroma = shot.Colours.Sum(colour => colour.Share * GradeStyling.Chroma(Lab(pixel(new(colour.R, colour.G, colour.B)))));
            if (chroma < .02) Add("saturation", 1.1, "A cor continua fraca depois de tirar o véu.", .35);
        }

        void Add(string name, double value, string reason, double confidence)
        {
            if (Math.Abs(value) < 1e-9) return;
            made.Add((name, value));
            controls.Add(new(name, value, reason, confidence));
        }
    }
}
