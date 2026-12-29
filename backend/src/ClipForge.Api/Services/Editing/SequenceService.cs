using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequenceSegmentRequest(Guid Id, Guid? EditRevisionId);

/// <param name="Original">Only in the horizontal: how an original of another shape enters the screen. Omitted, the choice the sequence has.</param>
/// <param name="Format"><c>vertical</c> or <c>horizontal</c>, chosen by the first revision. Omitted, the vertical, or the one the sequence has.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SaveSequenceRequest(Guid RequestId, [property: JsonRequired] Guid? ExpectedCurrentRevisionId,
    string Name, IReadOnlyList<SequenceSegmentRequest> Segments, string? Format = null, PictureFit? Original = null);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SelectSequenceRequest(Guid RevisionId, Guid ExpectedCurrentRevisionId);

public sealed record SequenceRevisionInfo(Guid Id, Guid? ParentRevisionId, int Number, string Name, DateTimeOffset CreatedAt,
    Guid? RestoredFromRevisionId = null);
public sealed record SequenceRevision(SequenceRevisionInfo Revision, SequenceDocument Document);
public sealed record SequenceState(Guid? Id, Guid? CurrentRevisionId, IReadOnlyList<SequenceRevisionInfo> History);
public sealed class SequenceConflictException(string message) : Exception(message);

