namespace ClipForge.Api.Services.Base;

/// <summary>Where the brand kits (colours, fonts and logos) are, from the root of the repository. They belong to every subject.</summary>
/// <remarks>The same folder as <c>module_home.BRANDS_DIR</c>. They do not move: the manifest of the animation cites their fonts
/// (docs/index.html#kits-de-marca).</remarks>
internal static class BrandKits
{
    internal const string Folder = "skills/clipforge-vertical-ad/brands";
}
