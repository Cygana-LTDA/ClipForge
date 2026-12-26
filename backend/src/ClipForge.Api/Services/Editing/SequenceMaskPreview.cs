using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>What a graph needs to put something of its own on the picture of a segment, right after it is decoded.</summary>
/// <param name="Graph">Where filters are added.</param>
/// <param name="Open">Adds an input to the command and returns its number.</param>
internal sealed record DecodedPicture(List<string> Graph, string Label, Func<string[], int> Open, Func<PersonStream> Person);

/// <summary>What the screen needs to draw a grade with masks by itself: the tables of each step, in the order of the answer, and how the steps join.</summary>
/// <param name="Base">How many of the first steps make the picture that <c>fromBase</c> reads.</param>
internal sealed record ColorSteps(int Base, IReadOnlyList<ColorStep> Steps)
{
    internal const string Header = "X-Color-Steps";
}

/// <param name="Tables">How many of the next tables belong to it.</param>
/// <param name="Layer">The layer whose mask mixes it with what was there; its picture is another route. Null takes the place of the picture, or mixes by the strength alone.</param>
internal sealed record ColorStep(int Tables, bool FromBase, string? Layer, double Strength);

/// <summary>What following a face found (docs/index.html#cor-mascaras). Nothing is applied: whoever asked puts the part in a mask.</summary>
/// <param name="Part">An ellipse with ordinary keys. Null when there is nothing to follow, and <paramref name="Reason"/> says why.</param>
/// <param name="Seen">Observations where the face was found, of <paramref name="Observations"/>.</param>
/// <param name="Cuts">Frames of the sequence where the recording itself changes scene.</param>
internal sealed record SequenceMaskFollowReport(string Schema, int Version, Guid SegmentId, string ItemId, long StartFrame, long EndFrame, int Observations, int Seen,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeMaskPart? Part, string? Reason, string? Message, IReadOnlyList<long> Cuts);

/// <summary>The cut-out of the person for a segment is ready.</summary>
/// <param name="Blocks">The names of the files. A result whose files went away is not used again.</param>
internal sealed record SequencePersonReport(string Schema, int Version, Guid SegmentId, string ItemId, long StartFrame, long EndFrame, int BlockSeconds, IReadOnlyList<string> Blocks);

/// <summary>The skin that was measured, as it arrives at the layer: after the white (<c>corrected</c> of the proposal of skin).</summary>
/// <param name="Person">Uses the cut-out of the person.</param>
/// <param name="Face">A window on the face, as the one that <c>mask-follow</c> gives.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SkinMaskRequest([property: JsonRequired] SkinTone Skin, bool Person = false, GradeMaskPart? Face = null)
{
    internal GradeMask Mask()
    {
        if (Skin is null || !(Skin.Lightness is >= 0 and <= 1 && Skin.Chroma is >= 0 and <= .5 && double.IsFinite(Skin.Hue))) throw new ArgumentException("skin: informe lightness de 0 a 1, chroma de 0 a 0,5 e hue em graus.");
        if (Face is { } face && !(face.Type is not null && GradeMasks.Kinds.TryGetValue(face.Type, out var kind) && kind.IsWindow)) throw new ArgumentException("face: use uma janela (ellipse, rectangle, polygon ou gradient).");
        var mask = SkinMask.Of(Skin, Person, Face);
        Grading.Validate(new(Grading.Version, Grading.MathVersion, [new("pele", "adjust", Mask: mask)]));
        return mask;
    }
}

