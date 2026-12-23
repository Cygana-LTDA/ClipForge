using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

/// <summary>
/// Voice test (<c>clipforge.narration-test</c>, docs/index.html#narracao-teste): the official engine, post-processing and
/// queue over a few loose sentences, without a production. It is not a narration revision: it has its own table, folder
/// and job kinds, it is never approved, and its audio is never reused by a narration.
/// </summary>
internal static class NarrationTests
{
    public const string ContractName = "clipforge.narration-test";
    public const int CurrentVersion = 1;
    /// <summary>The mark carried by the document, the table and every list.</summary>
    public const string Kind = "test";
    // Enough for the 20 reserved sentences of a reference measurement, too little to narrate a video by accident.
    public const int MaxTexts = 30;
    public const int MaxTextLength = 600;
    public const int MaxTotalLength = 6000;
    public const int MaxPauseMilliseconds = 2000;
    public const int DefaultPauseMilliseconds = 500;
    public const int ListLimit = 50;

    /// <summary>
    /// Refuses an identifier that names a voice test wherever a piece asks for something reviewed (narration, timeline,
    /// render, publication). The tables already keep them apart; this gives the caller the reason instead of a
    /// generic "not found" or "stale".
    /// </summary>
    public static async Task RefuseAsync(AppDbContext db, Guid id, CancellationToken ct)
    {
        if (await db.Set<NarrationTest>().AsNoTracking().AnyAsync(row => row.Id == id, ct))
            throw new ProductionRequestException(StatusCodes.Status409Conflict, "narration_test_not_allowed",
                "Este áudio é um teste de voz e não entra em peça, render nem publicação. Gere a narração pela produção.");
    }
}

/// <summary>Persisted and returned command of a voice test.</summary>
public sealed record NarrationTestDocument(
    string Contract, int Version, string Kind, NarrationVoiceProfileDocument Profile, IReadOnlyList<string> Texts,
    int PauseAfterMilliseconds, bool Transcribe);

/// <summary>
/// The voice is always explicit: a test never falls back to the language's default, which can be a real person's clone.
/// </summary>
/// <param name="Transcribe">Also run the pipeline Whisper over the result (measurement). Listening does not need it.</param>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record CreateNarrationTestRequest(
    string? ModelId, string? Voice, string? Language, IReadOnlyList<string>? Texts, decimal Speed = 1m, int? Seed = null,
    string? Style = null, int PauseAfterMilliseconds = NarrationTests.DefaultPauseMilliseconds, bool Transcribe = false,
    ProductionActor? Actor = null);

public sealed record NarrationTestJob(
    Guid Id, string Kind, string Status, int Progress, string? ErrorMessage, DateTimeOffset CreatedAt, DateTimeOffset? CompletedAt);
public sealed record NarrationTestSegment(int Number, string Text, int PauseAfterMilliseconds, int DurationMilliseconds, string AudioSha256);
public sealed record NarrationTestAudio(
    int DurationMilliseconds, decimal LoudnessLufs, decimal TruePeakDb, string AudioSha256, IReadOnlyList<NarrationTestSegment> Segments);

/// <param name="Transcript"><c>TranscriptRevisionId</c> is always null: nothing can cite the words of a test.</param>
public sealed record NarrationTestDetail(
    Guid Id, int Number, DateTimeOffset CreatedAt, NarrationTestDocument Document, NarrationTestJob Job, NarrationTestAudio? Audio,
    NarrationTranscriptStatus Transcript, string RequestId, string? AgentRunId, string? Skill, string? SkillVersion);
public sealed record NarrationTestDeletion(Guid Id, bool Deleted);
public sealed record NarrationTestTranscript(
    Guid TestId, string Kind, string AudioSha256, string Language, string Model, int DurationMilliseconds,
    IReadOnlyList<NarrationTranscriptWord> Words);

