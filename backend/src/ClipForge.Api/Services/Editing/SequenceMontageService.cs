using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;
using TranscriptValidationException = ClipForge.Core.Transcripts.TranscriptValidationException;

namespace ClipForge.Api.Services.Editing;

/// <param name="Revision">Null in a preview: nothing was written.</param>
public sealed record MontageResponse(SequenceRevisionInfo? Revision, SequenceDocument Document, IReadOnlyList<MontagePiece> Segments,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<MontageNote>? Notes,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SequenceTextWarning>? Warnings)
{
    /// <summary>Only in a preview of a document whose expected revision is no longer the current one.</summary>
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public MontageStale? Stale { get; init; }
}

/// <param name="CurrentRevisionId">Null when the project has no sequence.</param>
public sealed record MontageStale(Guid? CurrentRevisionId, string Message);

/// <summary>Reading of <c>clipforge.clip-montage</c> v1 (docs/index.html#montagem-clipe).</summary>
public static class SequenceMontageContract
{
    public const int MaxBytes = 262_144;
    internal static readonly JsonSerializerOptions Json = new(SequenceAssemblyContract.Json) { AllowDuplicateProperties = false };

    public static ClipMontage Parse(JsonElement payload)
    {
        if (payload.ValueKind != JsonValueKind.Object) throw new MontageException("documento", "Envie um objeto JSON.");
        // The absence of the field is not the same as null: null says «this project has no sequence yet».
        if (!payload.TryGetProperty("expectedCurrentRevisionId", out _))
            throw new MontageException("expectedCurrentRevisionId", "Informe a versão atual da sequência, ou null quando o projeto ainda não tem uma.");
        try { return payload.Deserialize<ClipMontage>(Json)!; }
        catch (JsonException error)
        {
            throw new MontageException(Field(error.Path), SequenceTitleMotion.Refusal(payload) ?? "Campo desconhecido, repetido, incompleto ou com o tipo errado. Confira o nome e o valor em docs/index.html#montagem-clipe.");
        }
    }

    private static string Field(string? path) => path is null or "$" ? "documento" : path.StartsWith("$.", StringComparison.Ordinal) ? path[2..] : path;

    internal static object Capabilities => new
    {
        contract = SequenceMontage.Contract, version = SequenceMontage.Version, SequenceMontage.Layouts,
        SequenceMontage.MinPartHeight, SequenceMontage.MinPartWidth, SequenceMontage.MaxGap, maxBreathSeconds = SequenceMontage.MaxBreath,
        maxLayers = SequenceAssembler.MaxSegments, maxPoints = SequenceFraming.MaxPoints, maxTitles = SequenceTitles.MaxItems, MaxBytes, maxStills = SequenceStills.MaxFrames, formats = FrameFormat.All.Select(format => format.Name)
    };
}

public sealed partial class SequenceService
{
    /// <summary>Compiles a whole clip into exactly one revision, or into none. A project without a sequence gets it here.</summary>
    public async Task<MontageResponse> MontageAsync(Guid projectId, ClipMontage montage, bool dryRun, CancellationToken ct,
        string client = RequestClient.ApiClient)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var requestHash = RequestHash(montage);
        if (!dryRun && await FindMontageAsync(db, projectId, montage, requestHash, ct) is { } replay) return replay;
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw ProjectNotFound();
        // Hashing a long original can take a minute. Refuse a stale request first, and never hash inside the write lock.
        var current = await CurrentAsync();
        // A simulation writes nothing, so another clip of the same project saved meanwhile does not stop it: it is said in the answer.
        if (!dryRun) RequireCurrent(current, montage.ExpectedCurrentRevisionId);
        var stale = dryRun && current != montage.ExpectedCurrentRevisionId ? new MontageStale(current,
            "A simulação vale, mas gravar este documento será recusado: " + (current is null
                ? "o projeto não tem sequência, e expectedCurrentRevisionId deve ser null."
                : $"a versão atual é {current}, e expectedCurrentRevisionId diz outra.")) : null;
        var before = current is { } id ? ToRevision(await FindRevisionAsync(db, projectId, id, ct)).Document : null;
        string? format;
        // A wrong format is said before the minute the reading may take.
        try { format = SequenceFormat.Next(before, montage.Format); }
        catch (ArgumentException error) { throw new MontageException("format", error.Message); }
        var created = current is null ? await sources.ReadAsync(project, ct) : null;
        var original = before?.Original;
        if (created is not null || montage.Original is not null)
        {
            try { original = await sources.ReadOriginalAsync(project, format, montage.Original, ct); }
            catch (ArgumentException error) { throw new MontageException("original", error); }
        }
        var music = await MontageMusicAsync(projectId, montage.Music, ct);

