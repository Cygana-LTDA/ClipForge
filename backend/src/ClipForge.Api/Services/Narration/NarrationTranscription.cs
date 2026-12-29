using System.Security.Cryptography;
using System.Text.Json;
using System.Threading.Channels;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.NarrationVoices;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

/// <summary>Runs the pipeline Whisper over a narration WAV (worker/transcription/transcribe.py).</summary>
public interface INarrationTranscriber
{
    /// <summary>Model and language for a narration profile language (<c>en-us</c>, <c>en-gb</c> or <c>pt-br</c>).</summary>
    WhisperSelection Select(string profileLanguage);

    /// <summary>
    /// The passes to try, in order, over a narration of <paramref name="script"/> (its paragraphs, or none to give no hint): the next one runs only when
    /// the output of the one before fails the validation.
    /// </summary>
    IReadOnlyList<WhisperSelection> Attempts(string profileLanguage, IReadOnlyList<string> script) => [Select(profileLanguage)];

    /// <summary>Writes transcript.json and transcript.srt into <paramref name="outputDirectory"/>; reports 0–100.</summary>
    Task<(string Json, string Srt)> TranscribeAsync(string audioPath, string outputDirectory, WhisperSelection whisper,
        Action<double>? onProgress, CancellationToken ct);
}

/// <summary>
/// English narrations use exactly the media pipeline's model and language (Worker:WhisperModel, Worker:Language;
/// <c>small.en</c>/<c>en</c> by default), so their transcription is the one every other English transcript gets. pt-BR
/// narrations use a multilingual model with <c>pt</c>: the one of Narration:Transcription:PortugueseModel, or else
/// <c>medium</c> when it is already installed, because <c>small</c> misspells Portuguese far more
/// (docs/index.html#transcricao), and <c>small</c> when it is not. No pass looks for a model on the network: a narration
/// never downloads one, and a model that is missing is an error that says how to install it.
/// </summary>
/// <param name="installed">Whether a model is on this machine; null asks the Hugging Face cache.</param>
public sealed class WhisperNarrationTranscriber(TranscriptService transcripts, IConfiguration configuration, Func<string, bool>? installed = null)
    : INarrationTranscriber
{
    public const string PortugueseLanguage = "pt";
    private const string LargerModel = "medium";
    private const string SmallerModel = "small";

    public WhisperSelection Select(string profileLanguage) => SelectFor(configuration, profileLanguage, installed);

    public static WhisperSelection SelectFor(IConfiguration configuration, string profileLanguage, Func<string, bool>? installed = null)
    {
        if (!NarrationEngines.PortugueseLanguages.Contains(profileLanguage))
            return TranscriptService.DefaultWhisperFrom(configuration) with { LocalOnly = true };
        if (configuration["Narration:Transcription:PortugueseModel"] is not { Length: > 0 } configured)
            return new((installed ?? InstalledWhisper.Has)(LargerModel) ? LargerModel : SmallerModel, PortugueseLanguage, LocalOnly: true);
        var model = configured.Trim();
        // An English-only checkpoint (".en") would transcribe Portuguese speech as English words.
        if (model.EndsWith(".en", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Narration:Transcription:PortugueseModel precisa ser um modelo multilíngue do Whisper.");
        return new(model, PortugueseLanguage, LocalOnly: true);
    }

    /// <summary>
    /// The memory of a job of this model, when it is not the one of its row in the machine's table (measured for the small one):
    /// medium int8 took 2.6 GB with the script as the hint and 2.3 GB checking the voice, from 102 s of speech on.
    /// </summary>
    internal static double? RamMiB(string model) => model == LargerModel ? 2700 : null;

    public IReadOnlyList<WhisperSelection> Attempts(string profileLanguage, IReadOnlyList<string> script) =>
        AttemptsFor(Select(profileLanguage), script);

    /// <summary>
    /// Portuguese runs window after window with the script as the hint: in the batch the same hint makes Whisper skip whole
    /// stretches. What changes between one attempt and the next is what may have broken the one before: the hint, then the model.
    /// English keeps its first pass, and only a refused one runs again outside the batch.
    /// </summary>
    public static IReadOnlyList<WhisperSelection> AttemptsFor(WhisperSelection first, IReadOnlyList<string> script)
    {
        if (first.Language != PortugueseLanguage)
            return [first, first with { Sequential = true }];
        var plain = first with { Sequential = true };
        WhisperSelection[] hinted = script.Count == 0 ? [] : [plain with { Hint = string.Join(' ', script) }];
        // The smaller model takes less memory too, for a machine where the larger one does not run.
        return first.Model == SmallerModel ? [.. hinted, plain] : [.. hinted, plain, Smaller(plain)];
    }

    /// <summary>
    /// The passes that say what the voice said, for a transcript made with the script as the hint: with it, Whisper writes the
    /// script even where the voice said something else. A transcript without a hint is its own check, and there are none.
    /// </summary>
    public static IReadOnlyList<WhisperSelection> ChecksFor(WhisperSelection published)
    {
        if (published.Hint is null) return [];
        // Without the hint the batch loses nothing, and it is the faster one. With 4 windows the medium model takes what the pass
        // before took, 2.3 GB; with 8, 3.5 GB, in the same time and with the same words.
        var plain = published with { Hint = null, Stretches = null, Sequential = false, Unprompted = true, MostWindows = 4 };
        // The batch may put a word past the end of the audio, which is refused; one window after the other does not. It comes before
        // the smaller model, which in Portuguese skips whole sentences: the check would ask a person to listen to what is right.
        var alone = plain with { Sequential = true, MostWindows = null };
        return published.Model == SmallerModel ? [plain, alone] : [plain, alone, Smaller(plain)];
    }

    private static WhisperSelection Smaller(WhisperSelection pass) => pass with { Model = SmallerModel };

    public Task<(string Json, string Srt)> TranscribeAsync(string audioPath, string outputDirectory, WhisperSelection whisper,
        Action<double>? onProgress, CancellationToken ct) =>
        transcripts.TranscribeAsync(audioPath, outputDirectory, ct, progress =>
        {
            if (progress.Stage == "transcribing") onProgress?.Invoke(progress.Percent);
        }, whisper);
}

public sealed partial class NarrationService
{
    /// <summary>What a pass did not use is left out, so a plain one records what it always did.</summary>
    private static readonly JsonSerializerOptions ModelConfigurationJson = new(ProductionJson.Options)
    {
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull, WriteIndented = false,
    };
    private static readonly JsonSerializerOptions TranscriptJson = new() { PropertyNameCaseInsensitive = true };
    // Whisper reports the decoded duration; a larger gap means it did not transcribe this WAV.
    private const double TranscriptDurationToleranceSeconds = 0.5;
    private const int TranscriptSchema = 1;

    /// <summary>
    /// Transcribes the master WAV of the job's narration revision and publishes one immutable transcript revision for it.
    /// Idempotent per narration revision: when a transcript already exists (a replay after a crash, or another job won)
    /// the job points to it and publishes nothing. Whisper output is untrusted process output: it is validated with the
    /// same word rules as media transcripts and re-read through the Core snapshot reader before publication.
    /// </summary>
    public async Task ProcessTranscriptionJobAsync(Guid jobId, CancellationToken ct)
    {
        var setup = await WithTransactionAsync(write: false, (db, token) => ReadTranscriptionSetupAsync(db, jobId, token), ct);
        if (setup is null)
            return;
        if (setup.Existing is null)
        {
            if (!await ArtifactMatchesAsync(setup.Revision.AudioSha256, ct))
                throw new InvalidDataException("O WAV da narração não está disponível ou não corresponde ao hash registrado.");
            var transcriptId = Guid.NewGuid();
            var relative = Path.Combine("production", "narration", "transcripts", transcriptId.ToString("N"));
            var folder = paths.SafeUnderRoot(Path.Combine(paths.Root, relative));
            var published = false;
            try
            {
                var source = new TranscribedAudio(setup.ProductionProjectId, setup.Revision.Id, setup.Revision.AudioSha256,
                    setup.Revision.Frames, setup.Revision.SampleRate);
                var transcript = await TranscribeUntilValidAsync(jobId, source, ArtifactPath(setup.Revision.AudioSha256), setup.Language,
                    setup.Script, transcriptId, relative, ct);
                published = await PublishTranscriptAsync(jobId, transcript, ct);
            }
            finally
            {
                // Only a published transcript keeps its folder; a failed, cancelled or duplicate pass leaves nothing.
                if (!published && Directory.Exists(folder))
                {
                    try { Directory.Delete(folder, recursive: true); }
                    catch (IOException) { }
                    catch (UnauthorizedAccessException) { }
                }
            }
        }
        else
            await PublishTranscriptAsync(jobId, null, ct);
    }

    /// <summary>Queued transcription jobs created when <paramref name="narrationJobId"/> published its revision.</summary>
    public async Task<IReadOnlyList<Guid>> QueuedTranscriptionJobsAsync(Guid narrationJobId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var revision = await db.Set<NarrationWork>().AsNoTracking().Where(row => row.JobId == narrationJobId)
            .Select(row => row.ResultRevisionId).SingleOrDefaultAsync(ct);
        if (revision is null)
            return [];
        return await db.Set<NarrationTranscriptionWork>().AsNoTracking()
            .Where(row => row.NarrationRevisionId == revision && row.Job.Status == JobStatus.Queued)
            .Select(row => row.JobId).ToListAsync(ct);
    }

    /// <summary>
    /// Requests the transcription of a revision that has none: a revision published before automatic transcription, or
    /// one whose transcription failed or was cancelled. Returns the existing transcript or active job instead of queueing
    /// a second one, so repeated requests are harmless.
    /// </summary>
    public Task<NarrationTranscriptStatus> RequestTranscriptionAsync(Guid id, Guid revisionId, TranscribeNarrationRequest input, string key,
        CancellationToken ct) =>
        MutateAsync("transcribe_narration", id, new { revisionId }, input.Actor, key, null, null, async (db, now, token) =>
        {
            var revision = await FindRevisionAsync(db, id, revisionId, token);
            if (await TranscriptStatusAsync(db, revision.Id, token) is { Status: "completed" or JobStatus.Queued or JobStatus.Running })
                return new OperationTarget(RevisionId: revision.Id);
            AddTranscriptionJob(db, id, revision.Id, now);
            return new OperationTarget(RevisionId: revision.Id);
        }, async (db, target, token) => await TranscriptStatusAsync(db, target.RevisionId!.Value, token), ct);

    /// <summary>The words of a revision's transcript, read through the Core snapshot reader (hash verified).</summary>
    public async Task<NarrationTranscriptDetail> GetTranscriptAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var revision = await FindRevisionAsync(db, id, revisionId, ct);
        var row = await FindTranscriptAsync(db, revision.Id, ct);
        var words = await ReadWordsAsync(row, ct);
        return new NarrationTranscriptDetail(row.Id, revision.Id, row.SourceSha256, row.Language, row.Model,
            checked((int)Math.Round(row.DurationSeconds * 1000, MidpointRounding.AwayFromZero)), row.CreatedAt, words, Refused(row),
            await SpeechCheckAsync(row, words, ct));
    }

    private async Task<NarrationTranscriptWord[]> ReadWordsAsync(NarrationTranscript row, CancellationToken ct)
    {
        try { return await ReadWordsAsync(TranscriptSource(row), ct); }
        catch (TranscriptValidationException error)
        {
            throw Conflict("narration_transcript_unreadable", $"A transcrição registrada não pôde ser lida: {error.Message}");
        }
    }

    private static async Task<NarrationTranscriptWord[]> ReadWordsAsync(TranscriptRevisionSource source, CancellationToken ct) =>
        [.. (await new TranscriptSnapshotReader().ReadAsync(source, ct)).Words.Select(word =>
            new NarrationTranscriptWord(word.Index, word.Text, word.StartSeconds, word.EndSeconds, word.Probability))];

    /// <summary>Snapshot-reader source of a narration transcript (paths are stored relative to the data root).</summary>
    internal TranscriptRevisionSource TranscriptSource(NarrationTranscript row) =>
        TranscriptSourceFor(paths, row);

    internal static TranscriptRevisionSource TranscriptSourceFor(AppPaths paths, NarrationTranscript row) =>
        new(row.SchemaVersion, paths.SafeUnderRoot(Path.Combine(paths.Root, row.JsonPath)), row.DurationSeconds, row.WordCount,
            IsWordAnalysisCompatible: true, IncompatibilityReason: null, row.ContentHash);

    private TranscriptRevisionSource PassSource(string jsonPath, double durationSeconds, int wordCount, string contentHash) =>
        new(TranscriptSchema, paths.SafeUnderRoot(Path.Combine(paths.Root, jsonPath)), durationSeconds, wordCount,
            IsWordAnalysisCompatible: true, IncompatibilityReason: null, contentHash);

    /// <summary>Persists the transcription command of a freshly published (or requested) revision in the caller's transaction.</summary>
    private static void AddTranscriptionJob(AppDbContext db, Guid productionProjectId, Guid revisionId, DateTimeOffset now)
    {
        var job = Job.Create(JobKinds.NarrationTranscribe);
        job.CreatedAt = now;
        db.Jobs.Add(job);
        db.Set<NarrationTranscriptionWork>().Add(new NarrationTranscriptionWork
        {
            JobId = job.Id, ProductionProjectId = productionProjectId, NarrationRevisionId = revisionId,
        });
    }

    private static async Task<NarrationTranscriptStatus> TranscriptStatusAsync(AppDbContext db, Guid revisionId, CancellationToken ct)
    {
        var transcript = await db.Set<NarrationTranscript>().AsNoTracking().SingleOrDefaultAsync(row => row.NarrationRevisionId == revisionId, ct);
        var jobs = await db.Set<NarrationTranscriptionWork>().AsNoTracking().Include(row => row.Job)
            .Where(row => row.NarrationRevisionId == revisionId).ToListAsync(ct);
        var latest = jobs.OrderByDescending(row => row.Job.CreatedAt).ThenBy(row => row.JobId).FirstOrDefault();
        if (transcript is not null)
            return new NarrationTranscriptStatus("completed", transcript.Id, latest?.JobId, transcript.Language, transcript.Model,
                transcript.WordCount, null, HasSpeechCheck(transcript));
        return latest is null
            ? new NarrationTranscriptStatus("missing", null, null, null, null, null, null)
            : new NarrationTranscriptStatus(latest.Job.Status, null, latest.JobId, null, null, null, latest.Job.ErrorMessage);
    }

    private async Task<TranscriptionSetup?> ReadTranscriptionSetupAsync(AppDbContext db, Guid jobId, CancellationToken ct)
    {
        var work = await db.Set<NarrationTranscriptionWork>().AsNoTracking().Include(row => row.Job)
            .SingleOrDefaultAsync(row => row.JobId == jobId, ct)
            ?? throw new InvalidOperationException("Job de transcrição de narração sem comando persistido.");
        if (work.ResultTranscriptId is not null)
            return null;
        RequireRunningTranscription(work);
        var revision = await db.Set<NarrationRevision>().AsNoTracking().SingleAsync(row => row.Id == work.NarrationRevisionId, ct);
        var profile = ReadProfile(await FindProfileAsync(db, revision.ProductionProjectId, revision.ProfileId, ct));
        var existing = await db.Set<NarrationTranscript>().AsNoTracking().Where(row => row.NarrationRevisionId == revision.Id)
            .Select(row => (Guid?)row.Id).SingleOrDefaultAsync(ct);
        var script = SpokenParagraphs(await db.Set<NarrationSegment>().AsNoTracking().Where(row => row.NarrationRevisionId == revision.Id).ToListAsync(ct));
        return new TranscriptionSetup(work.ProductionProjectId, revision, profile.Language, script, existing);
    }

    /// <summary>
    /// Validates one Whisper output with the word rules of the media transcripts and reads it again with the Core snapshot reader,
    /// the one the animation context uses: what is accepted here is exactly what scenes and captions read.
    /// </summary>
    private async Task<WhisperPass> InspectPassAsync(TranscribedAudio source, WhisperSelection whisper, string relativeFolder,
        string json, string srt, CancellationToken ct)
    {
        var folder = paths.SafeUnderRoot(Path.Combine(paths.Root, relativeFolder));
        if (!string.Equals(Path.GetDirectoryName(Path.GetFullPath(json)), folder, StringComparison.OrdinalIgnoreCase)
            || !string.Equals(Path.GetDirectoryName(Path.GetFullPath(srt)), folder, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("A transcrição foi gravada fora da pasta da revisão.");
        var content = await File.ReadAllBytesAsync(json, ct);
        TranscriptDocument document;
        try
        {
            document = JsonSerializer.Deserialize<TranscriptDocument>(content, TranscriptJson)
                ?? throw new InvalidDataException("O JSON da transcrição da narração está vazio.");
        }
        catch (JsonException error)
        {
            throw new InvalidDataException("O JSON da transcrição da narração é inválido.", error);
        }
        if (document.Segments is null || !double.IsFinite(document.Duration))
            throw new InvalidDataException("O JSON da transcrição da narração não tem duração e segmentos válidos.");
        var duration = source.Frames / (double)source.SampleRate;
        if (Math.Abs(document.Duration - duration) > TranscriptDurationToleranceSeconds)
            throw new InvalidDataException(
                $"A transcrição dura {document.Duration:0.###} s, mas o WAV da narração dura {duration:0.###} s.");
        var words = document.Segments.SelectMany(segment => segment.Words ?? []).ToArray();
        // The words are the temporal authority of captions and scenes: a transcript without usable word times is refused.
        if (TranscriptRevisionService.GetWordAnalysisIncompatibility(document, words, duration) is { } reason)
            throw new InvalidDataException($"A transcrição da narração não pode ser usada por palavra: {reason}");
        var pass = new WhisperPass(whisper, document.Processing, Path.Combine(relativeFolder, Path.GetFileName(json)).Replace('\\', '/'),
            Path.Combine(relativeFolder, Path.GetFileName(srt)).Replace('\\', '/'), Convert.ToHexStringLower(SHA256.HashData(content)),
            document.Duration, words.Length);
        try
        {
            var snapshot = await new TranscriptSnapshotReader().ReadAsync(PassSource(pass.JsonPath, pass.DurationSeconds, pass.WordCount, pass.ContentHash), ct);
            return pass with { Words = snapshot.Words };
        }
        catch (TranscriptValidationException error)
        {
            throw new InvalidDataException($"A transcrição da narração é inválida: {error.Message}", error);
        }
    }

    /// <summary>Publishes <paramref name="transcript"/> (or attaches the existing one). Returns whether it was published.</summary>
    private Task<bool> PublishTranscriptAsync(Guid jobId, NarrationTranscript? transcript, CancellationToken ct) =>
        WithTransactionAsync(write: true, async (db, token) =>
        {
            var work = await db.Set<NarrationTranscriptionWork>().Include(row => row.Job).SingleAsync(row => row.JobId == jobId, token);
            if (work.ResultTranscriptId is not null)
                return false;
            RequireRunningTranscription(work);
            var existing = await db.Set<NarrationTranscript>().Where(row => row.NarrationRevisionId == work.NarrationRevisionId)
                .Select(row => (Guid?)row.Id).SingleOrDefaultAsync(token);
            var published = existing is null && transcript is not null;
            if (published)
                db.Set<NarrationTranscript>().Add(transcript!);
            work.ResultTranscriptId = existing ?? transcript?.Id
                ?? throw new InvalidOperationException("Nenhuma transcrição para registrar.");
            work.Job.Progress = 98;
            token.ThrowIfCancellationRequested();
            await db.SaveChangesAsync(token);
            return published;
        }, ct);

    /// <summary>
    /// Runs <paramref name="work"/> while this task writes its progress, inside <paramref name="part"/>, to the job. If the job stops being Running
    /// (cancelled elsewhere) the work is cancelled too, which kills the Whisper process tree.
    /// </summary>
    private async Task<T> RunWithProgressAsync<T>(Guid jobId, Func<Action<double>, CancellationToken, Task<T>> work, ProgressPart part, CancellationToken ct)
    {
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
        var reports = Channel.CreateBounded<int>(new BoundedChannelOptions(1)
        {
            SingleReader = true, FullMode = BoundedChannelFullMode.DropOldest,
        });
        var last = -1;
        var running = Task.Run(async () =>
        {
            try
            {
                return await work(percent =>
                {
                    var value = part.From + (int)Math.Round(Math.Clamp(percent, 0, 100) / 100 * (part.To - part.From));
                    if (Interlocked.Exchange(ref last, value) != value)
                        reports.Writer.TryWrite(value);
                }, linked.Token);
            }
            finally { reports.Writer.TryComplete(); }
        }, CancellationToken.None);
        try
        {
            await foreach (var value in reports.Reader.ReadAllAsync(linked.Token))
                await UpdateProgressAsync(jobId, value, linked.Token);
        }
        catch
        {
            await linked.CancelAsync();
            try { await running; }
            catch (Exception) { /* The progress failure is the cause; the transcription only stopped because of it. */ }
            throw;
        }
        return await running;
    }

    private static void RequireRunningTranscription(NarrationTranscriptionWork work)
    {
        if (work.Job.Status != JobStatus.Running || work.Job.Kind != JobKinds.NarrationTranscribe)
            throw new InvalidOperationException("Job de transcrição de narração fora da fila ativa.");
    }

    /// <summary>The WAV a transcript describes: a narration revision's master or a voice test's (project <see cref="Guid.Empty"/>).</summary>
    private sealed record TranscribedAudio(Guid ProductionProjectId, Guid Id, string Sha256, long Frames, int SampleRate);
    private sealed record TranscriptionSetup(Guid ProductionProjectId, NarrationRevision Revision, string Language, IReadOnlyList<SpokenParagraph> Script, Guid? Existing);
}
