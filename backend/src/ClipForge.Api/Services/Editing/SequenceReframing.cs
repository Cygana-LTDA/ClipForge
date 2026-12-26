using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>A rectangle in the decoded source frame, normalized from its top-left corner.</summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceReframeRegion([property: JsonRequired] double X, [property: JsonRequired] double Y,
    [property: JsonRequired] double Width, [property: JsonRequired] double Height)
{
    [JsonIgnore] public double Right => X + Width;
    [JsonIgnore] public double Bottom => Y + Height;
    [JsonIgnore] public bool IsValid => double.IsFinite(X) && double.IsFinite(Y) && double.IsFinite(Width) &&
        double.IsFinite(Height) && X >= 0 && Y >= 0 && Width > 0 && Height > 0 && Right <= 1 && Bottom <= 1;
}

internal sealed record ReframeSample(long Frame, SequenceReframeRegion? Region, double? Confidence, string? Gap);
internal sealed record ReframeFinding(Guid? SegmentId, string? ItemId, string? TrackId, string? Label,
    long StartFrame, long EndFrame, string Status, string? Reason, long[] Cuts, ReframeSample[] Samples,
    long[] EvidenceFrames, AssemblyOperation? Operation,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] FollowReview[]? Review = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Message = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? Enlargement = null);
internal sealed record ReframeEvidence(long Frame, SequenceReviewArtifact? Source,
    SequenceReviewArtifact Current, SequenceReviewArtifact? Proposed);
internal sealed record SequenceReframeReport(string Schema, int Version, Guid RevisionId, string Signature,
    string SourceSha256, long StartFrame, long EndFrame, string Method, double MinConfidence,
    int OmittedItems, int OmittedGaps, bool ExternalTextGeometryPreserved, ReframeFinding[] Findings, ReframeEvidence[] Evidence,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] PersonFramingOptions? PersonFraming = null);

/// <summary>One segment of the horizontal with what was seen in it, on the frames of the sequence.</summary>
/// <param name="Start">Of the segment. <paramref name="Range"/> says what part of the original it shows.</param>
/// <param name="Cut">The framing of the saved cut, when the segment has no finishing of its own.</param>
internal sealed record ReframeShot(Guid SegmentId, TimedFinish<VideoFinish>? Finish, VideoFinish Cut, long Start, long Length,
    SequenceSourceRange Range, double FrameTicks, IReadOnlyList<ReframeSample> Samples);

internal static class SequenceReframing
{
    internal const string Schema = "clipforge.sequence-reframing";
    internal const int MaxItems = 8;
    internal const double MinConfidence = .70;
    private const double W = SequenceRenderPlan.VerticalWidth;
    private const double H = SequenceRenderPlan.VerticalHeight;
    private static readonly string[] Geometry = ["x", "y", "scaleX", "scaleY", "anchorX", "anchorY", "rotation"];

    // A person who turns or walks needs closer observations than a still frame does.
    internal const int FollowStep = 8;

    internal static long[][] Bursts(long length, int step = 15)
    {
        if (length < 7) return [Enumerable.Range(0, (int)length).Select(frame => (long)frame).ToArray()];
        // Cover either boundary with short bursts and take regular observations throughout.
        return Enumerable.Range(0, (int)((length - 7) / step) + 1).Select(i => (long)step * i)
            .Append(length - 7).Distinct().Select(start => new[] { start, start + 3, start + 6 }).ToArray();
    }

    /// <summary>A full-screen window that travels with the person. Null when there is no path to propose: too few
    /// observations, a picture without room to travel, or a movement someone already made.</summary>
    internal static (SetVideoFinish Operation, FollowReview[] Review)? Follow(Guid segmentId, TimedFinish<VideoFinish>? finish,
        VideoFinish cut, IReadOnlyList<ReframeSample> samples, long start, long length, int width, int height)
    {
        var existing = finish?.Settings ?? cut;
        if (HasManualGeometry(existing)) return null;
        var path = SequenceFollow.Plan(Observations(samples, start, manual: false), length, width, height);
        return path is null ? null : (Travelling(segmentId, finish, existing, path.Framing), OnSequence(path.Review, start));
    }

