using System.Globalization;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan
{
    /// <summary>What is known about the picture of the original. Null draws every background, covered or not.</summary>
    internal SourcePicture? Picture { get; init; }

    private bool Covers(EditLayout layout) => HiddenBackground.ByLayout(Picture,
        new(Written(layout.Scale), CropWidth: Written(layout.CropWidth), CropHeight: Written(layout.CropHeight)),
        Written(layout.PositionX * Width / 2), Written(layout.PositionY * Height / 2), even: true, Width, Height);

    private static double Written(double value) => double.Parse(Num(value), CultureInfo.InvariantCulture);

    /// <summary>The stretches of the original drawn in this window, in seconds.</summary>
    internal IEnumerable<(double Start, double End)> Drawn(SequenceReviewSpec spec) => Document.Segments
        .Where(segment => segment.StartFrame < spec.EndFrame && segment.EndFrame > spec.StartFrame)
        .Select(segment => ((double)segment.SourceStartSeconds, (double)segment.SourceEndSeconds)).Distinct();
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>The plan with the picture of the original, when knowing it can spare a background nobody sees.</summary>
    internal async Task<SequenceRenderPlan> ReadPictureAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, CancellationToken ct)
    {
        if (spec.EndFrame - spec.StartFrame < SourcePicture.WorthFrames || SequenceHorizontal.Is(plan.Document.Format)) return plan;
        var video = plan.Document.Source.Streams.First(stream => stream.Kind == "video");
        return plan with { Picture = await SourcePicture.ReadAsync(runner, source,
            video.Index.ToString(CultureInfo.InvariantCulture), plan.Drawn(spec), ct) };
    }
}
