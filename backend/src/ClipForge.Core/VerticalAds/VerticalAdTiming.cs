using System.Text.Json;

namespace ClipForge.Core.VerticalAds;

public sealed record VerticalAdTimingWord(string Text, double Start, double End);

/// <summary>
/// Word timings written by the build (<c>&lt;work&gt;/timing.js</c>, <c>window.TIMING = {...};</c>). It is a build
/// artifact, not a versioned contract: callers use it to resolve anchors exactly like <c>adlib.resolve</c> and must
/// fall back to <see cref="VerticalAdEditContract.EarliestTime"/> when it cannot be read.
/// </summary>
public sealed record VerticalAdTiming(
    double EndCard,
    double Total,
    IReadOnlyDictionary<string, double> TakeOut,
    IReadOnlyDictionary<string, IReadOnlyList<VerticalAdTimingWord>> Words);

public static class VerticalAdTimingContract
{
    public const int MaximumCharacters = 16 * 1024 * 1024;

    public static VerticalAdParseResult<VerticalAdTiming> Parse(string script)
    {
        ArgumentNullException.ThrowIfNull(script);
        // Same extraction as ad_timing.load_timing: everything after the first "=", without the trailing ";".
        var separator = script.IndexOf('=');
        if (separator < 0)
            return VerticalAdParseResult<VerticalAdTiming>.Invalid("invalid_timing", "$", "timing.js não tem a forma window.TIMING = {...};");
        var json = script[(separator + 1)..].TrimEnd().TrimEnd(';');
        using var document = ContractReader.Parse(json, MaximumCharacters, out var parseError);
        if (document is null) return new(null, [parseError!]);
        var reader = new ContractReader();
        var root = document.RootElement;
        var endCard = reader.RequiredNumber(root, "endCard", "$.endCard", 0, 86_400);
        var total = reader.RequiredNumber(root, "total", "$.total", 0, 86_400);
        var takeOut = new Dictionary<string, double>(StringComparer.Ordinal);
        if (reader.RequiredArray(root, "takes", "$.takes") is { } takes)
        {
            var index = 0;
            foreach (var take in takes.EnumerateArray())
            {
                var path = $"$.takes[{index++}]";
                if (take.ValueKind != JsonValueKind.Object) { reader.Error("invalid_type", path, "Cada trecho deve ser um objeto."); continue; }
                var id = reader.RequiredString(take, "id", path + ".id", 32);
                var output = reader.RequiredNumber(take, "out", path + ".out", 0, 86_400);
                if (id is not null && output is not null) takeOut[id] = output.Value;
            }
        }
        var words = new Dictionary<string, IReadOnlyList<VerticalAdTimingWord>>(StringComparer.Ordinal);
        if (reader.RequiredObject(root, "words", "$.words") is { } map)
        {
            foreach (var property in map.EnumerateObject())
            {
                var path = $"$.words.{property.Name}";
                if (property.Value.ValueKind != JsonValueKind.Array) { reader.Error("invalid_type", path, "Deve ser uma lista."); continue; }
                var list = new List<VerticalAdTimingWord>();
                var index = 0;
                foreach (var word in property.Value.EnumerateArray())
                {
                    var wordPath = $"{path}[{index++}]";
                    if (word.ValueKind != JsonValueKind.Array || word.GetArrayLength() != 3 || word[0].ValueKind != JsonValueKind.String)
                    {
                        reader.Error("invalid_word", wordPath, "Cada palavra deve ser [texto, início, fim].");
                        continue;
                    }
                    var start = reader.ReadNumber(word[1], wordPath + "[1]", 0, 86_400, false, allowNull: false);
                    var end = reader.ReadNumber(word[2], wordPath + "[2]", 0, 86_400, false, allowNull: false);
                    if (start is not null && end is not null) list.Add(new(word[0].GetString()!, start.Value, end.Value));
                }
                words[property.Name] = list;
            }
        }
        if (reader.Errors.Count > 0 || endCard is null || total is null) return new(null, reader.Errors);
        return new(new VerticalAdTiming(endCard.Value, total.Value, takeOut, words), []);
    }

    /// <summary>Output second of an anchor, with the same rules as <c>adlib.resolve</c>; null with an error when it cannot resolve.</summary>
    public static double? Resolve(VerticalAdAnchor anchor, VerticalAdTiming timing, out string? error)
    {
        error = null;
        double? value = anchor.Kind switch
        {
            VerticalAdAnchorKind.Seconds => anchor.Seconds,
            VerticalAdAnchorKind.EndCard => timing.EndCard,
            VerticalAdAnchorKind.Total => timing.Total,
            VerticalAdAnchorKind.TakeStart => timing.TakeOut.TryGetValue(anchor.TakeId!, out var output) ? output : null,
            VerticalAdAnchorKind.WordIndex => timing.Words.TryGetValue(anchor.TakeId!, out var indexed) && anchor.WordIndex < indexed.Count
                ? indexed[anchor.WordIndex].Start : null,
            VerticalAdAnchorKind.Word => timing.Words.TryGetValue(anchor.TakeId!, out var list)
                ? list.Where(word => VerticalAdNames.NormalizeWord(word.Text) == VerticalAdNames.NormalizeWord(anchor.Word!))
                    .Skip(anchor.Occurrence - 1).Select(word => (double?)word.Start).FirstOrDefault()
                : null,
            _ => null,
        };
        if (value is null) error = $"A âncora \"{anchor.Raw}\" não existe no timing.js do último build.";
        return value + anchor.Offset;
    }
}
