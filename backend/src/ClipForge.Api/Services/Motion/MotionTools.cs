namespace ClipForge.Api.Services.Motion;

/// <summary>Locates the repository files the motion composer runs: the shared painter, the Chromium
/// renderer, the SVG rasterizer and the brand-kit fonts. Preview and export read the same files.</summary>
public sealed class MotionTools(string root)
{
    // Font files ship with the brand kits; every kit that uses a family carries an identical copy.
    private static readonly Dictionary<string, string> FontFiles = new(StringComparer.Ordinal)
    {
        ["Exo 2"] = "Exo2-VF.ttf",
        ["Urbanist"] = "Urbanist-VF.ttf",
    };

    public string Root { get; } = Path.GetFullPath(root);
    public string Renderer => Path.Combine(Root, "skills", "clipforge-vertical-ad", "renderer", "motion.cjs");
    public string SvgRasterizer => Path.Combine(Root, "skills", "clipforge-vertical-ad", "renderer", "svg.cjs");
    public string Compositor => Path.Combine(Root, "frontend", "src", "motion", "canvas.mjs");

    public static MotionTools From(IWebHostEnvironment environment) =>
        new(Path.Combine(environment.ContentRootPath, "../../.."));

    /// <summary>The local font file for a family, or null for Arial (system font) and unknown names.</summary>
    public string? FontFile(string family)
    {
        if (!FontFiles.TryGetValue(family, out var file)) return null;
        var brands = Path.Combine(Root, "skills", "clipforge-vertical-ad", "brands");
        if (!Directory.Exists(brands)) return null;
        return Directory.EnumerateDirectories(brands).Order(StringComparer.Ordinal)
            .Select(folder => Path.Combine(folder, "fonts", file)).FirstOrDefault(File.Exists);
    }
}