        await using var transaction = dryRun ? null : await db.Database.BeginTransactionAsync(ct);
        if (transaction is not null)
        {
            if (await FindMontageAsync(db, projectId, montage, requestHash, ct) is { } raced) return raced;
            RequireCurrent(await CurrentAsync(), montage.ExpectedCurrentRevisionId);
            if (!await db.Projects.AnyAsync(row => row.Id == projectId && row.SourcePath == project.SourcePath, ct))
                throw new SequenceConflictException("O projeto ou o vídeo original mudou durante a leitura.");
        }
        var sequence = await db.EditingSequences.SingleOrDefaultAsync(row => row.ProjectId == projectId, ct);
        // The current revision is still the one read above: inside a write, RequireCurrent checked it again.
        var source = created ?? before!.Source;
        var sequenceId = sequence?.Id ?? SequenceMontage.IdFor(montage.RequestId ?? Guid.Empty, "sequence");
        var result = SequenceMontage.Compile(montage, new(sequenceId, source, project.Width, project.Height,
            await MontageTranscriptAsync(db, source, montage.Transcript, ct), music, format, original), ct);
        var problems = Enumerable.Range(0, montage.Titles?.Length ?? 0)
            .Select(index => (Index: index, Message: SequenceTitleMotion.Problem(result.Document, SequenceMontage.TitleId(montage.RequestId ?? Guid.Empty, index))))
            .Where(item => item.Message is not null).Select(item => new MontageProblem($"titles[{item.Index}].keys", item.Message!)).ToArray();
        if (problems.Length != 0) throw new MontageException(problems);
        var notes = result.Notes.Count == 0 ? null : result.Notes;
        var warnings = await TextWarningsAsync(db, result.Document, ct);
        if (transaction is null) return new(null, result.Document, result.Segments, notes, warnings) { Stale = stale };

        if (sequence is null) db.EditingSequences.Add(sequence = new() { Id = sequenceId, ProjectId = projectId });
        var saved = await AppendAsync(db, sequence, montage.RequestId!.Value, current, result.Document, client, ct, requestHash);
        await transaction.CommitAsync(ct);
        return new(saved.Revision, saved.Document, result.Segments, notes, warnings);

        Task<Guid?> CurrentAsync() => db.EditingSequences.AsNoTracking().Where(row => row.ProjectId == projectId)
            .Select(row => (Guid?)row.CurrentRevisionId).SingleOrDefaultAsync(ct);
    }

    /// <summary>The document this very request already saved, or null. Pictures of it must be of the saved version, even after
    /// the sequence moved on.</summary>
    public async Task<SequenceDocument?> SavedMontageAsync(Guid projectId, ClipMontage montage, CancellationToken ct)
    {
        if (montage.RequestId is not Guid requestId) return null;
        await using var db = await factory.CreateDbContextAsync(ct);
        var row = await Revisions(db, projectId).SingleOrDefaultAsync(revision => revision.RequestId == requestId, ct);
        return row is null || row.AssemblyRequestHash != RequestHash(montage) ? null : ToRevision(row).Document;
    }

    private static string RequestHash(ClipMontage montage) =>
        Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(montage, SequenceMontageContract.Json)));

    /// <summary>The same request again: the revision it wrote, with the notes rebuilt from the request and the pieces read from the revision.</summary>
    private async Task<MontageResponse?> FindMontageAsync(AppDbContext db, Guid projectId, ClipMontage montage, string requestHash, CancellationToken ct)
    {
        var requestId = montage.RequestId ?? Guid.Empty;
        var row = await Revisions(db, projectId).SingleOrDefaultAsync(revision => revision.RequestId == requestId, ct);
        if (row is null) return null;
        if (row.AssemblyRequestHash != requestHash) throw new SequenceConflictException("Este requestId já pertence a outro pedido de versão.");
        var saved = ToRevision(row);
        var project = await db.Projects.AsNoTracking().SingleAsync(item => item.Id == projectId, ct);
        var warnings = await TextWarningsAsync(db, saved.Document, ct);
        try
        {
            var transcript = await MontageTranscriptAsync(db, saved.Document.Source, montage.Transcript, ct);
            var result = SequenceMontage.Compile(montage, new(row.SequenceId, saved.Document.Source, project.Width, project.Height, transcript,
                await MontageMusicAsync(projectId, montage.Music, ct), saved.Document.Format, saved.Document.Original), ct);
            var pieces = result.Segments.Select(piece => SequenceMontage.AsSaved(piece, saved.Document, montage.Captions is null ? null : transcript)).ToArray();
            return new(saved.Revision, saved.Document, pieces, result.Notes.Count == 0 ? null : result.Notes, warnings);
        }
        // The revision is the answer. A report that can no longer be rebuilt must not turn a saved clip into an error.
        catch (MontageException) { return new(saved.Revision, saved.Document, [], null, warnings); }
    }

    // Null means «not found»: the compiler says which field to fix, next to the other problems of the document.
    private async Task<AssemblyTranscript?> MontageTranscriptAsync(AppDbContext db, SequenceSource source, MontageTranscript? wanted, CancellationToken ct)
    {
        if (wanted?.RevisionId is not Guid id) return null;
        var row = await TranscriptRows(db, source).SingleOrDefaultAsync(revision => revision.Id == id, ct);
        if (row is null || row.ContentHash != wanted.ContentHash) return null;
        try { return await LoadWordsAsync(row, ct); }
        catch (TranscriptValidationException error) { throw new MontageException("transcript", error.Message); }
    }
}
