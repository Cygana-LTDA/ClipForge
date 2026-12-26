using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// Memory a sequence review declares to the machine queue (docs/index.html#agendador-regras). FFmpeg opens every segment, B-roll and
/// graphic of the window at once and each one holds frames until its turn, so what weighs is how many there are and the size of
/// their picture: one number for all asked 1.8 GB for one still image, and the same for fifty cuts that take 3.5 GB in 1080p.
/// This is the calculation alone. The queue corrects it by what the last ones of the same mode took (docs/index.html#reserva-de-memoria).
/// </summary>
internal static class SequenceReviewMemory
{
    // Desktop, 25/12/2026, FFmpeg 9.0: the arguments and graphs this code makes, peak of the FFmpeg process, original in 1080p and in
    // 4K. The standing screen, which takes more than the lying one. The numbers and the cases are in job-resources.json.
    private const double BaseMiB = 236;
    private const double PictureMiB = 42, PictureMiBPerMegapixel = 12.6;    // a segment or a B-roll, at the size of its file
    private const double MovedMiB = 74, MovedMiBPerMegapixel = 21.2;        // a segment that moves, is blurred or follows somebody
    private const double GraphicMiB = 30;                                   // always at the size of the screen
    private const double SoundMiB = 90, SoundMiBPerCutAndSecond = .0043;    // 60 cuts of an original of 120 s and of 1,200 s
    // Phones record 4K in HEVC with 10 bits, two bytes a sample. The project keeps the codec and not the depth, so only H.264 is taken as 8 bits.
    private const double DeepPicture = 1.95;
    private const double Slack = 1.15;

    /// <summary>Null when the mode does not draw this way or the size of the original is not known: the row of the kind stands.</summary>
    internal static double? MiB(SequenceDocument document, SequenceReviewSpec spec, int width, int height, string codec)
    {
        if (width <= 0 || height <= 0 || spec.Mode is not ("frame" or "board" or "comparison" or "segment" or "export" or "qc")) return null;
        var megapixels = width * (double)height / 1e6 * (codec == "h264" ? 1 : DeepPicture);
        // Images are drawn one at a time, each with only what it shows. So are the pieces of a long export; its QC reads it all in one run.
        var pieces = SequenceReviewRenderer.InPieces(document, spec, SequenceReviewRenderer.UsualPieceFrames);
        var windows = spec.Frames.Count > 0 ? spec.Frames.Select(frame => (From: frame, To: frame + 1))
            : pieces ? SequenceReviewRenderer.Windows(spec, SequenceReviewRenderer.UsualPieceFrames).Select(piece => (From: piece.StartFrame, To: piece.EndFrame))
            : [(From: spec.StartFrame, To: spec.EndFrame)];
        var most = windows.Max(window => Window(document, window.From, window.To, megapixels));
        return Math.Ceiling(Slack * (pieces ? Math.Max(most, Sound(document)) : most) / 10) * 10;
    }

    /// <summary>The sound of an export in pieces goes out apart, with many more cuts open than a piece of picture has. Each one reads the
    /// whole index of the original, so here the length of the recording is what weighs.</summary>
    private static double Sound(SequenceDocument document) => SoundMiB + Math.Min(document.Segments.Count, SequenceReviewRenderer.UsualSoundCuts) *
        SoundMiBPerCutAndSecond * document.Source.DurationMicroseconds / 1e6;

    private static double Window(SequenceDocument document, long from, long to, double megapixels)
    {
        var finishes = document.Assembly?.Segments.ToDictionary(segment => segment.Input.Id, segment => segment.VideoFinish?.Settings);
        var still = PictureMiB + PictureMiBPerMegapixel * megapixels;
        var segments = document.Segments.Where(segment => segment.StartFrame < to && segment.EndFrame > from).ToArray();
        var drawn = segments.Sum(segment => Moves(finishes?.GetValueOrDefault(segment.Id)) ? MovedMiB + MovedMiBPerMegapixel * megapixels : still);
        // A transition opens the original once more, for the last frame of the segment before it, even when that segment is also drawn here.
        // Twelve cuts with eleven transitions, standing screen: 30 to 200 MiB each one, less than a still segment even when the one it holds moves.
        var ends = document.Segments.Select(segment => segment.EndFrame).ToHashSet();
        var held = still * segments.Count(segment => ends.Contains(segment.StartFrame) &&
            finishes?.GetValueOrDefault(segment.Id)?.Transition is { } transition && segment.StartFrame + transition.Frames > from);
        var broll = (document.Broll?.Items ?? []).Where(item => item.StartFrame < to && item.EndFrame > from)
            .Sum(item => PictureMiB + PictureMiBPerMegapixel * item.Asset.Media.Width * item.Asset.Media.Height / 1e6);
        return BaseMiB + drawn + held + broll + GraphicMiB * (document.Graphics?.Items ?? []).Count(item => item.StartFrame < to && item.EndFrame > from);
    }

    private static bool Moves(VideoFinish? finish) =>
        finish is not null && (finish.Framing is not null || finish.Live is not null || finish.Blur > 0 || finish.Keys is { Count: > 0 });
}
