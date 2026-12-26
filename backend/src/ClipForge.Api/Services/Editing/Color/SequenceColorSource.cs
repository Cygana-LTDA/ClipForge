using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>How the recording says it was made, and what that suggests (docs/index.html#cor-entrada). It is read from the file when somebody asks, and not
/// kept: it takes a tenth of a second, and so the recordings of old projects have it too.</summary>
/// <param name="Hint">Null when nothing points to HDR or Log, which is not a proof that the recording is ordinary.</param>
/// <param name="Layers">Ready to go into a grade, one for each conversion the hint names. Nothing enters a video until somebody saves it.</param>
/// <param name="LogLayers">The same for every Log profile with a formula, whatever the hint says: the person may know the camera when the file does not tell.</param>
public sealed record SequenceColorSource(GradeSource Source, GradeSourceHint? Hint, IReadOnlyList<GradeLayer> Layers, IReadOnlyList<GradeLayer> LogLayers);

/// <param name="Conversions">What is probably wrong with the conversion of this recording.</param>
/// <param name="Export">What a <c>.cube</c> of the grade leaves out.</param>
/// <param name="Video">What the grade costs in the finished video.</param>
public sealed record SequenceColorNotices(IReadOnlyList<GradeNotice> Conversions, IReadOnlyList<GradeNotice> Export, IReadOnlyList<GradeNotice> Video);

public sealed partial class SequenceReviewService
{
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
        if (clock < 0) throw new ArgumentException("frame: informe o quadro do relógio da animação, a partir de 0.");
        if (size is not (null or 17 or 33 or 65 or 129)) throw new ArgumentException("size: use 17, 33, 65 ou 129 pontos. A maioria dos programas lê 33 e 65.");
        if (!Grading.Acts(grade)) throw new ArgumentException("Este ajuste não muda nenhuma cor. Não há o que exportar.");
        var tables = await ColorLuts.OpenAsync(luts, [grade], ct);
        if (tables.Count > 0 && !licenseConfirmed)
            throw new ArgumentException("O ajuste contém uma LUT importada. Confira se a licença dela deixa repassar e peça de novo com licenseConfirmed=true.");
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

    private async Task<bool> IsSilentAsync(Guid projectId, CancellationToken ct)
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
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException("Projeto não encontrado.");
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
}
