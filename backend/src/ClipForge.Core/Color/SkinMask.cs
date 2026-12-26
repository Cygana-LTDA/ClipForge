namespace ClipForge.Core.Color;

/// <summary>
/// The mask that <see cref="SkinCorrection"/> needs (docs/index.html#cor-mascaras): the colours around the skin that was measured, only where there is a person or a face.
/// The colour alone would also take wood, sand and brick; the person alone would also take the clothes. Every part can be changed afterwards.
/// </summary>
public static class SkinMask
{
    public const string RangeId = "pele", PersonId = "pessoa";
    /// <summary>How far from the skin that was measured, in degrees. A forehead and an arm of the same person are up to 11 apart (Xiao et al. 2017), and light and shade add to it.</summary>
    private const double HueReach = 22, HueSoftness = 16;

    /// <param name="skin">As it arrives at the layer: after the white, not as recorded.</param>
    /// <param name="person">Uses the cut-out of the person.</param>
    /// <param name="face">A window on the face, which leaves arms and hands out. Without the person it is what keeps the background out.</param>
    /// <exception cref="ArgumentException">Neither the person nor a window.</exception>
    public static GradeMask Of(SkinTone skin, bool person, GradeMaskPart? face = null)
    {
        if (!person && face is null) throw new ArgumentException("A máscara de pele precisa da pessoa recortada ou de uma janela no rosto. Só pela cor, madeira e areia entrariam junto.");
        // A few times the chroma that was seen, up and down: shade lowers it and warm light raises it. The light of the skin never takes part, so dark and light skin are chosen alike.
        var saturation = skin.Chroma / .32;
        var parts = new List<GradeMaskPart>
        {
            new(RangeId, GradeMasks.Range, Values: new Dictionary<string, double>
            {
                ["hueStart"] = Round(Turn(skin.Hue - HueReach)), ["hueEnd"] = Round(Turn(skin.Hue + HueReach)), ["hueSoftness"] = HueSoftness,
                ["saturationStart"] = Round(saturation * .45), ["saturationEnd"] = Round(Math.Min(1, saturation * 2.2)), ["saturationSoftness"] = Round(Math.Clamp(saturation * .4, .02, .5)),
                ["clean"] = 30, ["blur"] = .002
            })
        };
        if (person) parts.Add(new(PersonId, GradeMasks.Person, GradeMasks.Intersect));
        if (face is not null) parts.Add(face with { Combine = GradeMasks.Intersect, Invert = false });
        return new(parts);

        static double Turn(double degrees) => (degrees % 360 + 360) % 360;
        static double Round(double value) => Math.Round(value, 3);
    }
}
