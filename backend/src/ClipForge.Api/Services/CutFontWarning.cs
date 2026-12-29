using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

/// <summary>The warning a cut gives by itself, on its own screen and inside a sequence.</summary>
internal static class CutFontWarning
{
    /// <summary>A cut with its own font hands the name straight to libass, which replaces an unknown one without a word.
    /// Arial is what every style starts from, never a request.</summary>
    internal static string? MissingFont(EditDocument cut)
    {
        if (cut.Captions is not { Enabled: true, Style: { } style } || CaptionStyles.Normalize(style) != CaptionStyles.Custom) return null;
        var family = CaptionStyles.Resolve(style, cut.Captions.StyleOptions).FontName;
        return family == "Arial" || InstalledFonts.Has(family) ? null :
            $"A fonte «{family}» não existe nesta máquina. O vídeo sai com outra fonte, escolhida pelo sistema.";
    }
}
