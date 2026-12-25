using ClipForge.Core;

namespace ClipForge.Api.Services.Scriptwriting;

/// <summary>
/// How long a narrative script may be, from the longest video of its format: 4 blocks and 20 paragraphs a minute
/// (a ten-minute video measured 187 paragraphs, about one a sentence). Never below the 40 and 200 that every script
/// had, so old scripts stay valid: horizontal (20 min) is 80 and 400; vertical (3 min) would be 12 and 60, and keeps
/// 40 and 200. A timeline has one scene per paragraph, so the renderer takes the same number.
/// </summary>
internal sealed record EnglishScriptLimits(int Minutes, int Blocks, int Paragraphs)
{
    public static EnglishScriptLimits For(FrameFormat format)
    {
        var minutes = format.MaxFrames / (format.Fps * 60);
        return new(minutes, Math.Max(40, minutes * 4), Math.Max(200, minutes * 20));
    }

    /// <summary>The narrative production only accepts 16:9 briefs, so its scripts are always the horizontal ones.</summary>
    public static EnglishScriptLimits Production { get; } = For(FrameFormat.Horizontal);
}