public sealed partial class NarrationService
{
    public Task<NarrationTestDetail> CreateTestAsync(CreateNarrationTestRequest input, string key, CancellationToken ct)
    {
        ProductionProjectService.ValidateActor(input.Actor);
        if (!ProductionProjectService.IsIdentifier(key))
            throw BadRequest("invalid_idempotency_key", "Informe um Idempotency-Key válido de até 128 caracteres.");
        var language = NarrationEngines.NormalizeLanguage(input.Language);
        if (language is null || string.IsNullOrWhiteSpace(input.ModelId) || string.IsNullOrWhiteSpace(input.Voice)
            || input.Speed is < 0.7m or > 1.3m || input.PauseAfterMilliseconds is < 0 or > NarrationTests.MaxPauseMilliseconds)
            throw BadRequest("invalid_narration_test",
                "Informe modelId, voice e language (en-us, en-gb ou pt-br), velocidade de 0,7 a 1,3 e pausa de 0 a "
                + $"{NarrationTests.MaxPauseMilliseconds} ms. O teste não usa a voz padrão: a voz é sempre escolhida.");
        var texts = (input.Texts ?? []).Select(text => text?.ReplaceLineEndings("\n").Trim() ?? "").ToArray();
        if (texts.Length is 0 or > NarrationTests.MaxTexts || texts.Sum(text => text.Length) > NarrationTests.MaxTotalLength
            || texts.Any(text => text.Length is 0 or > NarrationTests.MaxTextLength || text.Any(ch => char.IsControl(ch) && ch != '\n')))
            throw BadRequest("invalid_narration_test_text",
                $"Informe de 1 a {NarrationTests.MaxTexts} falas de até {NarrationTests.MaxTextLength} caracteres, "
                + $"{NarrationTests.MaxTotalLength} no total.");
        ValidateEngineOptions(input.ModelId, input.Speed, input.Seed, input.Style);
        var fingerprint = Hash(new
        {
            version = 1, action = "create_narration_test",
            payload = new { input.ModelId, input.Voice, language, texts, input.Speed, input.Seed, input.Style, input.PauseAfterMilliseconds, input.Transcribe },
        });
        return WithTransactionAsync(write: true, async (db, token) =>
        {
            if (await Tests(db).SingleOrDefaultAsync(row => row.IdempotencyKey == key, token) is { } previous)
                return previous.Fingerprint == fingerprint ? TestDetail(previous)
                    : throw Conflict("idempotency_conflict", "O Idempotency-Key já foi usado para outro teste de voz.");
            var profile = await BuildProfileAsync(input.ModelId, input.Voice, language, input.Speed, input.Seed, input.Style, token);
            var job = Job.Create(JobKinds.NarrationTest);
            job.CreatedAt = timeProvider.GetUtcNow();
            var row = new NarrationTest
            {
                Id = Guid.NewGuid(), Number = (await db.Set<NarrationTest>().MaxAsync(item => (int?)item.Number, token) ?? 0) + 1,
                Kind = NarrationTests.Kind, JobId = job.Id, Job = job, CreatedAt = job.CreatedAt,
                DocumentJson = Serialize(new NarrationTestDocument(NarrationTests.ContractName, NarrationTests.CurrentVersion,
                    NarrationTests.Kind, profile, texts, input.PauseAfterMilliseconds, input.Transcribe)),
                IdempotencyKey = key, Fingerprint = fingerprint, RequestId = input.Actor?.RequestId ?? key,
                AgentRunId = input.Actor?.AgentRunId, Skill = input.Actor?.Skill, SkillVersion = input.Actor?.SkillVersion,
            };
            db.Set<NarrationTest>().Add(row);
            await db.SaveChangesAsync(token);
            return TestDetail(row);
        }, ct);
    }

    /// <summary>The latest tests, newest first. Narration states of productions never list them.</summary>
    public async Task<IReadOnlyList<NarrationTestDetail>> ListTestsAsync(CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return (await Tests(db).OrderByDescending(row => row.Number).Take(NarrationTests.ListLimit).ToListAsync(ct))
            .Select(TestDetail).ToArray();
    }

    public async Task<NarrationTestDetail> GetTestAsync(Guid testId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return TestDetail(await FindTestAsync(db, testId, ct));
    }

    /// <param name="number">A sentence of the test, or null for the whole audio.</param>
    public async Task<NarrationAudioFile> GetTestAudioAsync(Guid testId, int? number, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var audio = TestDetail(await FindTestAsync(db, testId, ct)).Audio;
        var checksum = number is null ? audio?.AudioSha256 : audio?.Segments.SingleOrDefault(segment => segment.Number == number)?.AudioSha256;
        var path = TestFile(testId, number is { } value ? SegmentFile(value) : MasterFile);
        return checksum is not null && File.Exists(path) ? new NarrationAudioFile(path, checksum)
            : throw NotFound("narration_test_audio_not_found", "Este teste de voz não tem esse áudio.");
    }

