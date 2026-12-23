namespace ClipForge.Core.Animation;

/// <summary>
/// What the user withdrew from the catalog, and what to use in its place. A saved document that names it is refused with
/// this message and never redrawn as something else. TS: <c>animation/src/catalog/retired.ts</c>; the shared fixtures
/// <c>documents/invalid/retired-*</c> compare both, message included.
/// </summary>
internal static class AnimationRetired
{
    private const string PixelPerson = "character.client com who \"pixel-person\"";

    private static readonly Dictionary<string, (string On, string Use)> Entries = new(StringComparer.Ordinal)
    {
        ["cast.counter"] = ("21/12/2026", "scene.reception-counter"),
        ["character.person"] = ("21/12/2026", PixelPerson),
        ["character.team"] = ("23/12/2026", PixelPerson),
        ["character.eye"] = ("23/12/2026", PixelPerson),
    };

    /// <summary>By element: values of one of its props.</summary>
    private static readonly Dictionary<string, HashSet<string>> Values = new(StringComparer.Ordinal)
    {
        ["character.client"] = new(["gecko", "pen-sketch", "armadillo", "multimeter", "fuzzy", "anteater", "penguin"], StringComparer.Ordinal),
    };

    public static string? Entry(string id) => Entries.TryGetValue(id, out var known)
        ? $"\"{id}\" foi retirado do catálogo em {known.On} e não volta com outro desenho. Use {known.Use}."
        : null;

    public static string? Value(string? id, string value) => id is not null && Values.TryGetValue(id, out var values) && values.Contains(value)
        ? $"O personagem \"{value}\" foi retirado de {id} em 23/12/2026 e não volta com outro desenho. Use {PixelPerson}."
        : null;
}
