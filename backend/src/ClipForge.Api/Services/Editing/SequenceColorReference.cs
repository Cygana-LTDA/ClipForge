using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>The shot of reference of another project: one project has one recording, so two cameras are two projects (docs/index.html#cor-outro-projeto).
/// That project is only read, and by a fixed version, so what was measured does not change under the proposal.</summary>
public sealed partial class SequenceReviewService
{
    /// <summary>What was compared with, for the warnings of the answer.</summary>
    /// <param name="Whole">The colour of the whole sequence it belongs to.</param>
    /// <param name="Unsure">It comes from another recording that may be Log and has no conversion.</param>
    private sealed record Compared(GradeDocument Grade, GradeDocument? Whole, bool Unsure, IReadOnlyList<string> Notes);

    /// <summary>The shot with the right colour, and the recording it was filmed in.</summary>
    private sealed record Wanted(Recording Recording, Shot Shot, Compared Compared);

    /// <summary>The version of the other project, or null when the reference is of this one.</summary>
    /// <exception cref="KeyNotFoundException">The project, the version or the segment does not exist.</exception>
    private async Task<SequenceDocument?> ElsewhereAsync(SequenceDocument document, ColorReference from, CancellationToken ct)
    {
        if (from is { ProjectId: null, RevisionId: null }) return null;
        if (from is not { ProjectId: { } projectId, RevisionId: { } revisionId })
            throw new ArgumentException("reference: para usar um trecho de outro projeto, envie projectId e revisionId juntos.");
        if (projectId == document.Source.ProjectId)
            throw new ArgumentException("reference: projectId é o deste mesmo projeto. Para usar um trecho desta versão, tire projectId e revisionId.");
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.Projects.AnyAsync(row => row.Id == projectId, ct)) throw new KeyNotFoundException("O projeto da referência não foi encontrado.");
        SequenceDocument other;
        try { other = SequenceService.ToRevision(await SequenceService.FindRevisionAsync(db, projectId, revisionId, ct)).Document; }
        catch (KeyNotFoundException) { throw new KeyNotFoundException("A versão da sequência não foi encontrada no projeto da referência."); }
        return other.Segments.Any(segment => segment.Id == from.SegmentId) ? other : throw new KeyNotFoundException("O trecho de referência não foi encontrado nessa versão do projeto dele.");
    }

    /// <summary>The shot of another project as its own finished video shows it: its conversion, the marks of its file and the colour of its whole sequence.</summary>
    /// <param name="document">The sequence that will change.</param>
    /// <exception cref="ArgumentException">The recording is HDR or Log and nothing converts it: its numbers would be of another scale.</exception>
    private async Task<Wanted> WantedAsync(SequenceDocument document, SequenceDocument other, ColorReference from, GradeDocument? given, CancellationToken ct)
    {
        try
        {
            var recording = await RecordingAsync(other, ct);
            var shot = await ShotAsync(other, from.SegmentId, given, ct);
            var raw = Unconverted(recording, shot.Grade)?.Hint;
            // A curve that the file declares is certain. From the camera and the ten bits alone it is a guess, and an ordinary recording would have no way in.
            if (raw is { Type: "hdr" } || raw is not null && string.Equals(recording.Marks.Source.Transfer, "vlog", StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException($"{raw.Reason} Falta converter para cor comum. Abra a cor desse trecho no projeto dele, converta, grave e escolha a versão nova.");
            var whole = other.Assembly?.Grade;
            var notes = new List<string>();
            if (raw is not null) notes.Add("O trecho de referência parece Log e está sem conversão. Confira antes de aceitar.");
            if (whole is not null && Grading.Acts(whole))
            {
                // The same colour over both videos comes on its own over the proposal too, and counted here it would come twice.
                if (document.Assembly?.Grade is { } mine && Grading.Write(mine) == Grading.Write(whole)) notes.Add("As duas sequências têm a mesma cor por cima. Ela ficou fora da conta dos dois lados.");
                else
                {
                    shot = shot with { Over = whole, Context = CubeLut.Context(SequenceGrades.Find(await LutsAsync([shot.Grade, whole], ct))) };
                    notes.Add("O trecho de referência entrou com a cor da sequência inteira do projeto dele.");
                }
            }
            return new(recording, shot, new(shot.Grade, whole, raw is not null, notes));
        }
        catch (ArgumentException error) { throw new ArgumentException(OfReference(error)); }
        catch (SequenceMediaException error) { throw new SequenceMediaException(OfReference(error)); }
    }

    private static string OfReference(Exception error) => $"No projeto da referência: {error.Message}";
}
