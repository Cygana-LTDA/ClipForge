using System.Text.RegularExpressions;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>An imported table (docs/index.html#cor-entrada). The document points to it by the SHA-256 of the file; <see cref="GradeContext.Asset"/> brings the content.</summary>
internal sealed partial class LutLayer : GradeLayerType
{
    internal const string Technical = "technical", Creative = "creative", Ordinary = "bt709", Unknown = "unknown";

    public override string Name => "lut";

    public override IReadOnlyDictionary<string, GradeOptionSpec> Options { get; } = new Dictionary<string, GradeOptionSpec>
    {
        ["table"] = new(),
        // The file cannot say it: a technical one converts a recording, a creative one is a style over an ordinary picture.
        ["role"] = new([Technical, Creative]),
        ["expects"] = new([Ordinary, "hlg", "pq", .. GradeLogProfiles.All.Select(profile => profile.Name), Unknown]),
        ["produces"] = new([Ordinary, "hlg", "pq", .. GradeLogProfiles.All.Select(profile => profile.Name), Unknown])
    }.AsReadOnly();

    public override void Validate(GradeLayer layer)
    {
        if (layer.Options?.GetValueOrDefault("table") is not { } table || !Sha256().IsMatch(table))
            throw EditRefusal.Of(EditRefusal.OptionMissing, "diga em table qual LUT importada usar, pelo SHA-256 do arquivo (64 letras minúsculas e números).", ("control", "table"));
        if (layer.Options.GetValueOrDefault("role") is not { } role)
            throw EditRefusal.Of(EditRefusal.OptionMissing, $"diga em role se a LUT é técnica ({Technical}: converte a gravação) ou criativa ({Creative}: dá um estilo). O arquivo não traz essa informação.", ("control", "role"));
        if (role == Technical && (layer.Strength != 1 || layer.Keys?.ContainsKey(Grading.Strength) == true))
            throw EditRefusal.Of(EditRefusal.ConversionTakes, "uma LUT técnica converte a gravação e não tem força. Tire strength ou desligue a camada.", ("what", Grading.Strength));
    }

    public override GradePixel Compile(GradeLayer layer, GradeContext context)
    {
        var table = layer.Options!["table"];
        return context.Asset?.Invoke(table) ?? throw EditRefusal.OfLayer(EditRefusal.LutMissing, layer.Id, $"a LUT {table[..12]}… não está neste computador. Importe o arquivo de novo.");
    }

    [GeneratedRegex(@"\A[0-9a-f]{64}\z")] private static partial Regex Sha256();
}