    /// <summary>The 16:9 window of each shot of the horizontal, in the order of the screen (docs/index.html#pessoa-deitada).</summary>
    /// <param name="width">Of the original as it is shown.</param>
    /// <param name="manual">The region came from the user, so there is no confidence to weigh.</param>
    internal static (string Status, string? Reason, string? Message, SetVideoFinish? Operation, FollowReview[]? Review)[] Frame(
        IReadOnlyList<ReframeShot> shots, int width, int height, PersonFramingOptions options, bool manual)
    {
        // What someone framed by hand keeps its place in the list, so that the cameras around it do not join through it.
        var byHand = shots.Select(shot => HasManualGeometry(shot.Finish?.Settings ?? shot.Cut)).ToArray();
        var framings = new Queue<PersonFraming>(SequenceHorizontalPerson.Plan(shots.Select((shot, index) => (shot, index)).Where(item => !byHand[item.index])
            .Select(item => new PersonShot(item.shot.Length, Observations(item.shot.Samples, item.shot.Start, manual),
                item.index == 0 || byHand[item.index - 1] ? PersonSeam.Apart : Seam(shots[item.index - 1], item.shot))).ToArray(), width, height, options));
        return shots.Select((shot, index) =>
        {
            if (byHand[index]) return ("gap", "manual-geometry", (string?)null, (SetVideoFinish?)null, (FollowReview[]?)null);
            var framing = framings.Dequeue();
            return framing.Framing is { } window
                ? ("proposal", null, null, Travelling(shot.SegmentId, shot.Finish, shot.Finish?.Settings ?? shot.Cut, window), OnSequence(framing.Review, shot.Start))
                : (framing.Reason is null ? "safe" : "gap", framing.Reason, framing.Message, null, null);
        }).ToArray();
    }

    /// <summary>How a shot meets the one before it. Less than one frame of the original between them is the same movement going on.</summary>
    internal static PersonSeam Seam(ReframeShot before, ReframeShot shot) => before.Start + before.Length != shot.Start ? PersonSeam.Apart
        : before.Range.StreamIndex == shot.Range.StreamIndex && Math.Abs(shot.Range.StartPts - before.Range.EndPts) < shot.FrameTicks ? PersonSeam.Same : PersonSeam.Skip;

    internal static bool Sees(ReframeSample sample, bool manual = false) => sample.Region is not null && sample.Gap is null && (manual || sample.Confidence >= MinConfidence);

    internal static FollowObservation[] Observations(IReadOnlyList<ReframeSample> samples, long start, bool manual) =>
        samples.Select(sample => Sees(sample, manual) && sample.Region is { } region
            ? new FollowObservation(sample.Frame - start, region.X, region.Y, region.Right, region.Bottom)
            : new(sample.Frame - start, 0, 0, 0, 0, sample.Gap switch
            {
                "multiple-candidates" => SequenceFollow.MoreThanOne, "discontinuous-subject" => SequenceFollow.FastMove, _ => SequenceFollow.PersonLost
            })).ToArray();

    private static SetVideoFinish Travelling(Guid segmentId, TimedFinish<VideoFinish>? finish, VideoFinish existing, SourceFraming framing)
    {
        var offset = finish?.Offset ?? 0;
        return new(segmentId, existing with
        {
            Fit = "fill", Background = "black", Crop = null, Keys = existing.Keys?.Where(entry => !Geometry.Contains(entry.Key)).ToDictionary(),
            // The points share the clock of the keys that stay.
            Framing = framing with { Points = framing.Points.Select(point => point with { Frame = point.Frame + offset }).ToArray() }
        }, PreserveClock: finish is not null);
    }

    private static FollowReview[] OnSequence(IReadOnlyList<FollowReview> review, long start) =>
        review.Select(mark => mark with { StartFrame = mark.StartFrame + start, EndFrame = mark.EndFrame + start }).ToArray();

    private static double Value(VideoFinish finish, string key) =>
        finish.Keys?.GetValueOrDefault(key)?[0].Value ?? SequenceFinishing.Video[key].Default;

    private static bool HasManualGeometry(VideoFinish finish) => finish.Framing is not null || finish.Live is not null ||
        finish.Keys is { } keys && Geometry.Any(name => keys.TryGetValue(name, out var points) && points.Length > 1) ||
        Math.Abs(Value(finish, "rotation")) > .00001 || Math.Abs(Value(finish, "anchorX") - .5) > .00001 ||
        Math.Abs(Value(finish, "anchorY") - .5) > .00001 ||
        finish.Keys?.GetValueOrDefault("opacity")?.Any(point => point.Value < .9) == true;

