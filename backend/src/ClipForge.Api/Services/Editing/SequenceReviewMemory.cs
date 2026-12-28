using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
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
    // On top of the segment (26/12/2026, 1 to 12 cuts). A grade works in RGB with 16 bits or, when it moves, 32: what counts is the pixels
    // of the original, not the bits it was recorded with. Of those that move, the one being drawn holds a few frames more than the others.
    private const double GradedMiBPerMegapixel = 8.7;
    private const double MovingGradeMiB = 12, MovingGradeMiBPerMegapixel = 42, DrawnMovingGradeMiBPerMegapixel = 30;
    // A conversion of HDR or Log has 129 points a side, and each segment opens its own copy (25 MiB more than the one of 65, measured alone).
    private const double ConversionMiB = 26;
    // Masks (26/12/2026, 1 and 6 cuts in 1080p and 1 in 4K): each masked layer divides the picture and joins it again; what has a picture for every frame waits beside it;
    // and the blur that cleans a range works in floats at the size it reads.
    private const double MaskedMiBPerMegapixel = 49, FollowingMaskMiBPerMegapixel = 51, RangeMiBPerMegapixel = 12, CleanedRangeMiBPerMegapixel = 120;
    /// <summary>The network that cuts the person out, in a turn of its own before FFmpeg: the row «matte» of job-resources.json, measured with the same program.</summary>
    private const double PersonMiB = 2714;
    internal const double PersonCpuPercent = 89;
    // The halation keeps some seven pictures of 16 bits in each segment, also in the ones that are not being drawn yet; the grain, one plate and small change (1, 4 and
    // 12 cuts, 26/12/2026).
    private const double HaloMiB = 37, HaloMiBPerMegapixel = 28, GrainMiB = 40;
    // The light video of the colour preview: one input and one small encoder (167, 248 and 352 MiB in 1080p, 4K and 4K with 10 bits).
    private const double ColorSourceMiB = 140;
    private const double GraphicMiB = 30;                                   // always at the size of the screen
    private const double SoundMiB = 90, SoundMiBPerCutAndSecond = .0043;    // 60 cuts of an original of 120 s and of 1,200 s
    // Phones record 4K in HEVC with 10 bits, two bytes a sample. The project keeps the codec and not the depth, so only H.264 is taken as 8 bits.
    private const double DeepPicture = 1.95;
    private const double Slack = 1.15;

    /// <summary>Null when the mode does not draw this way or the size of the original is not known: the row of the kind stands.</summary>
    internal static double? MiB(SequenceDocument document, SequenceReviewSpec spec, int width, int height, string codec)
    {
        if (width <= 0 || height <= 0 || SequenceReviewUses.Find(spec.Mode) is not { Weighed: true }) return null;
        if (spec.Mode == SequenceMaskReview.PersonMode) return PersonMiB;
        var megapixels = Megapixels(width, height, codec);
        // The light video of the colour preview reads one segment and draws nothing of the composition.
        if (spec.Mode == SequenceColorPreview.SourceMode) return Declared(ColorSourceMiB + PictureMiBPerMegapixel * megapixels);
        // Images are drawn one at a time, each with only what it shows. So are the pieces of a long export.
        var pieces = SequenceReviewRenderer.InPieces(document, spec, SequenceReviewRenderer.UsualPieceFrames);
        var windows = spec.Frames.Count > 0 ? spec.Frames.Select(frame => (From: frame, To: frame + 1))
            : pieces ? SequenceReviewRenderer.Windows(spec, SequenceReviewRenderer.UsualPieceFrames).Select(piece => (From: piece.StartFrame, To: piece.EndFrame))
            : [(From: spec.StartFrame, To: spec.EndFrame)];
        var most = 0d;
        foreach (var (from, to) in windows)
        {
            // Of a movie in stretches, the one that is drawn and the next, already open (docs/index.html#exportacao-por-trechos). The encoder, which is in the base, is
            // one for both: with this, nine cases measured on 28/12/2026 took 54 to 90% of what is declared.
            var held = SequenceReviewRenderer.Stretches(document, from, to, (width, height, codec)).Select(stretch => Window(document, stretch.From, stretch.To, megapixels, width, height)).ToArray();
            most = Math.Max(most, held.Length == 1 ? held[0] : held.Zip(held.Skip(1), (one, next) => one + next - BaseMiB).Max());
            if (held.Length > 1) most = Math.Max(most, Sound(document));
        }
        var drawing = Declared(pieces || spec.Frames.Count == 0 && Treated(document) ? Math.Max(most, Sound(document)) : most);
        // The blocks may be ready, and only the job knows: asking for less would let two of these in where one fits.
        return SequenceGrades.Of(document).Any(GradeMasks.NeedsPerson) ? Math.Max(drawing, PersonMiB) : drawing;
    }

    /// <summary>What is asked for a weight of the calculation.</summary>
    internal static double Declared(double weight) => Math.Ceiling(Slack * weight / 10) * 10;

    /// <summary>What the window would weigh drawn by one FFmpeg. It is what decides whether the movie is divided.</summary>
    internal static double InOneRun(SequenceDocument document, long from, long to, int width, int height, string codec) =>
        Window(document, from, to, Megapixels(width, height, codec), width, height);

    /// <summary>A treated voice is measured before anything is drawn, whole, whatever the window.</summary>
    private static bool Treated(SequenceDocument document) => document.Assembly is { } assembly &&
        (assembly.Tracks.Any(track => track.Mix?.Voice is not null) || assembly.Segments.Any(segment => segment.AudioFinish?.Settings.Voice is not null));

    /// <summary>The sound of an export in pieces, or in stretches, goes out apart, with many more cuts open than a run of picture has. Each one reads the
    /// whole index of the original, so here the length of the recording is what weighs.</summary>
    private static double Sound(SequenceDocument document) => SoundMiB + Math.Min(document.Segments.Count, SequenceReviewRenderer.UsualSoundCuts) *
        SoundMiBPerCutAndSecond * document.Source.DurationMicroseconds / 1e6;

    /// <summary>One stretch when the whole holds no more than <paramref name="whole"/>. Otherwise, stretches that hold no more than <paramref name="most"/> each, or a single cut when it alone holds more. They meet where something of the
    /// picture starts or ends, so that a cut is only read in two when another layer divides it.</summary>
    /// <param name="most">In MiB, of the calculation alone.</param>
    internal static IReadOnlyList<(long From, long To)> Stretches(SequenceDocument document, long from, long to, int width, int height, string codec, double whole, double most)
    {
        var megapixels = Megapixels(width, height, codec);
        double Weight(long start, long end) => Window(document, start, end, megapixels, width, height);
        if (Weight(from, to) <= whole) return [(from, to)];
        var places = document.Segments.SelectMany(segment => new[] { segment.StartFrame, segment.EndFrame })
            .Concat((document.Broll?.Items ?? []).SelectMany(item => new[] { item.StartFrame, item.EndFrame }))
            .Concat((document.Graphics?.Items ?? []).SelectMany(item => new[] { item.StartFrame, item.EndFrame }))
            .Where(place => place > from && place < to).Append(to).Distinct().Order().ToArray();
        var stretches = new List<(long From, long To)>();
        foreach (var place in places)
            if (stretches.Count > 0 && Weight(stretches[^1].From, place) <= most) stretches[^1] = (stretches[^1].From, place);
            else stretches.Add((stretches.Count == 0 ? from : stretches[^1].To, place));
        return stretches;
    }

    private static double Megapixels(int width, int height, string codec) => width * (double)height / 1e6 * (codec == "h264" ? 1 : DeepPicture);

    private static double Window(SequenceDocument document, long from, long to, double megapixels, int width, int height)
    {
        var pixels = width * (double)height / 1e6;
        var finishes = document.Assembly?.Segments.ToDictionary(segment => segment.Input.Id, segment => segment.VideoFinish?.Settings);
        var still = PictureMiB + PictureMiBPerMegapixel * megapixels;
        var segments = document.Segments.Where(segment => segment.StartFrame < to && segment.EndFrame > from).ToArray();
        var drawn = segments.Sum(segment => Moves(finishes?.GetValueOrDefault(segment.Id)) ? MovedMiB + MovedMiBPerMegapixel * megapixels : still);
        var graded = segments.Sum(segment => Graded(segment, Math.Max(from, segment.StartFrame), Math.Min(to, segment.EndFrame)));
        if (segments.Any(segment => Animated(segment, Math.Max(from, segment.StartFrame), Math.Min(to, segment.EndFrame)))) graded += DrawnMovingGradeMiBPerMegapixel * pixels;
        // A transition opens the original once more, for the last frame of the segment before it, even when that segment is also drawn here.
        // Twelve cuts with eleven transitions, standing screen: 30 to 200 MiB each one, less than a still segment even when the one it holds moves.
        var ends = document.Segments.Select(segment => segment.EndFrame).ToHashSet();
        var holding = segments.Where(segment => ends.Contains(segment.StartFrame) &&
            finishes?.GetValueOrDefault(segment.Id)?.Transition is { } transition && segment.StartFrame + transition.Frames > from).ToArray();
        var held = still * holding.Length + holding.Sum(segment => document.Segments.Where(before => before.EndFrame == segment.StartFrame).Max(before => Graded(before, before.EndFrame - 1, before.EndFrame)));
        var broll = (document.Broll?.Items ?? []).Where(item => item.StartFrame < to && item.EndFrame > from)
            .Sum(item => PictureMiB + PictureMiBPerMegapixel * item.Asset.Media.Width * item.Asset.Media.Height / 1e6);
        var grains = segments.Select(segment => SequenceEffects.Grain(document, document.Assembly?.Segments.FirstOrDefault(entry => entry.Input.Id == segment.Id))).OfType<GradeEffect>()
            .Select(SequenceEffects.Identity).Distinct().Count();
        return BaseMiB + drawn + graded + held + broll + GrainMiB * grains + GraphicMiB * (document.Graphics?.Items ?? []).Count(item => item.StartFrame < to && item.EndFrame > from);

        // The one of the segment and the one of the sequence, which go through the same RGB picture.
        GradeDocument[] Grades(SequenceSegment segment) => [.. new[] { finishes?.GetValueOrDefault(segment.Id)?.Grade, document.Assembly?.Grade }.OfType<GradeDocument>().Where(SequenceGrades.Acts)];
        // One frame, as in an image or in the one a transition holds, never waits for the next.
        bool Animated(SequenceSegment segment, long first, long end) => end - first > 1 && Grades(segment).Any(Grading.IsAnimated);
        double Graded(SequenceSegment segment, long first, long end)
        {
            var grades = Grades(segment);
            return grades.Length == 0 ? 0 : grades.Sum(grade => Masks(grade, end - first > 1)) + ConversionMiB * grades.Count(grade => GradeStages.Size(grade) == GradeTable.MaxSize) +
                grades.Count(GradeEffects.Halates) * (HaloMiB + HaloMiBPerMegapixel * pixels) +
                (Animated(segment, first, end) ? grades.Count(Grading.IsAnimated) * (MovingGradeMiB + MovingGradeMiBPerMegapixel * pixels) : GradedMiBPerMegapixel * pixels);
        }

        double Masks(GradeDocument grade, bool many) => GradeSteps.Placed(grade).Sum(layer =>
        {
            var parts = layer.Mask!.Parts.Where(part => part.Strength != 0).ToArray();
            var following = many ? (parts.Any(part => part.Keys is not null) ? 1 : 0) + (GradeMasks.UsesPerson(layer.Mask) ? 1 : 0) : 0;
            return (MaskedMiBPerMegapixel + FollowingMaskMiBPerMegapixel * following) * pixels + parts.Where(part => part.Type == GradeMasks.Range).Sum(part =>
            {
                var divide = MaskRange.Finishing(part, width, height).Divide;
                return RangeMiBPerMegapixel * pixels + CleanedRangeMiBPerMegapixel * pixels / (divide * divide);
            });
        });
    }

    private static bool Moves(VideoFinish? finish) =>
        finish is not null && (finish.Framing is not null || finish.Live is not null || finish.Blur > 0 || finish.Keys is { Count: > 0 });
}
