using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services.NarrationVoices;
using ClipForge.Api.Services.Production;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

/// <summary>The jobs of the narration in the queue: the voice and the Whisper pass over it, of a production and of a voice test.</summary>
internal static class NarrationJobs
{
    // One worker for the four: the Whisper pass queued by a narration job starts only after that job (and its TTS process) finished.
    private static readonly JobLane Lane = new("narrations");
    // The gate counts them all as speech, so they never run beside each other or beside a media transcription. The voice asks for the
    // graphics card, unless it is known to run on the CPU (Voice).
    private static readonly JobDemand VoiceDemand = new(JobWeight.Speech, "narration-gpu");
    private static readonly JobDemand WhisperDemand = new(JobWeight.Speech, "whisper-api");

    internal static JobDefinition Narrate(NarrationService narration) => new(JobKinds.Narrate, Lane, (_, job, ct) => narration.ProcessJobAsync(job.Id, ct))
    {
        Demand = VoiceDemand,
        TurnAsync = async (db, job, ct) => Voice(Of<NarrationVoiceProfileDocument>(await db.Set<NarrationWork>().AsNoTracking()
            .Where(work => work.JobId == job.Id)
            .Join(db.Set<NarrationProfile>(), work => work.ProfileId, profile => profile.Id, (_, profile) => profile.DocumentJson)
            .SingleOrDefaultAsync(ct), profile => profile), await NarrationService.TextsToSpeakAsync(db, job.Id, ct)),
        // Saved with the published revision.
        FollowUpsAsync = narration.QueuedTranscriptionJobsAsync,
        ProjectsAsync = async (db, jobs, ct) =>
        {
            var ids = jobs.Select(job => job.Id).ToArray();
            return await ProductionJobProjects.NameAsync(db, await db.Set<NarrationWork>().AsNoTracking().Where(work => ids.Contains(work.JobId))
                .ToDictionaryAsync(work => work.JobId, work => work.ProductionProjectId, ct), ct);
        },
    };

    internal static JobDefinition Transcribe(NarrationService narration, IConfiguration configuration) =>
        new(JobKinds.NarrationTranscribe, Lane, (_, job, ct) => narration.ProcessTranscriptionJobAsync(job.Id, ct))
        {
            Demand = WhisperDemand,
            TurnAsync = async (db, job, ct) => Whisper(configuration, Of<NarrationVoiceProfileDocument>(await db.Set<NarrationTranscriptionWork>().AsNoTracking()
                .Where(work => work.JobId == job.Id)
                .Join(db.Set<NarrationRevision>(), work => work.NarrationRevisionId, revision => revision.Id, (_, revision) => revision.ProfileId)
                .Join(db.Set<NarrationProfile>(), id => id, profile => profile.Id, (_, profile) => profile.DocumentJson)
                .SingleOrDefaultAsync(ct), profile => profile)),
            ProjectsAsync = async (db, jobs, ct) =>
            {
                var ids = jobs.Select(job => job.Id).ToArray();
                return await ProductionJobProjects.NameAsync(db, await db.Set<NarrationTranscriptionWork>().AsNoTracking().Where(work => ids.Contains(work.JobId))
                    .ToDictionaryAsync(work => work.JobId, work => work.ProductionProjectId, ct), ct);
            },
        };

    internal static JobDefinition Test(NarrationService narration) => new(JobKinds.NarrationTest, Lane, (_, job, ct) => narration.ProcessTestJobAsync(job.Id, ct))
    {
        Demand = VoiceDemand,
        TurnAsync = async (db, job, ct) =>
        {
            var json = await db.Set<NarrationTest>().AsNoTracking().Where(test => test.JobId == job.Id).Select(test => test.DocumentJson).SingleOrDefaultAsync(ct);
            return Voice(Of<NarrationTestDocument>(json, test => test.Profile), Read<NarrationTestDocument>(json)?.Texts);
        },
        FollowUpsAsync = async (id, ct) => await narration.QueuedTestTranscriptionJobAsync(id, ct) is { } pass ? [pass] : [],
        // A voice test is of no production, and so is its transcription below.
        ProjectsAsync = JobProjects.None,
    };

    internal static JobDefinition TestTranscribe(NarrationService narration, IConfiguration configuration) =>
        new(JobKinds.NarrationTestTranscribe, Lane, (_, job, ct) => narration.ProcessTestTranscriptionJobAsync(job.Id, ct))
        {
            Demand = WhisperDemand,
            TurnAsync = async (db, job, ct) => Whisper(configuration, Of<NarrationTestDocument>(await db.Set<NarrationTest>().AsNoTracking()
                .Where(test => test.TranscriptionJobId == job.Id).Select(test => test.DocumentJson).SingleOrDefaultAsync(ct), test => test.Profile)),
            ProjectsAsync = JobProjects.None,
        };

    /// <summary>The Whisper models take different memory, so each learns by itself: a configuration that goes
    /// back to a larger one must not find the reservation of the smaller.</summary>
    private static JobTurn Whisper(IConfiguration configuration, NarrationVoiceProfileDocument? profile)
    {
        if (profile?.Language is not { } language) return new();
        try
        {
            var model = WhisperNarrationTranscriber.SelectFor(configuration, language).Model;
            return new(RamMiB: WhisperSelection.RamMiB(model), MemoryLabel: model);
        }
        catch (InvalidOperationException) { return new(); }            // a model that cannot be used: the job says so
    }

    /// <summary>A voice by Kokoro runs on the CPU, and the row of the GPU voices asks for 9.7 GB and the card. The voices of the card share a row and
    /// one takes twice the memory of the other, so each model learns by itself.</summary>
    private static JobTurn Voice(NarrationVoiceProfileDocument? profile, IReadOnlyCollection<string>? texts) => new(
        EstimateS: NarrationEstimate.Seconds(profile?.ModelId, texts),
        MachineRow: profile?.ModelId == NarrationEngines.KokoroModelId ? "narration-kokoro" : null,
        MemoryLabel: profile?.ModelId is { } modelId && NarrationEngines.IsGpu(modelId) ? modelId : null);

    private static NarrationVoiceProfileDocument? Of<T>(string? json, Func<T, NarrationVoiceProfileDocument> profile) where T : class =>
        Read<T>(json) is { } document ? profile(document) : null;

    private static T? Read<T>(string? json) where T : class
    {
        try { return json is null ? null : JsonSerializer.Deserialize<T>(json, ProductionJson.Options); }
        catch (JsonException) { return null; }
    }
}