    public async Task<NarrationTestTranscript> GetTestTranscriptAsync(Guid testId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var test = await FindTestAsync(db, testId, ct);
        if (test.TranscriptJson is null)
            throw NotFound("narration_transcript_not_found", "Este teste de voz não tem transcrição.");
        var row = Read<NarrationTranscript>(test.TranscriptJson);
        var words = await ReadWordsAsync(row, ct);
        return new NarrationTestTranscript(test.Id, test.Kind, row.SourceSha256, row.Language, row.Model,
            checked((int)Math.Round(row.DurationSeconds * 1000, MidpointRounding.AwayFromZero)), words);
    }

    /// <summary>
    /// Deletes one test: its row, its two jobs and its folder. Nothing else can point at a test, and its folder never holds a
    /// narration (docs/index.html#narracao-teste).
    /// </summary>
    public async Task<NarrationTestDeletion> DeleteTestAsync(Guid testId, CancellationToken ct)
    {
        var folder = OwnTestFolder(testId);
        // The folder leaves its place in one step before the row goes: a file still open (someone is listening) refuses the
        // move and nothing is lost, and a commit that fails puts it back.
        var discarded = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "work", $"deleted-test-{testId:N}-{Guid.NewGuid():N}"));
        var moved = false;
        try
        {
            await WithTransactionAsync(write: true, async (db, token) =>
            {
                var row = await db.Set<NarrationTest>().Include(item => item.Job).Include(item => item.TranscriptionJob)
                    .SingleOrDefaultAsync(item => item.Id == testId, token)
                    ?? throw NotFound("narration_test_not_found", "Teste de voz não encontrado.");
                if (IsActive(row.Job) || row.TranscriptionJob is { } pass && IsActive(pass))
                    throw Conflict("narration_test_in_progress", "Este teste ainda está na fila ou gerando. Cancele-o antes de apagar.");
                if (Directory.Exists(folder))
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(discarded)!);
                    try { Directory.Move(folder, discarded); }
                    catch (Exception error) when (error is IOException or UnauthorizedAccessException)
                    {
                        throw Conflict("narration_test_in_use", "Um áudio deste teste está aberto. Pare de ouvir e apague de novo.");
                    }
                    moved = true;
                }
                db.Remove(row);
                db.Remove(row.Job);
                if (row.TranscriptionJob is not null)
                    db.Remove(row.TranscriptionJob);
                await db.SaveChangesAsync(token);
                return true;
            }, ct);
        }
        catch when (moved)
        {
            Directory.Move(discarded, folder);
            throw;
        }
        if (moved)
        {
            // Already out of every list; what a locked file keeps here is only disk space.
            try { Directory.Delete(discarded, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        return new NarrationTestDeletion(testId, true);

        static bool IsActive(Job job) => job.Status is JobStatus.Queued or JobStatus.Running;
    }

    /// <summary>The folder of a test, checked before it is deleted: exactly tests/&lt;id&gt; under the data root, and no link on the way.</summary>
    private string OwnTestFolder(Guid id)
    {
        var folder = TestFolder(id);
        var tests = Path.GetFullPath(Path.Combine(paths.Root, "production", "narration", "tests"));
        if (id == Guid.Empty || !string.Equals(Path.GetDirectoryName(folder), tests, StringComparison.OrdinalIgnoreCase)
            || IsLink(tests) || IsLink(folder))
            throw new InvalidOperationException("A pasta deste teste de voz não está onde deveria; nada foi apagado.");
        return folder;

        static bool IsLink(string path) => Directory.Exists(path) && File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint);
    }

    /// <summary>Same synthesis and assembly as a narration job. The files appear in the test's folder only when complete.</summary>
    public async Task ProcessTestJobAsync(Guid jobId, CancellationToken ct)
    {
        NarrationTest test;
        await using (var db = await dbFactory.CreateDbContextAsync(ct))
            test = await Tests(db).SingleOrDefaultAsync(row => row.JobId == jobId, ct)
                ?? throw new InvalidOperationException("Job de teste de voz sem comando persistido.");
        if (test.ResultJson is not null)
            return;
        RequireRunningTest(test.Job, JobKinds.NarrationTest);
        var document = Read<NarrationTestDocument>(test.DocumentJson);
        var profile = document.Profile;
        await EnsureInstalledAsync(profile, ct);
        var workspace = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "work", $"{jobId:N}-{Guid.NewGuid():N}"));
        var ready = Path.Combine(workspace, "ready");
        Directory.CreateDirectory(ready);
        try
        {
            var items = document.Texts.Select((text, index) =>
                new NarrationRenderItem(text, Path.Combine(workspace, SegmentFile(index + 1)), profile.Seed)).ToArray();
            var measurements = await RenderPendingAsync(jobId, profile, items, count => 5 + 85 * count / items.Length, ct);
            if (measurements.Count != items.Length)
                throw new InvalidDataException("O worker não devolveu uma medição por trecho.");
            var segments = new NarrationTestSegment[items.Length];
            var frames = 0L;
            for (var i = 0; i < items.Length; i++)
            {
                var audio = await StageAudioAsync(items[i].OutputPath, measurements[i], ct);
                var pause = i < items.Length - 1 ? document.PauseAfterMilliseconds : 0;
                segments[i] = new(i + 1, items[i].Text, pause, Duration(measurements[i].Frames, SampleRate), audio.Hash);
                frames += measurements[i].Frames + pause * (SampleRate / 1000L);
            }
            var combined = Path.Combine(workspace, MasterFile);
            var finishing = profile.Seed is { } seed && NarrationEngines.IsGpu(profile.ModelId) ? new NarrationFinishing(seed) : null;
            var master = await worker.AssembleAsync(items.Zip(segments, (item, segment) =>
                new NarrationAssemblyPart(item.OutputPath, segment.PauseAfterMilliseconds)).ToArray(), finishing, combined, ct);
            var (loudness, peak) = RequireValidMaster(master, frames);
            var masterHash = (await StageAudioAsync(combined, master, ct)).Hash;
            foreach (var file in items.Select(item => item.OutputPath).Append(combined))
                File.Move(file, Path.Combine(ready, Path.GetFileName(file)));
            var result = new NarrationTestAudio(Duration(master.Frames, SampleRate), loudness, peak, masterHash, segments);

            await WithTransactionAsync(write: true, async (db, token) =>
            {
                var row = await db.Set<NarrationTest>().Include(item => item.Job).SingleAsync(item => item.JobId == jobId, token);
                if (row.ResultJson is not null)
                    return false;
                RequireRunningTest(row.Job, JobKinds.NarrationTest);
                var folder = TestFolder(row.Id);
                // Without a committed result, a folder here is the leftover of an attempt that died before the commit.
                if (Directory.Exists(folder))
                    Directory.Delete(folder, recursive: true);
                Directory.CreateDirectory(Path.GetDirectoryName(folder)!);
                Directory.Move(ready, folder);
                row.ResultJson = Serialize(result);
                row.Job.Progress = 98;
                if (document.Transcribe)
                {
                    var transcription = Job.Create(JobKinds.NarrationTestTranscribe);
                    transcription.CreatedAt = timeProvider.GetUtcNow();
                    db.Jobs.Add(transcription);
                    row.TranscriptionJobId = transcription.Id;
                }
                token.ThrowIfCancellationRequested();
                await db.SaveChangesAsync(token);
                return true;
            }, ct);
        }
        finally
        {
            try { Directory.Delete(workspace, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    /// <summary>The Whisper pass of a test, with the validation of a narration transcript. Its words measure, never time a scene.</summary>
    public async Task ProcessTestTranscriptionJobAsync(Guid jobId, CancellationToken ct)
    {
        NarrationTest test;
        await using (var db = await dbFactory.CreateDbContextAsync(ct))
            test = await Tests(db).SingleOrDefaultAsync(row => row.TranscriptionJobId == jobId, ct)
                ?? throw new InvalidOperationException("Job de transcrição de teste sem comando persistido.");
        if (test.TranscriptJson is not null)
            return;
        RequireRunningTest(test.TranscriptionJob!, JobKinds.NarrationTestTranscribe);
        var engine = transcriber ?? throw new InvalidOperationException("A transcrição de narração não está configurada nesta API.");
        var audio = Read<NarrationTestAudio>(test.ResultJson!);
        var master = TestFile(test.Id, MasterFile);
        if (!File.Exists(master) || await FileHashAsync(master, ct) != audio.AudioSha256)
            throw new InvalidDataException("O WAV do teste não está disponível ou não corresponde ao hash registrado.");
        var whisper = engine.Select(Read<NarrationTestDocument>(test.DocumentJson).Profile.Language);
        var relative = Path.Combine("production", "narration", "tests", test.Id.ToString("N"), "transcript");
        var folder = paths.SafeUnderRoot(Path.Combine(paths.Root, relative));
        // Leftover of an attempt that died before its commit.
        if (Directory.Exists(folder))
            Directory.Delete(folder, recursive: true);
        var published = false;
        try
        {
            var (json, srt) = await RunWithProgressAsync(jobId,
                (report, token) => engine.TranscribeAsync(master, folder, whisper, report, token), ct);
            // Validated as a narration transcript but stored inside the test: it never reaches NarrationTranscripts, the
            // table the animation context reads.
            var transcript = await InspectTranscriptAsync(
                new(Guid.Empty, test.Id, audio.AudioSha256, ReadWavFrames(master), SampleRate), Guid.NewGuid(), whisper, relative, json, srt, ct);
            published = await WithTransactionAsync(write: true, async (db, token) =>
            {
                var row = await db.Set<NarrationTest>().Include(item => item.TranscriptionJob)
                    .SingleAsync(item => item.TranscriptionJobId == jobId, token);
                RequireRunningTest(row.TranscriptionJob!, JobKinds.NarrationTestTranscribe);
                row.TranscriptJson = Serialize(transcript);
                row.TranscriptionJob!.Progress = 98;
                token.ThrowIfCancellationRequested();
                await db.SaveChangesAsync(token);
                return true;
            }, ct);
        }
        finally
        {
            if (!published && Directory.Exists(folder))
            {
                try { Directory.Delete(folder, recursive: true); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }

    /// <summary>The queued Whisper pass a finished test job left behind, if it asked for one.</summary>
    public async Task<Guid?> QueuedTestTranscriptionJobAsync(Guid testJobId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        return await db.Set<NarrationTest>().AsNoTracking()
            .Where(row => row.JobId == testJobId && row.TranscriptionJob!.Status == JobStatus.Queued)
            .Select(row => row.TranscriptionJobId).SingleOrDefaultAsync(ct);
    }

    private const string MasterFile = "master.wav";
    private static string SegmentFile(int number) => $"segment-{number:00}.wav";
    private string TestFolder(Guid id) => paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "tests", id.ToString("N")));
    private string TestFile(Guid id, string name) => Path.Combine(TestFolder(id), name);

    private static IQueryable<NarrationTest> Tests(AppDbContext db) =>
        db.Set<NarrationTest>().AsNoTracking().Include(row => row.Job).Include(row => row.TranscriptionJob);

    private static async Task<NarrationTest> FindTestAsync(AppDbContext db, Guid id, CancellationToken ct) =>
        await Tests(db).SingleOrDefaultAsync(row => row.Id == id, ct)
            ?? throw NotFound("narration_test_not_found", "Teste de voz não encontrado.");

    private static NarrationTestDetail TestDetail(NarrationTest test)
    {
        var job = test.Job;
        var pass = test.TranscriptionJob;
        var transcript = test.TranscriptJson is { } json ? Read<NarrationTranscript>(json) : null;
        return new NarrationTestDetail(test.Id, test.Number, test.CreatedAt, Read<NarrationTestDocument>(test.DocumentJson),
            new NarrationTestJob(job.Id, job.Kind, job.Status, job.Progress, job.ErrorMessage, job.CreatedAt, job.CompletedAt),
            test.ResultJson is { } result ? Read<NarrationTestAudio>(result) : null,
            transcript is not null
                ? new NarrationTranscriptStatus("completed", null, pass?.Id, transcript.Language, transcript.Model, transcript.WordCount, null)
                : new NarrationTranscriptStatus(pass?.Status ?? "missing", null, pass?.Id, null, null, null, pass?.ErrorMessage),
            test.RequestId, test.AgentRunId, test.Skill, test.SkillVersion);
    }

    private static void RequireRunningTest(Job job, string kind)
    {
        if (job.Status != JobStatus.Running || job.Kind != kind)
            throw new InvalidOperationException("Job de teste de voz fora da fila ativa.");
    }

    private static T Read<T>(string json) => JsonSerializer.Deserialize<T>(json, ProductionJson.Options)
        ?? throw new InvalidOperationException("Documento de teste de voz inválido no banco.");
}
