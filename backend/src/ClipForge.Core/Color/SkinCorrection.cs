using static ClipForge.Core.Color.ProposalSolver;

namespace ClipForge.Core.Color;

/// <param name="White">For the whole shot, in the layer of correction, before the skin.</param>
/// <param name="HueShift">What <c>hueHue</c> gets, in degrees, the same for every hue: the mask chooses the skin, not the curve.</param>
/// <param name="Saturation">What <c>saturation</c> gets.</param>
/// <param name="Before">The skin as recorded.</param>
/// <param name="Corrected">The skin after the white: what arrives at the layer of the shift, and what its mask looks for.</param>
/// <param name="After">The skin the layers give at full strength.</param>
public sealed record SkinProposal(GradeProposal White, double HueShift, double Saturation, SkinTone Before, SkinTone Corrected, SkinTone After, IReadOnlyList<string> Notes)
{
    public bool HasShift => HueShift != 0 || Saturation != 1;

    /// <summary>The shift as a layer that must receive the mask of the skin: without it, the whole picture turns. Null when the skin is fine.</summary>
    public GradeLayer? ToLayer(string id, double strength = 1) => HasShift ? SkinCorrection.Layer(id, HueShift, Saturation, strength) : null;

    /// <summary>The same shift, only on the skin (<see cref="SkinMask"/>).</summary>
    public GradeLayer? ToLayer(string id, GradeMask mask, double strength = 1) => ToLayer(id, strength) is { } layer ? layer with { Mask = mask } : null;
}

/// <summary>Skin Tone Correction (docs/index.html#cor-automatico): the white first, then one small turn of hue and chroma for the whole shot. The brightness of the skin
/// stays as recorded: the shift does not touch it, and the exposure gives back what the white would take.</summary>
public static class SkinCorrection
{
    /// <summary>Of the skin itself, in degrees and as a factor. More than this is not a small mistake of the camera.</summary>
    private const double MostTurn = 10, MostChromaChange = 1.2;
    /// <summary>With the hue this far from the ones of skin, the light has a colour.</summary>
    private const double ColouredLight = 25;
    /// <summary>Less than this nobody sees, and it is not worth a control.</summary>
    private const double LeastTurn = 1.5;
    /// <summary>The number of the curve stops where the turn does. The curve acts less on pale colours, but the mask also takes the rosier parts of the same face, which turn by the whole number.</summary>
    private static readonly Knob Hue = new("hueHue", 0, -MostTurn, MostTurn, 10, 1), Chroma = Saturation with { Least = .75, Most = 1.35 };