public sealed partial class SequenceService(IDbContextFactory<AppDbContext> factory, SequenceSourceReader sources, TimeProvider clock,
    ITranscriptSnapshotReader snapshotReader, SequenceBrollAssets brollAssets,
    SequenceGraphicsAssets? graphicsAssets = null, SequenceMusicAssets? musicAssets = null, ColorLuts? luts = null)
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    public async Task<SequenceState> GetStateAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var state = await db.EditingSequences.AsNoTracking().Where(s => s.ProjectId == projectId)
            .Select(s => new SequenceState(s.Id, s.CurrentRevisionId, s.Revisions.OrderByDescending(r => r.Number)
                .Select(r => new SequenceRevisionInfo(r.Id, r.ParentRevisionId, r.Number, r.Name, r.CreatedAt, r.RestoredFromRevisionId)).ToArray()))
            .SingleOrDefaultAsync(ct);
        if (state is not null) return state;
        if (!await db.Projects.AnyAsync(p => p.Id == projectId, ct)) throw ProjectNotFound();
        return new(null, null, []);
    }

    public async Task<SequenceRevision> GetRevisionAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return ToRevision(await FindRevisionAsync(db, projectId, revisionId, ct));
    }

    /// <summary>The size of the original as it is shown, for the capabilities. Null when there is no project or the file cannot be read:
    /// the limits are the same without it, and the first version still says what is wrong.</summary>
    public async Task<PictureShape?> ReadRecordingAsync(Guid projectId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var path = await db.Projects.AsNoTracking().Where(p => p.Id == projectId).Select(p => p.SourcePath).SingleOrDefaultAsync(ct);
        if (string.IsNullOrEmpty(path) || !File.Exists(path)) return null;
        try { return await sources.ReadShapeAsync(path, "do original", ct) is { Width: > 0, Height: > 0 } shape ? shape : null; }
        catch (SequenceMediaException) { return null; }
    }

    public async Task<SequenceRevision> SaveAsync(Guid projectId, SaveSequenceRequest request, CancellationToken ct,
        string client = EditorActivityService.ApiClient)
    {
        Validate(request);
        await using var db = await factory.CreateDbContextAsync(ct);
        var replay = await FindReplayAsync(db, projectId, request, ct);
        if (replay is not null) return replay;
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(p => p.Id == projectId, ct) ?? throw ProjectNotFound();
        var currentId = await db.EditingSequences.AsNoTracking().Where(s => s.ProjectId == projectId)
            .Select(s => (Guid?)s.CurrentRevisionId).SingleOrDefaultAsync(ct);
        if (currentId != request.ExpectedCurrentRevisionId)
        {
            // A retry may have committed since the first lookup, even if the source is now offline.
            replay = await FindReplayAsync(db, projectId, request, ct);
            if (replay is not null) return replay;
            RequireCurrent(currentId, request.ExpectedCurrentRevisionId);
        }
        var source = await sources.ReadAsync(project, ct);
        // The shape of the original is measured once, or again for a new choice: every later revision is held to the same bytes.
        var chosen = currentId is null || request.Original is not null ? await sources.ReadOriginalAsync(project, currentId is null ? request.Format
            : ToRevision(await FindRevisionAsync(db, projectId, currentId.Value, ct)).Document.Format, request.Original, ct) : null;

        // SQLite takes the write lock here. Recheck replay and current revision inside the same
        // transaction as the insert so independent app instances cannot fork the same write.
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        replay = await FindReplayAsync(db, projectId, request, ct);
        if (replay is not null) return replay;
        var sequence = await db.EditingSequences.SingleOrDefaultAsync(s => s.ProjectId == projectId, ct);
        RequireCurrent(sequence?.CurrentRevisionId, request.ExpectedCurrentRevisionId);
        if (!await db.Projects.AnyAsync(p => p.Id == projectId && p.SourcePath == project.SourcePath, ct))
            throw new SequenceConflictException("O projeto ou o vídeo original mudou durante a leitura.");
        SequenceDocument? current = null;
        if (sequence is null)
        {
            sequence = new() { Id = Guid.NewGuid(), ProjectId = projectId };
            db.EditingSequences.Add(sequence);
        }
        else
        {
            current = ToRevision(await FindRevisionAsync(db, projectId, sequence.CurrentRevisionId, ct)).Document;
            if (current.Source.Sha256 != source.Sha256)
                throw new SequenceConflictException("O arquivo original tem um SHA-256 diferente do registrado na sequência.");
        }

        var format = SequenceFormat.Next(current, request.Format);
        var original = chosen ?? current?.Original;
        var segments = await ResolveSegmentsAsync(db, source, request.Segments, format, original, ct);
        var document = SequenceProjection.Build(sequence.Id, request.Name, source, segments, format, original);
        var result = await AppendAsync(db, sequence, request.RequestId, request.ExpectedCurrentRevisionId, document, client, ct);
        await transaction.CommitAsync(ct);
        return result;
    }

    private async Task<SequenceRevision> AppendAsync(AppDbContext db, EditingSequence sequence, Guid requestId,
        Guid? parent, SequenceDocument document, string client, CancellationToken ct, string? assemblyHash = null, Guid? restored = null)
    {
        var number = (await db.EditingSequenceRevisions.Where(r => r.SequenceId == sequence.Id)
            .MaxAsync(r => (int?)r.Number, ct) ?? 0) + 1;
        var revision = new EditingSequenceRevision
        {
            Id = Guid.NewGuid(), SequenceId = sequence.Id, RequestId = requestId, AssemblyRequestHash = assemblyHash,
            ParentRevisionId = parent, RestoredFromRevisionId = restored, Number = number, Name = document.Name,
            DocumentJson = JsonSerializer.Serialize(document, Json), CreatedAt = clock.GetUtcNow(), Client = client
        };
        db.EditingSequenceRevisions.Add(revision);
        sequence.CurrentRevisionId = revision.Id;
        await db.SaveChangesAsync(ct);
        return new(Info(revision), document);
    }

    public async Task<SequenceRevision> SelectAsync(Guid projectId, SelectSequenceRequest request, CancellationToken ct)
    {
        if (request.RevisionId == Guid.Empty || request.ExpectedCurrentRevisionId == Guid.Empty)
            throw new ArgumentException("Informe a versão a selecionar e a versão atual esperada.");
        await using var db = await factory.CreateDbContextAsync(ct);
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        var revision = await FindRevisionAsync(db, projectId, request.RevisionId, ct);
        var result = ToRevision(revision);
        var sequence = await db.EditingSequences.SingleAsync(s => s.Id == revision.SequenceId, ct);
        if (sequence.CurrentRevisionId != revision.Id)
        {
            RequireCurrent(sequence.CurrentRevisionId, request.ExpectedCurrentRevisionId);
            sequence.CurrentRevisionId = revision.Id;
            await db.SaveChangesAsync(ct);
            await transaction.CommitAsync(ct);
        }
        return result;
    }

    private static async Task<IReadOnlyList<SequenceSegmentInput>> ResolveSegmentsAsync(AppDbContext db,
        SequenceSource source, IReadOnlyList<SequenceSegmentRequest> segments, string? format, SequenceOriginal? original, CancellationToken ct)
    {
        var duration = source.DurationMicroseconds / 1_000_000m;
        if (segments[0].EditRevisionId is null)
        {
            var transcript = await db.TranscriptRevisions.AsNoTracking().SingleOrDefaultAsync(r =>
                r.ProjectId == source.ProjectId && r.IsCurrent && r.IsWordAnalysisCompatible, ct);
            return [new(segments[0].Id, null, null, source.FileName, 0, duration, PinTranscript(transcript, source), [])];
        }

        var ids = segments.Select(s => s.EditRevisionId!.Value).Distinct().ToArray();
        var edits = await db.EditRevisions.AsNoTracking().Include(r => r.Clip)
            .Where(r => ids.Contains(r.Id) && r.Clip.ProjectId == source.ProjectId).ToDictionaryAsync(r => r.Id, ct);
        if (edits.Count != ids.Length) throw new KeyNotFoundException("Revisão de corte não encontrada neste projeto.");
        var clipIds = edits.Values.Select(r => r.ClipId).Distinct().ToArray();
        var candidates = await db.ClipCandidates.AsNoTracking().Include(c => c.TranscriptRevision)
            .Where(c => c.PromotedClipId != null && clipIds.Contains(c.PromotedClipId.Value)).ToListAsync(ct);
        return segments.Select(segment =>
        {
            var edit = edits[segment.EditRevisionId!.Value];
            var document = EditRevisionService.Parse(edit);
            EditRevisionService.Validate(document, (double)duration);
            if ((decimal)document.StartSeconds >= duration)
                throw new ArgumentException("O início de um corte está fora da duração medida do original.");
            RequireCutFits(document, format, original);
            var candidate = candidates.SingleOrDefault(c => c.PromotedClipId == edit.ClipId);
            var captions = document.Captions.Enabled
                ? document.Captions.Cues.Select(c => new SequenceCaption(c.Id, (decimal)c.StartSeconds, (decimal)c.EndSeconds, c.Text)).ToArray()
                : [];
            return new SequenceSegmentInput(segment.Id, edit.Id, edit.ClipId, edit.Clip.Title,
                (decimal)document.StartSeconds, (decimal)document.EndSeconds,
                PinTranscript(candidate?.TranscriptRevision, source, candidate), captions);
        }).ToArray();
    }

    private static SequenceTranscript? PinTranscript(TranscriptRevision? revision, SequenceSource source, ClipCandidate? candidate = null) =>
        revision is { IsWordAnalysisCompatible: true } && revision.ProjectId == source.ProjectId &&
        string.Equals(revision.SourceFingerprint, source.Sha256, StringComparison.OrdinalIgnoreCase)
            ? new(revision.Id, revision.ContentHash, candidate?.Id, candidate?.StartWordIndex, candidate?.EndWordIndex) : null;

    private static void Validate(SaveSequenceRequest request)
    {
        if (request.RequestId == Guid.Empty) throw new ArgumentException("Informe um requestId válido.");
        SequenceFormat.Stored(request.Format);
        if (string.IsNullOrWhiteSpace(request.Name) || request.Name.Length > 120)
            throw new ArgumentException("Informe um nome de versão com até 120 caracteres.");
        if (request.Segments is not { Count: >= 1 and <= 50 } ||
            request.Segments.Any(s => s is null || s.Id == Guid.Empty || s.EditRevisionId == Guid.Empty) ||
            request.Segments.Select(s => s.Id).Distinct().Count() != request.Segments.Count)
            throw new ArgumentException("Informe de um a 50 segmentos com IDs válidos e distintos.");
        if (request.Segments.Count > 1 && request.Segments.Any(s => s.EditRevisionId is null))
            throw new ArgumentException("Use o original inteiro ou monte a versão com revisões salvas de cortes.");
    }

    private static async Task<SequenceRevision?> FindReplayAsync(AppDbContext db, Guid projectId,
        SaveSequenceRequest request, CancellationToken ct)
    {
        var found = await Revisions(db, projectId).SingleOrDefaultAsync(r => r.RequestId == request.RequestId, ct);
        if (found is null) return null;
        var replay = ToRevision(found);
        if (found.AssemblyRequestHash is not null || found.ParentRevisionId != request.ExpectedCurrentRevisionId || found.Name != request.Name ||
            // Only a first revision takes the vertical from the absence of the field; the others may have inherited any format.
            (request.Format is not null || found.ParentRevisionId is null) && SequenceFormat.Stored(request.Format) != replay.Document.Format ||
            request.Original is { } original && (original.Fit, original.Background) != (replay.Document.Original?.Fit, replay.Document.Original?.Background) ||
            !replay.Document.Segments.Select(s => new SequenceSegmentRequest(s.Id, s.EditRevisionId)).SequenceEqual(request.Segments))
            throw new SequenceConflictException("Este requestId já pertence a outro pedido de versão.");
        return replay;
    }

    private static IQueryable<EditingSequenceRevision> Revisions(AppDbContext db, Guid projectId) =>
        from sequence in db.EditingSequences.AsNoTracking()
        where sequence.ProjectId == projectId
        from revision in sequence.Revisions
        select revision;

    internal static async Task<EditingSequenceRevision> FindRevisionAsync(AppDbContext db, Guid projectId, Guid revisionId, CancellationToken ct) =>
        await Revisions(db, projectId).SingleOrDefaultAsync(r => r.Id == revisionId, ct)
            ?? throw new KeyNotFoundException("Versão da sequência não encontrada neste projeto.");

    internal static SequenceRevision ToRevision(EditingSequenceRevision row)
    {
        var document = JsonSerializer.Deserialize<SequenceDocument>(row.DocumentJson, Json);
        // What v6 wraps follows the rules of v1–v5.
        var under = document is null ? null : SequenceFormat.Unwrap(document);
        if (document is not { Schema: SequenceProjection.Schema } || document.SequenceId != row.SequenceId || under is null ||
            !((under.BaseVersion == SequenceProjection.Version && under.Assembly is null) ||
                (under.BaseVersion is SequenceAssembler.Version or SequenceAssembler.FinishVersion && under.Assembly is not null)) ||
            // v5 = graphics over a v1–v4 projection; v4 = B-roll over v1–v3. Each layer exists only with items.
            !(under.Version == SequenceGraphics.DocumentVersion
                ? under.Graphics is { Items.Count: > 0, BaseVersion: >= 1 and < SequenceGraphics.DocumentVersion }
                : under.Graphics is null) ||
            !((under.Graphics?.BaseVersion ?? under.Version) == SequenceBroll.DocumentVersion
                ? under.Broll is { Items.Count: > 0 } : under.Broll is null))
            throw new InvalidDataException("O documento da sequência é incompatível.");
        return new(Info(row), document);
    }

    private static SequenceRevisionInfo Info(EditingSequenceRevision row) =>
        new(row.Id, row.ParentRevisionId, row.Number, row.Name, row.CreatedAt, row.RestoredFromRevisionId);

    private static void RequireCurrent(Guid? current, Guid? expected)
    {
        if (current != expected) throw new SequenceConflictException("A versão atual mudou. Recarregue o histórico antes de continuar.");
    }

    private static KeyNotFoundException ProjectNotFound() => new("Projeto não encontrado.");
}
