using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The optional body of a transcription request. Without it, the whole video is heard with the names the project already has.</summary>
/// <param name="Names">Names and terms of this video. They replace the ones of the project; an empty list clears them.</param>
/// <param name="Pieces">Hear only these again, with <paramref name="Model"/>: the new revision keeps every other word of the current one.</param>
/// <param name="Model">The model of the pieces, already on this machine; <see cref="TranscriptionRequests.SecondModel"/> without it.</param>
public sealed record TranscribeRequest(IReadOnlyList<string>? Names = null, IReadOnlyList<TranscribePiece>? Pieces = null, string? Model = null);
public sealed record TranscribePiece(double StartSeconds, double EndSeconds);

/// <summary>What one job was asked, in <see cref="Job.RequestJson"/>: a later change of the names does not change a job that waits.</summary>
public sealed record TranscriptionOrder(IReadOnlyList<string>? Names = null, TranscriptionRetake? Retake = null)
{
    private static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web)
    { DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull };

    public static TranscriptionOrder Of(Job job) =>
        job.RequestJson is null ? new() : JsonSerializer.Deserialize<TranscriptionOrder>(job.RequestJson, Options)!;

    public string? ToJson() => Names is not { Count: > 0 } && Retake is null ? null : JsonSerializer.Serialize(this, Options);
}

public sealed record TranscriptionRetake(Guid RevisionId, string Model, IReadOnlyList<TranscribePiece> Pieces);

/// <summary>Another transcription of this project, asked differently, is still running.</summary>
public sealed class TranscriptionBusyException() : InvalidOperationException(
    "Este projeto já tem uma transcrição em andamento, com outro pedido. Espere ela terminar ou cancele-a, e peça de novo.");

/// <summary>Turns a request into a queued job (docs/index.html#transcricao).</summary>
public sealed class TranscriptionRequests(IDbContextFactory<AppDbContext> factory)
{
    public const string SecondModel = WhisperSelection.LargerModel;

    // Whisper keeps about 220 tokens of a hint, and the longer it is, the more speech the pass with the names skips: a name said
    // there stays as it was heard. So the list must be short.
    public const int MostNames = 20;
    public const int LongestName = 40;
    public const int MostCharacters = 200;
    public const int MostPieces = 50;
    public const double ShortestPiece = .5;

    /// <summary>Two requests at once would both see no job running, and the second to finish would undo the pieces of the first.</summary>
    private readonly SemaphoreSlim asking = new(1, 1);

    /// <summary>The job to put in the queue, or the one that already does the same.</summary>
    public async Task<(Job Job, bool Created)> RequestAsync(Guid projectId, TranscribeRequest? request, CancellationToken ct)
    {
        await asking.WaitAsync(ct);
        try { return await AskAsync(projectId, request, ct); }
        finally { asking.Release(); }
    }

    private async Task<(Job Job, bool Created)> AskAsync(Guid projectId, TranscribeRequest? request, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.FindAsync([projectId], ct) ?? throw new KeyNotFoundException(NotFoundSentences.NoProject);
        if (!project.HasAudio) throw new ArgumentException("Este vídeo não possui áudio.");
        if (request?.Names is { } asked) project.TranscriptNamesJson = Checked(asked) is { Length: > 0 } names ? JsonSerializer.Serialize(names) : null;
        var order = new TranscriptionOrder(project.ReadTranscriptNames(), await RetakeAsync(db, project, request, ct)).ToJson();

        var active = await db.Jobs.FirstOrDefaultAsync(job => job.ProjectId == projectId && job.Kind == JobKinds.Transcribe &&
            (job.Status == JobStatus.Queued || job.Status == JobStatus.Running), ct);
        // A request that says nothing is answered with whatever runs, as always; one that asks for something else must not look accepted.
        if (active is not null)
            return request is null or { Names: null, Pieces: null } || active.RequestJson == order ? (active, false) : throw new TranscriptionBusyException();

        var job = Job.Create(JobKinds.Transcribe, projectId: projectId);
        job.RequestJson = order;
        db.Jobs.Add(job);
        await db.SaveChangesAsync(ct);
        return (job, true);
    }

    private static string[] Checked(IReadOnlyList<string> asked)
    {
        var names = asked.Select(name => name?.Trim() ?? "").Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        if (names.Any(name => name.Length is 0 or > LongestName || name.Any(letter => letter == ',' || char.IsControl(letter))))
            throw new ArgumentException($"Cada nome é um item da lista, sem vírgula nem quebra de linha, com até {LongestName} caracteres.");
        if (names.Length > MostNames || string.Join(", ", names).Length > MostCharacters)
            throw new ArgumentException($"A lista aceita até {MostNames} nomes e {MostCharacters} caracteres ao todo: com uma lista longa, o Whisper deixa de ouvir os nomes. Deixe só os que ele erra.");
        return names;
    }

    private static async Task<TranscriptionRetake?> RetakeAsync(AppDbContext db, Project project, TranscribeRequest? request, CancellationToken ct)
    {
        if (request?.Pieces is not { } asked)
            return request?.Model is null ? null : throw new ArgumentException("O modelo só se escolhe junto de «pieces», os trechos a ouvir de novo.");
        if (asked.Count is 0 or > MostPieces) throw new ArgumentException($"Informe de 1 a {MostPieces} trechos.");
        if (asked.Any(piece => piece is null || !double.IsFinite(piece.StartSeconds) || !double.IsFinite(piece.EndSeconds) || piece.StartSeconds < 0 ||
                piece.EndSeconds - piece.StartSeconds < ShortestPiece || piece.EndSeconds > project.DurationSeconds + .05))
            throw new ArgumentException($"Cada trecho precisa de início e fim dentro do vídeo, com ao menos {ShortestPiece} s.");
        var pieces = asked.OrderBy(piece => piece.StartSeconds).ToArray();
        if (pieces.Zip(pieces.Skip(1)).Any(pair => pair.Second.StartSeconds < pair.First.EndSeconds))
            throw new ArgumentException("Os trechos não podem se sobrepor.");
        var model = request.Model ?? SecondModel;
        // The name goes to a program that would also take a folder.
        if (model.Length is 0 or > 40 || !model.All(letter => char.IsAsciiLetterOrDigit(letter) || letter is '.' or '-'))
            throw new ArgumentException("Nome de modelo inválido. Exemplo: medium.");
        var current = await db.TranscriptRevisions.AsNoTracking().FirstOrDefaultAsync(row => row.ProjectId == project.Id && row.IsCurrent, ct);
        if (current is not { IsWordAnalysisCompatible: true })
            throw new ArgumentException("Para ouvir só alguns trechos de novo, o projeto precisa de uma transcrição com o tempo de cada palavra. Transcreva o vídeo antes.");
        return new(current.Id, model, pieces);
    }
}