    /// <param name="skin">Only the skin: measured with the weights of a mask or inside a rectangle on the cheeks and the forehead.</param>
    /// <param name="shot">The whole shot, for the white. Null when the white was already corrected.</param>
    /// <param name="neutral">Something white or grey marked by the person, for the white.</param>
    /// <param name="reference">The skin of the same person in a shot with the right colour. Null uses only the limits of <see cref="SkinTone"/>.</param>
    /// <param name="mathVersion">The formulas of the document that receives the shift, which are the ones that draw it.</param>
    public static SkinProposal Propose(ShotMeasure skin, ShotMeasure? shot = null, ShotMeasure? neutral = null, ShotMeasure? reference = null, int mathVersion = Grading.MathVersion)
    {
        skin.Check();
        shot?.Check();
        neutral?.Check();
        reference?.Check();
        var (controls, whiteNotes, notes) = (new List<ProposedControl>(), new List<string>(), new List<string>());
        var before = SkinTone.Of(skin);
        if (shot is not null || neutral is not null) AutoColor.White(shot ?? neutral!, neutral, skin, controls, whiteNotes);
        if (controls.Count > 0)
        {
            var kept = Solve([Exposure with { Least = -.5, Most = .5 }], 0, at => [100 * (SkinTone.Of(skin, Pixel([.. Chosen(), ("exposure", at[0])])).Lightness - before.Lightness)])[0];
            // Less than this moves the skin by less than a thousandth.
            if (Math.Abs(kept) >= .02) controls.Add(new("exposure", kept, "Devolve à pele o brilho que o ajuste de branco mudaria.", controls[0].Confidence));
        }
        var white = Pixel(Chosen());
        var corrected = SkinTone.Of(skin, white);
        var proposal = new GradeProposal(controls, whiteNotes);

        var goal = reference is null ? corrected with
        {
            Hue = corrected.Hue + (corrected.Away == 0 ? 0 : Math.Sign(GradeStyling.Between(corrected.Hue, (SkinTone.LeastHue + SkinTone.MostHue) / 2)) * corrected.Away),
            Chroma = Math.Clamp(corrected.Purity, SkinTone.LeastPurity, SkinTone.MostPurity) * corrected.Lightness
        } : SkinTone.Of(reference) is var wanted ? wanted with { Chroma = wanted.Purity * corrected.Lightness } : corrected;
        if (reference is not null) notes.Add("A comparação de pele supõe a mesma pessoa nas duas tomadas. O brilho da pele não muda.");

        var turn = GradeStyling.Between(corrected.Hue, goal.Hue);
        if (corrected.Chroma < .02) return Stop("A pele quase não tem cor nesta gravação, então não dá para saber o matiz dela. Nada a propor.");
        if (corrected.Away > ColouredLight) return Stop("A pele está sob luz colorida, ou a região marcada não é pele. Nada a propor: acerte o branco com algo cinza ou marque outra região.");
        var factor = goal.Chroma / corrected.Chroma;
        if (Math.Abs(turn) > MostTurn || factor is > MostChromaChange or < 1 / MostChromaChange)
            notes.Add("A diferença é maior do que um ajuste pequeno de pele. A proposta vai só até o limite.");
        (turn, factor) = (Math.Clamp(turn, -MostTurn, MostTurn), Math.Clamp(factor, 1 / MostChromaChange, MostChromaChange));
        // A difference nobody sees is not worth a layer.
        if (Math.Abs(turn) < LeastTurn && Math.Abs(factor - 1) < .06) return Stop(notes.Count > 0 || controls.Count > 0 ? null : "A pele está dentro das cores de pele. Nada a propor.");

        // The curve of hue acts less on pale colours, so the number that turns this skin by the wanted degrees is found through the layer, up to the limit.
        var (a, b) = (corrected.Chroma * factor * Math.Cos((corrected.Hue + turn) * GradeStyling.Degree), corrected.Chroma * factor * Math.Sin((corrected.Hue + turn) * GradeStyling.Degree));
        double[] found = Solve([Hue, Chroma], .01, at =>
        {
            var made = Through(at[0], at[1]);
            var angle = made.Hue * GradeStyling.Degree;
            return [100 * (made.Chroma * Math.Cos(angle) - a), 100 * (made.Chroma * Math.Sin(angle) - b)];
        });
        if (Math.Abs(GradeStyling.Between(corrected.Hue, Through(found[0], found[1]).Hue)) < LeastTurn)
        {
            if (Math.Abs(turn) >= LeastTurn) notes.Add("A pele tem pouca cor nesta gravação, e girar o matiz dela quase não se veria. O matiz ficou como está.");
            found = [0, Math.Abs(factor - 1) < .06 ? 1 : Solve([Chroma], .01, at => [100 * (Through(0, at[0]).Chroma - corrected.Chroma * factor)])[0]];
        }
        return new(proposal, found[0], found[1], before, corrected, Through(found[0], found[1]), notes);

        IEnumerable<(string, double)> Chosen() => controls.Select(control => (control.Name, control.Value));
        SkinTone Through(double hue, double saturation)
        {
            var shift = Grading.Compile(new(Grading.Version, mathVersion, [Layer("a", hue, saturation, 1)]));
            return SkinTone.Of(skin, colour => shift(white(colour)));
        }
        SkinProposal Stop(string? why)
        {
            if (why is not null) notes.Add(why);
            return new(proposal, 0, 1, before, corrected, corrected, notes);
        }
    }

    internal static GradeLayer Layer(string id, double hue, double saturation, double strength) => new(id, "adjust", Strength: strength,
        Values: saturation == 1 ? null : new Dictionary<string, double> { ["saturation"] = saturation },
        Curves: hue == 0 ? null : new Dictionary<string, GradePoint[]> { ["hueHue"] = [new(0, hue)] });
}
