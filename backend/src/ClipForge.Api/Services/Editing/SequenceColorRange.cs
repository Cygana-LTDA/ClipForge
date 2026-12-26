using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The original uses the whole range of values, as many phones record. A player that ignores the mark of the file would
    /// show the wrong contrast, so the horizontal is delivered in the range of television (docs/index.html#faixa-de-cor).</summary>
    internal bool FullRange { get; init; }
}

public sealed partial class SequenceReviewRenderer
{
    // Joined to the recipe only when it applies, so the results already made from every other original keep their signature.
    internal const string FullRangeRecipe = "-tv-range-v1";

    /// <summary>The vertical is left out on purpose: it delivers the range of the original, and a new export of an old
    /// revision has to come out as before. Any screen reads the marks of the original when a segment has a grade.</summary>
    /// <param name="reference">The other side of a comparison, which may have a grade when this one has none.</param>
    internal async Task<SequenceRenderPlan> ReadRangeAsync(SequenceRenderPlan plan, string source, CancellationToken ct, SequenceDocument? reference = null)
    {
        var lying = SequenceHorizontal.Is(plan.Document.Format);
        var graded = SequenceGrades.Acts(plan.Document) || reference is not null && SequenceGrades.Acts(reference);
        if (!lying && !graded) return plan;
        var video = plan.Document.Source.Streams.First(stream => stream.Kind == "video");
        var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-select_streams",
            video.Index.ToString(CultureInfo.InvariantCulture), "-show_entries", graded ? "stream=color_range,color_space,pix_fmt" : "stream=color_range,pix_fmt", "-of", "json", source],
            ct, timeout: TimeSpan.FromSeconds(30));
        return plan with { FullRange = lying && IsFullRange(probe.StandardOutput), Color = graded ? SourceColor.Read(probe.StandardOutput) : null };
    }

    internal static bool IsFullRange(string json)
    {
        using var document = JsonDocument.Parse(json);
        return document.RootElement.TryGetProperty("streams", out var streams) && streams.EnumerateArray().FirstOrDefault() is { ValueKind: JsonValueKind.Object } stream &&
            // The «yuvj» formats are full range by definition, and an old file may say nothing else.
            (Value(stream, "color_range") == "pc" || Value(stream, "pix_fmt")?.StartsWith("yuvj", StringComparison.Ordinal) == true);
    }
}
