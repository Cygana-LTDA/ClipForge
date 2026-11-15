using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public static partial class CaptionStyles
{
    public const string Karaoke = "karaoke";
    public const string Minimal = "minimal";
    public const string Tiktok = "tiktok";
    public const string Gaming = "gaming";
    public const string MrBeast = "mrbeast";
    public const string Clean = "clean";
    public const string Custom = "custom";
    private static readonly HashSet<string> Supported = new(StringComparer.OrdinalIgnoreCase)
    {
        Karaoke, Minimal, Tiktok, Gaming, MrBeast, Clean, Custom
    };
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public static string Normalize(string? value)
    {
        var normalized = string.IsNullOrWhiteSpace(value) ? Karaoke : value.Trim().ToLowerInvariant();
        if (!Supported.Contains(normalized))
            throw new ArgumentException($"Estilo de legenda inválido: {value}.");
        return normalized;
    }

    public static CaptionStyleOptions NormalizeOptions(string style, CaptionStyleOptions? value)
    {
        if (style != Custom) return new();
        value ??= new();
        var fontName = string.IsNullOrWhiteSpace(value.FontName) ? "Arial" : value.FontName.Trim();
        if (fontName.Length > 60 || !FontNamePattern().IsMatch(fontName))
            throw new ArgumentException("A fonte personalizada contém caracteres inválidos.");
        var textColor = NormalizeColor(value.TextColor, "#FFFFFF");
        var highlightColor = NormalizeColor(value.HighlightColor, "#FFE800");
        var fontSize = Math.Clamp(value.FontSize ?? 68, 32, 100);
        var position = value.Position?.Trim().ToLowerInvariant();
        if (position is not ("top" or "center" or "bottom")) position = "bottom";
        return new(fontName, textColor, highlightColor, fontSize, position);
    }

    public static string SerializeOptions(CaptionStyleOptions value) => JsonSerializer.Serialize(value, JsonOptions);

    public static CaptionStyleOptions ParseOptions(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return new();
        try { return JsonSerializer.Deserialize<CaptionStyleOptions>(json, JsonOptions) ?? new(); }
        catch (JsonException) { return new(); }
    }

    public static CaptionVisualStyle Resolve(string? styleValue, CaptionStyleOptions? optionsValue)
    {
        var style = Normalize(styleValue);
        var options = NormalizeOptions(style, optionsValue);
        return style switch
        {
            Minimal => new("Arial", 50, "#FFFFFF", "#FFFFFF", 2, 1, 1540, false, "{\\fad(120,120)}"),
            Tiktok => new("Arial", 64, "#FFFFFF", "#FF4FA3", 4, 3, 1460, true,
                "{\\fad(60,80)\\fscx88\\fscy88\\t(0,120,\\fscx100\\fscy100)}"),
            Gaming => new("Arial", 72, "#FFFFFF", "#69FF47", 6, 1, 1510, true,
                "{\\fad(50,80)\\frz-2\\fscx90\\fscy90\\t(0,110,\\frz0\\fscx104\\fscy104)\\t(110,190,\\fscx100\\fscy100)}"),
            MrBeast => new("Arial", 80, "#FFFFFF", "#FFE000", 7, 1, 1430, true,
                "{\\fad(50,80)\\fscx82\\fscy82\\t(0,120,\\fscx108\\fscy108)\\t(120,200,\\fscx100\\fscy100)}", true),
            Clean => new("Arial", 46, "#F5F5F5", "#F5F5F5", 3, 1, 1610, false, "{\\fad(160,160)}"),
            Custom => new(options.FontName!, options.FontSize!.Value, options.TextColor!, options.HighlightColor!, 5, 1,
                options.Position switch { "top" => 430, "center" => 1050, _ => 1510 }, true,
                "{\\fad(70,90)\\fscx92\\fscy92\\t(0,130,\\fscx100\\fscy100)}"),
            _ => new("Arial", 68, "#FFFFFF", "#FFE800", 5, 0, 1500, true,
                "{\\fad(70,90)\\fscx94\\fscy94\\t(0,130,\\fscx100\\fscy100)}")
        };
    }

    public static string ToAssColor(string color)
    {
        var hex = color.TrimStart('#');
        return $"&H00{hex[4..6]}{hex[2..4]}{hex[0..2]}";
    }

    private static string NormalizeColor(string? value, string fallback) =>
        value is not null && ColorPattern().IsMatch(value) ? value.ToUpperInvariant() : fallback;

    [GeneratedRegex("^[A-Za-z0-9 _-]+$")]
    private static partial Regex FontNamePattern();
    [GeneratedRegex("^#[0-9A-Fa-f]{6}$")]
    private static partial Regex ColorPattern();
}

public sealed record CaptionVisualStyle(
    string FontName,
    int FontSize,
    string TextColor,
    string HighlightColor,
    int Outline,
    int BorderStyle,
    int PositionY,
    bool HighlightWords,
    string Animation,
    bool Uppercase = false);
