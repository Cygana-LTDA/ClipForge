using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>What the screen asks about the colour of a project while it is being chosen (docs/index.html#cor-previa): what the recording says, the tables, the droppers and the frames of a
/// segment. Nothing here is saved. The reviews lend it their pictures, one at a time for everybody, and do not know it.</summary>
public sealed class SequenceColorService(IDbContextFactory<AppDbContext> factory, AppPaths paths, ColorLuts luts, SequenceReviewRenderer renderer, SequenceReviewService reviews)
{
    private readonly ColorFrames colorFrames = new(renderer);

    /// <summary>What the recording of a project says about its colour.</summary>
    internal async Task<SequenceColorSource> ColorSourceAsync(Guid projectId, CancellationToken ct)
    {
        var source = await ReadColorAsync(projectId, ct);
        var hint = GradeSources.Detect(source);
        // The one that has no public formula asks for the table of its maker, which the person imports.
        GradeLayer[] logs = [.. GradeLogProfiles.All.Where(profile => profile.Decode is not null).Select(profile => GradeSources.LogLayer("conversao", profile.Name, source))];
        return new(source, hint, hint switch
        {
            { Type: "hdr" } => [GradeSources.HdrLayer("conversao", source)],
            { Type: "log" } => [.. hint.Profiles.SelectMany(profile => logs.Where(layer => layer.Options!["profile"] == profile))],
            _ => []
        }, logs);
    }

    internal async Task<SequenceColorNotices> ColorNoticesAsync(Guid projectId, GradeDocument grade, int? size, CancellationToken ct)
    {
        var source = await ReadColorAsync(projectId, ct);
        var tables = await ColorLuts.OpenAsync(luts, [grade], ct);
        return new(GradeNotices.Conversions(grade, source), await Task.Run(() => GradeNotices.Export(grade, SequenceGrades.Find(tables), size, ct), ct),
            SequenceEffects.SizeNotice(grade) is { } growth ? [growth] : []);
    }

    /// <summary>One table with the whole grade at a frame of the clock of the keys, in the text that other programs read.</summary>
    internal async Task<byte[]> ColorCubeAsync(GradeDocument grade, long clock, int? size, bool licenseConfirmed, CancellationToken ct)
    {
        if (clock < 0) throw EditRefusal.Field("frame", "Informe o quadro do relógio da animação, a partir de 0.");
        if (size is not (null or 17 or 33 or 65 or 129)) throw EditRefusal.Field("size", "Use 17, 33, 65 ou 129 pontos. A maioria dos programas lê 33 e 65.");
        if (!Grading.Acts(grade)) throw new ArgumentException("Este ajuste não muda nenhuma cor. Não há o que exportar.");
        var tables = await ColorLuts.OpenAsync(luts, [grade], ct);
        if (tables.Count > 0 && !licenseConfirmed)
            throw EditRefusal.Of(EditRefusal.LutLicense, "O ajuste contém uma LUT importada. Confira se a licença dela deixa repassar e peça de novo com licenseConfirmed=true.");
        return await Task.Run(() => SequenceGrades.Cube(GradeTable.Bake(Grading.At(grade, clock), size ?? GradeStages.Size(grade), CubeLut.Context(SequenceGrades.Find(tables)), ct: ct), ct), ct);
    }

    // The live tables of a Log grade ask at every move of a control, and the file does not change under it.
    // One object, replaced whole: several requests read it while another writes it, and a tuple could be read half old and half new.
    private sealed record Matrix(string Path, DateTime Written, bool Silent);
    private volatile Matrix? asked;

    /// <summary>The two numbers that turn a point of the picture grey, through the layers that come before.</summary>
    internal async Task<ColorWhite> ColorWhiteAsync(Guid projectId, JsonElement input, CancellationToken ct)
    {
        var (request, grade) = SequenceColorWhite.Read(input);
        return SequenceColorWhite.Pick(request, grade, await ColorLuts.OpenAsync(luts, [grade], ct), SequenceGrades.FromLog(grade) && await IsSilentAsync(projectId, ct));
    }

    /// <summary>The live tables of a grade that is being chosen.</summary>
    internal async Task<(int[] Sizes, byte[] Values)> ColorTablesAsync(Guid projectId, GradeDocument grade, long clock, CancellationToken ct, bool draft = false)
    {
        var tables = await ColorLuts.OpenAsync(luts, [grade], ct);
        var reread = SequenceGrades.FromLog(grade) && await IsSilentAsync(projectId, ct);
        // On the pool: it is a calculation of tens of milliseconds, asked for again at every move of a control, and the browser gives up on the ones it no longer needs.
        return await Task.Run(() => SequenceColorPreview.Tables(grade, clock, tables, ct, reread, draft), ct);
    }

    /// <summary>How the tables of <see cref="ColorTablesAsync"/> join, for a grade whose masks have a place.</summary>
    internal async Task<ColorSteps?> ColorStepsAsync(GradeDocument grade, CancellationToken ct) =>
        GradeSteps.HasPlaces(grade) ? SequenceColorPreview.Steps(grade, await ColorLuts.OpenAsync(luts, [grade], ct), ct) : null;

    internal async Task<bool> IsSilentAsync(Guid projectId, CancellationToken ct)
    {
        var path = await SourceAsync(projectId, ct);
        var written = File.GetLastWriteTimeUtc(path);
        if (asked is { } last && last.Path == path && last.Written == written) return last.Silent;
        var silent = await ReadingAsync(() => colorFrames.IsSilentAsync(path, ct), ct);
        asked = new(path, written, silent);
        return silent;
    }

    private async Task<GradeSource> ReadColorAsync(Guid projectId, CancellationToken ct)
    {
        var path = await SourceAsync(projectId, ct);
        return await ReadingAsync(() => colorFrames.ReadColorAsync(path, ct), ct);
    }

    private async Task<string> SourceAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException(NotFoundSentences.NoProject);
        if (!File.Exists(project.SourcePath)) throw new SequenceMediaException("A gravação original não está mais no lugar.");
        return project.SourcePath;
    }

    private static async Task<T> ReadingAsync<T>(Func<Task<T>> read, CancellationToken ct)
    {
        try { return await read(); }
        catch (Exception error) when (!ct.IsCancellationRequested && error is ProcessFailedException or JsonException or OperationCanceledException)
        {
            throw new SequenceMediaException("Não foi possível ler as marcas de cor da gravação.");
        }
    }

    /// <summary>The range of colours that takes a point of the picture, as it arrives at a layer.</summary>
    internal async Task<ColorRange> ColorRangeAsync(Guid projectId, JsonElement input, CancellationToken ct)
    {
        var (request, grade) = SequenceColorWhite.Read(input);
        return SequenceColorDropper.Pick(request, grade, await ColorLuts.OpenAsync(luts, [grade], ct), SequenceGrades.FromLog(grade) && await IsSilentAsync(projectId, ct));
    }

    /// <summary>A frame of a segment without its grade, or with the one that is being chosen.</summary>
    /// <param name="frame">Of the sequence.</param>
    /// <param name="clock">Of the keys; null takes the one the saved segment has at this frame.</param>
    /// <param name="whole">The grade of the sequence, which comes after the one of the segment and whose keys count the frames of the sequence.</param>
    internal async Task<byte[]> ColorFrameAsync(SequenceDocument document, Guid segmentId, long frame, GradeDocument? grade, long? clock, CancellationToken ct, GradeDocument? whole = null)
    {
        var (track, item, now) = Place(document, segmentId, frame, clock);
        if (grade is not null && GradeSteps.HasPlaces(grade))
            return await MaskedAsync(document, segmentId, frame, whole is null ? [grade] : [grade, whole], GradeMasks.NeedsPerson(grade), (plan, spec, source, work, token) =>
                colorFrames.MaskedFrameAsync(plan, spec, whole is null ? [(grade, now)] : [(grade, now), (whole, frame)], source, work, token), ct);
        SequenceColorLook[] looks = [await LookAsync(grade, now, ct), await LookAsync(whole, frame, ct)];
        // Only the original is read, so nothing else of the composition is opened or checked: a saved colour whose imported table is not here has to be seen to be changed.
        return await reviews.ImageAsync(document with { Broll = null, Graphics = null, Assembly = Uncoloured(document.Assembly) }, (plan, source, work, token) =>
            colorFrames.ColorFrameAsync(plan, new("frame", frame, frame + 1, [frame], track, item.Id, null), looks, source, work, token),
            "Não foi possível ler este quadro do trecho.", ct);
    }

    private static SequenceAssembly? Uncoloured(SequenceAssembly? assembly) => assembly is null ? null : assembly with
    {
        Grade = null,
        Segments = [.. assembly.Segments.Select(segment => segment.VideoFinish is { } finish ? segment with { VideoFinish = finish with { Settings = finish.Settings with { Grade = null } } } : segment)]
    };

    /// <summary>The same frame as the finished video has it, with everything over it: the only image that shows the grain, which belongs to the screen and not to the recording.
    /// It is drawn by the graph of the export.</summary>
    /// <param name="chosen">What is being chosen; null keeps the saved ones.</param>
    internal async Task<byte[]> FinalColorFrameAsync(SequenceDocument document, Guid segmentId, long frame, SequenceColorChoice? chosen, CancellationToken ct)
    {
        SequenceColorPreview.Find(document, segmentId, frame);
        if (chosen is not null)
        {
            var assembly = document.Assembly ?? throw EditRefusal.Field("final", "Este trecho ainda não foi aberto na montagem. Grave uma versão da sequência antes.");
            var finish = assembly.Segments.Single(entry => entry.Input.Id == segmentId).VideoFinish;
            // By the operations that would save it, so a grade that shows here is one that can be saved.
            var choices = new List<AssemblyOperation>();
            if (chosen.Segment is not null || finish?.Settings.Grade is not null)
                choices.Add(new SetVideoFinish(segmentId, (finish?.Settings ?? await FramingAsync(document, segmentId, ct)) with { Grade = chosen.Segment }, finish is not null));
            if (chosen.Whole && (chosen.Sequence is not null || assembly.Grade is not null)) choices.Add(new SetSequenceGrade(chosen.Sequence));
            if (choices.Count > 0)
                document = document with
                {
                    Assembly = SequenceAssembler.Apply(assembly, choices, document.Source.Streams.Any(stream => stream.Kind == "audio"),
                        new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), ct)
                };
        }
        return await reviews.FinishedFrameAsync(document, frame, ct);
    }

    /// <summary>The framing that a segment without a finish gets when its first one is saved.</summary>
    private async Task<VideoFinish> FramingAsync(SequenceDocument document, Guid segmentId, CancellationToken ct)
    {
        if (document.Segments.Single(item => item.Id == segmentId).EditRevisionId is not { } edit) return SequenceService.SegmentFraming(null, document);
        await using var db = await factory.CreateDbContextAsync(ct);
        var rows = await SequenceReviewService.ReadRenderEditsAsync(db, document.Source.ProjectId, [edit], ct);
        return SequenceService.SegmentFraming(EditRevisionService.Parse(rows[edit]), document);
    }

    private async Task<SequenceColorLook> LookAsync(GradeDocument? grade, long clock, CancellationToken ct)
    {
        if (grade is null || !SequenceGrades.Acts(grade)) return new([], null, []);
        var imported = await ColorLuts.OpenAsync(luts, [grade], ct);
        if (!GradeEffects.Halates(grade)) return new(Tables(grade), null, []);
        var (before, after) = GradeEffects.Split(grade);
        return new(Tables(before), grade.Halation, Tables(after));

        IReadOnlyList<GradeFile> Tables(GradeDocument part) => !Grading.Acts(part) ? []
            : [.. SequenceGrades.Stages(part, imported, ct).Select(stage => SequenceGrades.Still(Grading.At(stage.Part, clock), stage.Size, imported))];
    }

    /// <summary>The mask of a layer that is being chosen, in one frame of its segment.</summary>
    /// <param name="layerId">It may be off, or not change anything yet.</param>
    internal async Task<byte[]> MaskFrameAsync(SequenceDocument document, Guid segmentId, long frame, GradeDocument grade, string layerId, long? clock, CancellationToken ct)
    {
        var layer = grade.Layers.SingleOrDefault(one => one.Id == layerId) ?? throw EditRefusal.With(new KeyNotFoundException($"O ajuste de cor não tem a camada {layerId}."), EditRefusal.LayerMissing);
        var mask = layer.Mask ?? throw new ArgumentException($"A camada {layerId} não tem máscara: ela vale para a imagem inteira.");
        var before = GradeSteps.Before(grade, layerId);
        var now = Place(document, segmentId, frame, clock).Clock;
        return await MaskedAsync(document, segmentId, frame, [grade], GradeMasks.UsesPerson(mask) || GradeMasks.NeedsPerson(before),
            (plan, spec, source, work, token) => colorFrames.MaskFrameAsync(plan, spec, grade, before, mask, now, source, work, token), ct);
    }

    private async Task<byte[]> MaskedAsync(SequenceDocument document, Guid segmentId, long frame, IReadOnlyList<GradeDocument> grades, bool person,
        Func<SequenceRenderPlan, SequenceReviewSpec, string, string, CancellationToken, Task<byte[]>> draw, CancellationToken ct)
    {
        var (track, item, _) = Place(document, segmentId, frame, null);
        var imported = await ColorLuts.OpenAsync(luts, grades, ct);
        var converting = grades.Any(SequenceGrades.Converts) || (document.Assembly?.Segments ?? []).Any(segment => segment.Input.Id != segmentId && SequenceGrades.Converts(segment.VideoFinish?.Settings.Grade));
        return await reviews.ImageAsync(document with { Broll = null, Graphics = null }, async (plan, source, work, token) =>
        {
            plan = await renderer.ReadRecordingAsync(plan, source, token) with { Luts = imported, Converting = converting, GradeCache = null };
            if (person)
            {
                var stream = plan.Document.Source.Streams.Single(one => one.Index == item.Source!.StreamIndex);
                plan = await renderer.CutPeopleAsync(plan, one => one.People!.Files(stream, item.Source!, frame - item.Start, frame + 1 - item.Start), source, PersonCut.Folder(paths, document.Source.ProjectId), work, make: false, null, token);
            }
            return await draw(plan, new("frame", frame, frame + 1, [frame], track, item.Id, null), source, work, token);
        }, "Não foi possível ler este quadro do trecho.", ct);
    }

    private static (string Track, SequenceItem Item, long Clock) Place(SequenceDocument document, Guid segmentId, long frame, long? clock)
    {
        var (track, item, segment) = SequenceColorPreview.Find(document, segmentId, frame);
        if (clock < 0) throw EditRefusal.Field("clock", "Informe o quadro do relógio da animação, a partir de 0.");
        return (track, item, clock ?? frame - segment.StartFrame + (document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segmentId)?.VideoFinish?.Offset ?? 0));
    }
}