    internal static (string Status, string? Reason, SetVideoFinish? Operation) Suggest(Guid segmentId, VideoFinish? finish,
        VideoFinish cut, IReadOnlyList<ReframeSample> samples, int width, int height, bool manual)
    {
        if (samples.Count == 0 || samples.Any(sample => sample.Region is null || sample.Gap is not null ||
            !manual && sample.Confidence is null or < MinConfidence))
            return Gap("confidence-loss");
        var existing = finish ?? cut;
        var keys = existing.Keys;
        if (HasManualGeometry(existing)) return Gap("manual-geometry");

        var regions = samples.Select(sample => sample.Region!).ToArray();
        var left = regions.Min(r => r.X);
        var right = regions.Max(r => r.Right);
        var top = regions.Min(r => r.Y);
        var bottom = regions.Max(r => r.Bottom);
        var union = new SequenceReframeRegion(left, top, right - left, bottom - top);
        if (!manual && (right - left - regions.Min(r => r.Width) > .43 ||
            bottom - top - regions.Min(r => r.Height) > .38))
            return Gap("subject-movement");

        var current = new Placement(width, height, existing.Crop ?? new(), existing.Fit == "fill",
            Value(existing, "x"), Value(existing, "y"), Value(existing, "scaleX"), Value(existing, "scaleY"));
        if (regions.All(region => current.Safe(region, manual)))
            return ("safe", null, null);

        // Use a single rectangle for all observations. Independent corrections per frame
        // would chase detector jitter and could switch subjects at a difficult frame.
        var fit = Math.Min(W / width, H / height);
        var minimumSize = regions.Min(r => r.Width) * width * fit;
        var room = Math.Min(.86 * W / (union.Width * width * fit), .76 * H / (union.Height * height * fit));
        var preferred = Math.Clamp(.21 * W / minimumSize, 1, 2);
        var scale = Math.Floor(Math.Min(preferred, room) * 1000) / 1000;
        if (scale < .85) return Gap("subject-movement");
        var sourceW = width * fit * scale;
        var sourceH = height * fit * scale;
        var x = Position((.5 - (left + right) / 2) * sourceW, -.448 * W - (left - .5) * sourceW,
            .448 * W - (right - .5) * sourceW, sourceW, W);
        var y = Position(-.07 * H + (.5 - (top + bottom) / 2) * sourceH, -.458 * H - (top - .5) * sourceH,
            .418 * H - (bottom - .5) * sourceH, sourceH, H);
        var proposed = new Placement(width, height, new(), false, x, y, scale, scale);
        if (!regions.All(region => proposed.Safe(region, manual))) return Gap("no-static-fit");
        var next = keys?.Where(entry => !Geometry.Contains(entry.Key)).ToDictionary() ?? [];
        next["x"] = [new(0, x)];
        next["y"] = [new(0, y)];
        next["scaleX"] = [new(0, scale)];
        next["scaleY"] = [new(0, scale)];
        var settings = existing with { Fit = "fit", Crop = null, Keys = next };
        return ("proposal", null, new(segmentId, settings, PreserveClock: finish is not null));

        static (string, string, SetVideoFinish?) Gap(string reason) => ("gap", reason, null);
    }

    private static double Position(double preferred, double minimum, double maximum, double imageSize, double canvasSize)
    {
        // Stay within the spare image area when possible. A portrait source that already
        // fills the canvas should not acquire a strip of background just to center a face.
        // The even-sized analysis proxy may differ from the real aspect ratio by a few pixels.
        var margin = Math.Max(0, Math.Floor(Math.Abs(imageSize - canvasSize) / 2 - 8));
        var lower = Math.Max(minimum, -margin);
        var upper = Math.Min(maximum, margin);
        return Math.Round(lower <= upper ? Math.Clamp(preferred, lower, upper) : Math.Clamp(0, minimum, maximum));
    }

    private sealed record Placement(int SourceWidth, int SourceHeight, FinishCrop Crop, bool Fill,
        double X, double Y, double ScaleX, double ScaleY)
    {
        internal bool Safe(SequenceReframeRegion r, bool manual)
        {
            if (r.X < Crop.Left || r.Right > 1 - Crop.Right || r.Y < Crop.Top || r.Bottom > 1 - Crop.Bottom)
                return false;
            var centerX = (1 + Crop.Left - Crop.Right) / 2;
            var centerY = (1 + Crop.Top - Crop.Bottom) / 2;
            var croppedW = SourceWidth * (1 - Crop.Left - Crop.Right);
            var croppedH = SourceHeight * (1 - Crop.Top - Crop.Bottom);
            var zoom = Fill ? Math.Max(W / croppedW, H / croppedH) : Math.Min(W / croppedW, H / croppedH);
            var left = (r.X - centerX) * SourceWidth * zoom;
            var right = (r.Right - centerX) * SourceWidth * zoom;
            var top = (r.Y - centerY) * SourceHeight * zoom;
            var bottom = (r.Bottom - centerY) * SourceHeight * zoom;
            if (Fill && (left < -W / 2 || right > W / 2 || top < -H / 2 || bottom > H / 2))
                return false;
            // Allow for the proxy's aspect-ratio and the final FFmpeg's even-pixel rounding.
            const double minimumWidth = .095 * W;
            return left * ScaleX + X >= -.45 * W && right * ScaleX + X <= .45 * W &&
                top * ScaleY + Y >= -.46 * H && bottom * ScaleY + Y <= .42 * H &&
                (manual || (right - left) * ScaleX >= minimumWidth);
        }
    }
}