internal static class SequenceMaskReview
{
    internal const string FollowMode = "mask-follow", FollowFile = "seguir-rosto.json", FollowRecipe = "mask-follow-v1", FollowSchema = "clipforge.mask-follow";
    internal const string PersonMode = "person-mask", PersonFile = "pessoa.json", PersonReportRecipe = "person-mask-v1", PersonSchema = "clipforge.person-mask";
    /// <summary>Both read one segment of the original, and nothing of the composition.</summary>
    internal static bool Is(string mode) => mode is FollowMode or PersonMode;
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>One frame of the original with something drawn on it at its whole size, and then made to fit the screen.</summary>
    private async Task<byte[]> DrawnFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string work, List<GradeFile> files, Func<DecodedPicture, string> draw, string finish, CancellationToken ct)
    {
        const string output = "cor.png";
        var (arguments, graph) = plan.Compile(source, spec, output, video: true, audio: false, measure: false, image: true, wave: false,
            ["-map", "[still]", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1", output], sourceVideo: true, nearWindow: true, pixels: "", draw: draw);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit},{finish}[still]", ct);
        await RunGradedAsync(plan, files, arguments, work, TimeSpan.FromMinutes(1), ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, output), ct);
    }

    /// <summary>The frame that <see cref="ColorFrameAsync"/> gives, for a grade with masks. The places are places of the recording, so the colour comes before the size of the screen, as in the render.</summary>
    /// <param name="passes">Each grade with its clock: the one of the segment and, when there is one, the one of the sequence.</param>
    internal Task<byte[]> MaskedFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, IReadOnlyList<(GradeDocument Grade, long Clock)> passes, string source, string work, CancellationToken ct)
    {
        var files = new List<GradeFile>();
        return DrawnFrameAsync(plan, spec, source, work, files, picture => plan.Graded(picture, passes, files), $"{SequenceRenderPlan.Rgb},{SequenceColorPreview.Unmarked}", ct);
    }

    /// <summary>The mask of a layer in one frame: black where it does nothing and white where it does everything.</summary>
    internal Task<byte[]> MaskFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, GradeDocument whole, GradeDocument before, GradeMask mask, long clock, string source, string work, CancellationToken ct)
    {
        var files = new List<GradeFile>();
        return DrawnFrameAsync(plan, spec, source, work, files, picture => plan.MaskOnly(picture.Graph, picture.Label, whole, before, mask, clock, files, picture.Open, picture.Person),
            "format=gray,setparams=color_primaries=unknown:color_trc=unknown", ct);
    }

    /// <summary>Follows the only face of a segment, or the one that a region marks in its first frame, and turns what was seen into keys.</summary>
    private const int FollowEvery = 3;

    internal async Task<SequenceMaskFollowReport> FollowFaceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, ReframeDetector detector, string source, string work, Func<double, Task> progress, CancellationToken ct)
    {
        var item = plan.Tracks(spec.TrackId, spec.ItemId).SelectMany(track => track.Items).Single();
        var segment = plan.Document.Segments.Single(one => one.Id == item.SegmentId);
        var samples = new List<ReframeSample>();
        var cuts = new List<long>();
        if (!detector.Available) return Report(null, "detector-unavailable", "O detector de rosto não está disponível neste computador.");
        var place = spec.ReframeRegion;
        // The picture where the face was last seen. It may be away when the next stretch begins, and the tracker would take the wall in its place for it.
        string? before = null;
        // A stretch begins on the last frame of the one before: a cut is seen between two frames, and it may fall right there.
        for (long start = spec.StartFrame, end = 0; end < spec.EndFrame; start = end - 1)
        {
            end = Math.Min(spec.EndFrame, start + SequenceReviewRequest.MaxPreviewFrames);
            var folder = Directory.CreateDirectory(Path.Combine(work, $"rosto-{start}")).FullName;
            var length = end - start;
            // A camera may miss a nod; a window that does leaves the face outside. So the person is looked at every few frames, the first and the last included.
            var positions = Enumerable.Range(0, (int)((length - 1) / FollowEvery) + 1).Select(index => (long)index * FollowEvery).Append(length - 1).Distinct().ToArray();
            var (width, height, found) = await ScanSourceAsync(plan, spec with { StartFrame = start, EndFrame = end }, positions, source, folder, ct);
            cuts.AddRange(found);
            if (Math.Min(width, height) < 24) return Report(null, "unsupported-aspect", "A imagem é estreita demais para procurar um rosto.");
            var from = 0L;
            if (place is null)
            {
                // The detector only says where a face is, in the burst that shows it best. Following it is the work of the tracker, as with a face someone marked.
                var bursts = SequenceReframing.Bursts(length, FollowEvery * 3).Select(burst => burst.Select(frame => positions.MinBy(position => Math.Abs(position - frame))).ToArray()).ToArray();
                var faces = await DetectAsync(detector, start, bursts, positions, folder, null, ct);
                var best = faces.Where(sample => SequenceReframing.Sees(sample)).MaxBy(sample => sample.Confidence);
                (place, from) = (best?.Region, (best?.Frame ?? start) - start);
                if (best is null) samples.AddRange(faces);
            }
            if (place is not null)
            {
                var seen = await DetectAsync(detector, start, [.. positions.Select(position => new[] { position })], positions, folder, place, ct, from, before);
                samples.AddRange(seen.Where(sample => samples.Count == 0 || sample.Frame > samples[^1].Frame));
                // The end of one stretch is the beginning of the next: the face goes on from where it was last seen.
                if (seen.LastOrDefault(sample => sample.Region is not null) is { } last)
                {
                    place = last.Region;
                    before = Path.Combine(work, "rosto-visto.ppm");
                    File.Copy(Path.Combine(folder, $"scan-{Array.BinarySearch(positions, last.Frame - start):000}.ppm"), before, overwrite: true);
                }
            }
            Directory.Delete(folder, recursive: true);
            await progress((double)(end - spec.StartFrame) / (spec.EndFrame - spec.StartFrame));
        }
        if (cuts.Count > 0) return Report(null, "internal-cut", "A gravação muda de cena dentro do trecho. Divida o trecho nesse quadro e siga o rosto em cada parte.");
        var offset = plan.Document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segment.Id)?.VideoFinish?.Offset ?? 0;
        var part = MaskFollow.Plan("rosto", SequenceReframing.Observations(samples, spec.StartFrame, manual: false), spec.EndFrame - spec.StartFrame, offset + spec.StartFrame - segment.StartFrame);
        if (part is not null) return Report(part, null, null);
        if (samples.Count(sample => SequenceReframing.Sees(sample)) * 3 >= samples.Count) return Report(null, "too-many-losses", "O rosto some e volta vezes demais para uma janela só. Divida o trecho e siga o rosto em cada parte.");
        return samples.Count(sample => sample.Gap == "multiple-candidates") * 2 > samples.Count
            ? Report(null, "more-than-one", "Há mais de um rosto. Marque o rosto a seguir no primeiro quadro (reframeRegion).")
            : Report(null, "no-face", "O rosto aparece em menos de um terço do trecho. Desenhe a janela à mão, ou marque o rosto no primeiro quadro (reframeRegion).");

        SequenceMaskFollowReport Report(GradeMaskPart? part, string? reason, string? message) => new(SequenceMaskReview.FollowSchema, 1, segment.Id, item.Id, spec.StartFrame, spec.EndFrame,
            samples.Count, samples.Count(sample => SequenceReframing.Sees(sample)), part, reason, message, cuts);
    }

    /// <summary>Cuts the person out of a segment, whatever its saved grade is: the one that is being chosen may be the first to ask.</summary>
    internal async Task<SequencePersonReport> CutPersonAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string folder, string work, Func<double, Task> progress, CancellationToken ct)
    {
        var item = plan.Tracks(spec.TrackId, spec.ItemId).SelectMany(track => track.Items).Single();
        var stream = plan.Document.Source.Streams.Single(one => one.Index == item.Source!.StreamIndex);
        var cut = await CutPeopleAsync(plan, one => one.People!.Files(stream, item.Source!, spec.StartFrame - item.Start, spec.EndFrame - item.Start), source, folder, work, make: true, progress, ct);
        return new(SequenceMaskReview.PersonSchema, 1, item.SegmentId, item.Id, spec.StartFrame, spec.EndFrame, PersonCut.BlockSeconds, [.. cut.People!.Blocks.Keys.Order().Select(cut.People.Key)]);
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>The blocks of the person, shared by the revisions of the project.</summary>
    private string PeopleFolder(Guid projectId) => paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "people"));

    /// <summary>The mask of a layer that is being chosen, in one frame of its segment.</summary>
    /// <param name="layerId">It may be off, or not change anything yet.</param>
    internal async Task<byte[]> MaskFrameAsync(SequenceDocument document, Guid segmentId, long frame, GradeDocument grade, string layerId, long? clock, CancellationToken ct)
    {
        var layer = grade.Layers.SingleOrDefault(one => one.Id == layerId) ?? throw new KeyNotFoundException($"O ajuste de cor não tem a camada {layerId}.");
        var mask = layer.Mask ?? throw new ArgumentException($"A camada {layerId} não tem máscara: ela vale para a imagem inteira.");
        var before = GradeSteps.Before(grade, layerId);
        var now = Place(document, segmentId, frame, clock).Clock;
        return await MaskedAsync(document, segmentId, frame, [grade], GradeMasks.UsesPerson(mask) || GradeMasks.NeedsPerson(before),
            (plan, spec, source, work, token) => renderer.MaskFrameAsync(plan, spec, grade, before, mask, now, source, work, token), ct);
    }

    private async Task<byte[]> MaskedAsync(SequenceDocument document, Guid segmentId, long frame, IReadOnlyList<GradeDocument> grades, bool person,
        Func<SequenceRenderPlan, SequenceReviewSpec, string, string, CancellationToken, Task<byte[]>> draw, CancellationToken ct)
    {
        var (track, item, _) = Place(document, segmentId, frame, null);
        var luts = await LutsAsync(grades, ct);
        var converting = grades.Any(SequenceGrades.Converts) || (document.Assembly?.Segments ?? []).Any(segment => segment.Input.Id != segmentId && SequenceGrades.Converts(segment.VideoFinish?.Settings.Grade));
        return await ImageAsync(document with { Broll = null, Graphics = null }, async (plan, source, work, token) =>
        {
            plan = await renderer.ReadRecordingAsync(plan, source, token) with { Luts = luts, Converting = converting, GradeCache = null };
            if (person)
            {
                var stream = plan.Document.Source.Streams.Single(one => one.Index == item.Source!.StreamIndex);
                plan = await renderer.CutPeopleAsync(plan, one => one.People!.Files(stream, item.Source!, frame - item.Start, frame + 1 - item.Start), source, PeopleFolder(document.Source.ProjectId), work, make: false, null, token);
            }
            return await draw(plan, new("frame", frame, frame + 1, [frame], track, item.Id, null), source, work, token);
        }, "Não foi possível ler este quadro do trecho.", ct);
    }

    private static (string Track, SequenceItem Item, long Clock) Place(SequenceDocument document, Guid segmentId, long frame, long? clock)
    {
        var (track, item, segment) = SequenceColorPreview.Find(document, segmentId, frame);
        if (clock < 0) throw new ArgumentException("clock: informe o quadro do relógio da animação, a partir de 0.");
        return (track, item, clock ?? frame - segment.StartFrame + (document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segmentId)?.VideoFinish?.Offset ?? 0));
    }

    /// <summary>False when some block of the person was thrown away to give room to others: the request makes it again.</summary>
    private async Task<bool> PersonStillThereAsync(Stream file, SequenceReviewReceipt receipt, CancellationToken ct)
    {
        try
        {
            var report = await JsonSerializer.DeserializeAsync<SequencePersonReport>(file, SequenceReviewJson.Options, ct);
            var folder = PeopleFolder(receipt.ProjectId);
            return report is { Schema: SequenceMaskReview.PersonSchema } && report.Blocks.All(key => key.All(char.IsAsciiHexDigitLower) && Directory.Exists(folder) && Directory.EnumerateFiles(folder, $"{key}-*.nut").Any());
        }
        catch (JsonException) { return false; }
    }
}

internal sealed partial record SequenceRenderPlan
{
    /// <summary>Said by who draws a grade that is not in the document yet: some segment converts the recording. Null reads the document.</summary>
    internal bool? Converting { get; init; }

    internal string Graded(DecodedPicture picture, IReadOnlyList<(GradeDocument Grade, long Clock)> passes, ICollection<GradeFile> files) =>
        Graded(picture.Graph, 0, picture.Label, passes, 1, files, picture.Open, picture.Person);
}
