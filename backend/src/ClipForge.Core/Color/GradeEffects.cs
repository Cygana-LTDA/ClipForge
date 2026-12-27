using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>Halation or grain: the two adjustments that look at the neighbours of a pixel or at the time, so no table of colours can hold them
/// (docs/index.html#cor-halo-grao). They are fields of the document and not layers, because their place is fixed and there is one of each.</summary>
/// <param name="Enabled">False keeps the numbers and draws nothing.</param>
/// <param name="Values">The controls, by name. An absent one has its default.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record GradeEffect(bool Enabled = true,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, double>? Values = null);

/// <summary>The two halves of a grade with halation: the light spreads over the corrected picture, and the style is made over both.</summary>
/// <param name="Before">The conversions of the recording and the corrections.</param>
/// <param name="After">Everything from the first style on. It has no layers when there is none.</param>
public sealed record GradeHalves(GradeDocument Before, GradeDocument After);

/// <summary>Where halation and grain enter a grade, and what their documents may say.</summary>
public static class GradeEffects
{
    /// <summary>True when the light spreads: the picture needs more than its colour tables.</summary>
    public static bool Halates(GradeDocument? grade) => grade?.Halation is { Enabled: true } halation && GradeHalation.Number(halation, GradeHalation.Strength) > 0;

    /// <summary>True when the picture gets grain.</summary>
    public static bool Grains(GradeDocument? grade) => GradeGrain.Acts(grade?.Grain);

    /// <summary>For who draws a grade only with tables of colours, as the vertical ad does (docs/index.html#cor-anuncio): an effect that is switched on, or the mask of a layer that is,
    /// would be lost without a word. The same rule as <c>ad_grade.validate_color_document</c>.</summary>
    /// <exception cref="ArgumentException">With what to take out, in Portuguese.</exception>
    public static void RequireColoursOnly(GradeDocument grade)
    {
        var on = new[] { (Effect: grade.Halation, Name: "halo (halation)"), (Effect: grade.Grain, Name: "grão de filme (grain)") }.Where(entry => entry.Effect is { Enabled: true }).Select(entry => entry.Name).ToArray();
        if (on.Length > 0) throw new ArgumentException($"O anúncio vertical ainda não desenha {string.Join(" nem ", on)}. Tire do grade ou desligue com \"enabled\": false.");
        // Also a mask of colours alone, which a table would hold: whether the ad takes a mask cannot depend on how it is cleaned.
        if (grade.Layers.FirstOrDefault(layer => layer.Enabled && layer.Mask is not null) is { } masked)
            throw new ArgumentException($"O anúncio vertical ainda não desenha máscara (mask), e a camada {masked.Name ?? masked.Id} tem uma. Tire a máscara ou desligue a camada com \"enabled\": false.");
    }

    /// <summary>The same grade with colours only.</summary>
    public static GradeDocument Colours(GradeDocument grade) => grade.Halation is null && grade.Grain is null ? grade : grade with { Halation = null, Grain = null };

    /// <summary>Divides a valid grade where the light spreads: after the conversions, the technical tables and the corrections that open the list, and before
    /// the first layer of any other kind. A correction that comes after a style stays there.</summary>
    public static GradeHalves Split(GradeDocument grade)
    {
        var colours = Colours(grade);
        var at = grade.Layers.TakeWhile(layer => !Grading.On(layer) || Corrects(layer)).Count();
        return new(colours with { Layers = [.. colours.Layers.Take(at)] }, colours with { Layers = [.. colours.Layers.Skip(at)] });
    }

    private static bool Corrects(GradeLayer layer) => layer.Type == "adjust" || GradeStages.IsConversion(layer) || GradeStages.IsTechnical(layer);

    /// <exception cref="ArgumentException">With the reason in Portuguese. Nothing is corrected.</exception>
    internal static void Validate(GradeDocument grade)
    {
        Check(grade.Halation, GradeHalation.Parameters, "Halo", "halation");
        Check(grade.Grain, GradeGrain.Parameters, "Grão", "grain");
        if (!Halates(grade)) return;
        var (before, after) = Split(grade);
        // The base is the picture from before the corrections, and the light was not spread over it. A technical table after the light makes a base that has it.
        if (before.Layers.Skip(GradeStages.Base(before.Layers)).Any(Grading.On) &&
            after.Layers.Where(Grading.On).TakeWhile(layer => !GradeStages.Converts(layer)).FirstOrDefault(layer => layer.Input == GradeBlend.Base) is { } reader)
            throw EditRefusal.OfLayer(EditRefusal.BaseUnderHalation, reader.Id, $"com o halo ligado, input base não funciona depois de uma correção, porque a imagem de base não tem o halo. Use input previous ou desligue o halo.");
    }

    /// <summary>A control as written, or its default.</summary>
    public static double Number(GradeEffect effect, IReadOnlyDictionary<string, FinishParameter> known, string name) =>
        effect.Values?.TryGetValue(name, out var value) == true ? value : known[name].Default;

    private static void Check(GradeEffect? effect, IReadOnlyDictionary<string, FinishParameter> known, string label, string effectName)
    {
        foreach (var (name, value) in effect?.Values ?? new Dictionary<string, double>())
        {
            if (!known.TryGetValue(name, out var parameter)) throw new ArgumentException($"{label}: controle que não existe ({name}). Use {string.Join(", ", known.Keys)}.");
            try { SequenceFinishing.Range(value, parameter, name); }
            catch (ArgumentException problem) { throw EditRefusal.Carry(new ArgumentException($"{label}: {problem.Message}", problem), problem, part: effectName); }
        }
    }
}
