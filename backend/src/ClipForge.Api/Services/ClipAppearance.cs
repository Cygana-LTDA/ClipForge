using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services;

/// <summary>What surrounds the picture of a simple cut. Every field starts with the look the cuts always had.</summary>
/// <remarks>
/// A cut or an <c>edit-document</c> without this object keeps the classic look and its exact render graph
/// (docs/index.html#aparencia-corte).
/// </remarks>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ClipAppearance(string Background = ClipAppearance.BlurredFit, bool ShowNumber = true,
    bool ShowTitle = true, bool ShowProgress = true)
{
    public const string BlurredFit = "blur";
    public const string FullScreen = "full-screen";
    internal static readonly ClipAppearance Classic = new();
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [JsonIgnore] internal bool FillsScreen => Background == FullScreen;

    internal static void Validate(ClipAppearance? appearance)
    {
        if (appearance is not null && appearance.Background is not (BlurredFit or FullScreen))
            throw new ArgumentException($"O fundo do corte deve ser {BlurredFit} ou {FullScreen}.");
    }

    /// <summary>Null for the classic look, so a cut that spells out the defaults is the same as one that omits them.</summary>
    internal static string? Serialize(ClipAppearance? appearance)
    {
        Validate(appearance);
        return appearance is null || appearance == Classic ? null : JsonSerializer.Serialize(appearance, Json);
    }

    internal static ClipAppearance? Parse(string? json) =>
        json is null ? null : JsonSerializer.Deserialize<ClipAppearance>(json, Json);
}
