using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>What the movement of a title needs from the fonts of the machine, and the kinds of movement the sequence does not
/// have (docs/index.html#ritmo-edicao).</summary>
internal static class SequenceTitleMotion
{
    /// <summary>The place of the animation engine for each of them, with the name a person would look for.</summary>
    private static readonly Dictionary<string, string> Missing = new(StringComparer.Ordinal)
    {
        ["repeat"] = "repetição (repeat) aqui", ["wobble"] = "tremor (wobble) aqui", ["path"] = "caminho (path)",
        ["formula"] = "fórmula (formula)", ["link"] = "valor ligado a outro (link)"
    };

    /// <summary>A sentence for a payload that did not parse because it asks for a movement of the animation engine.</summary>
    internal static string? Refusal(JsonElement payload) => Find(payload) is { } name
        ? $"A Edição ainda não tem {Missing[name]}. Use quadros-chave com uma destas curvas: {string.Join(", ", SequenceFinishing.Curves.Concat(SequenceCurves.Shapes))}."
            + (name is "repeat" or "wobble" ? $" Repetição e tremor valem na imagem do trecho, em settings.live: {string.Join(", ", SequenceLive.Parameters)}." : "") : null;

    private static string? Find(JsonElement value) => value.ValueKind switch
    {
        JsonValueKind.Object => value.EnumerateObject().Where(item => item.Name != "live").Select(item => Missing.ContainsKey(item.Name) ? item.Name : Find(item.Value)).FirstOrDefault(name => name is not null),
        JsonValueKind.Array => value.EnumerateArray().Select(Find).FirstOrDefault(name => name is not null),
        _ => null
    };

    /// <summary>Only for the titles of the request: one approved on another machine must not hold later edits because of a font.</summary>
    internal static string? Problem(SequenceDocument document, Guid id)
    {
        if (document.Assembly?.Titles?.FirstOrDefault(title => title.Id == id) is not { Keys: not null } title) return null;
        var (width, height) = Size(title, document.Geometry);
        return SequenceTitlePassage.Problem(title, width, height, document.Geometry);
    }

    /// <param name="screen">The screen of the sequence; null is the vertical.</param>
    internal static (double Width, double Height) Size(TimedTitle title, SequenceGeometry? screen = null)
    {
        // The width libass wraps at: the screen without the margins of the style.
        var wrap = (screen ?? SequenceGeometry.Vertical).TitleWidth;
        var style = title.Style;
        var metrics = FontMetrics.Load(new SequenceFonts().Resolve(style).File);
        // Without exact widths the text counts as wide: better to ask for a farther start than to show half a word at rest.
        double Width(string text) => metrics?.Width(text, style.Size, style.Tracking) ?? text.Length * (style.Size * .65 + style.Tracking);
        var (widest, lines) = (0d, 0);
        foreach (var line in SequenceTitles.Lines(title.Text))
        {
            var run = "";
            foreach (var word in line.Split(' ', StringSplitOptions.RemoveEmptyEntries))
            {
                if (run.Length != 0 && Width($"{run} {word}") > wrap) Close();
                run = run.Length == 0 ? word : $"{run} {word}";
            }
            Close();

            void Close()
            {
                widest = Math.Max(widest, Width(run));
                lines++;
                run = "";
            }
        }
        return (widest + 2 * style.Outline, lines * style.Size + 2 * style.Outline);
    }
}
