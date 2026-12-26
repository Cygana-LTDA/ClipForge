using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scheduling;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>
/// What the kind of a job does not say about its turn of the machine (docs/index.html#agendador-regras). It only orders the
/// queue, picks the row of <c>job-resources.json</c> and corrects its memory: a request that cannot be read keeps the careful values, and the job
/// itself says what is wrong with it.
/// </summary>
/// <param name="EstimateS">Seconds it should take; null uses the median of the last runs of the row, which jobs of very
/// different lengths share.</param>
/// <param name="Preview">Something short the user waits for on the screen: it goes first.</param>
/// <param name="CpuVoice">A narration by Kokoro, on the CPU: the row of the GPU voices asks for 9.7 GB and the card.</param>
/// <param name="RamMiB">Memory of this job, calculated from what was asked, before what the last ones really took corrects it
/// (<see cref="JobMemory"/>); null keeps the one of the row.</param>
/// <param name="CpuPercent">Of the machine, for a job that takes much more than the others of its kind; null keeps the one of the row.</param>
/// <param name="MemoryLabel">Which of the jobs of its kind it learns from, when they take different memory.</param>
internal sealed record JobTurn(double? EstimateS = null, bool Preview = false, bool CpuVoice = false, double? RamMiB = null,
    string? MemoryLabel = null, double? CpuPercent = null)
{
    internal static async Task<JobTurn> ReadAsync(AppDbContext db, Job job, AnimationRendering? animation, IConfiguration? configuration,
        CancellationToken ct)
    {
        switch (job.Kind)
        {
            case JobKinds.SequenceReview:
                return await SequenceReviewEstimate.ReadAsync(db, job.Id, ct) is { } review ?
                    new(review.Seconds, review.Preview, RamMiB: review.RamMiB, MemoryLabel: $"sequence-{review.Mode}",
                        CpuPercent: review.Mode == SequenceMaskReview.PersonMode ? SequenceReviewMemory.PersonCpuPercent : null) : new();
            case JobKinds.AnimationRender when animation is not null:
                return new(await animation.RenderEstimateAsync(job.Id, ct));
            case JobKinds.Narrate:
                return Voice(Of<NarrationVoiceProfileDocument>(await db.Set<NarrationWork>().AsNoTracking()
                    .Where(work => work.JobId == job.Id)
                    .Join(db.Set<NarrationProfile>(), work => work.ProfileId, profile => profile.Id, (_, profile) => profile.DocumentJson)
                    .SingleOrDefaultAsync(ct), profile => profile));
            case JobKinds.NarrationTest:
                return Voice(Of<NarrationTestDocument>(await db.Set<NarrationTest>().AsNoTracking()
                    .Where(test => test.JobId == job.Id).Select(test => test.DocumentJson).SingleOrDefaultAsync(ct), test => test.Profile));
            case JobKinds.Transcribe when configuration is not null:
                return new(MemoryLabel: TranscriptService.DefaultWhisperFrom(configuration).Model);
            case JobKinds.NarrationTranscribe when configuration is not null:
                return Whisper(configuration, Of<NarrationVoiceProfileDocument>(await db.Set<NarrationTranscriptionWork>().AsNoTracking()
                    .Where(work => work.JobId == job.Id)
                    .Join(db.Set<NarrationRevision>(), work => work.NarrationRevisionId, revision => revision.Id, (_, revision) => revision.ProfileId)
                    .Join(db.Set<NarrationProfile>(), id => id, profile => profile.Id, (_, profile) => profile.DocumentJson)
                    .SingleOrDefaultAsync(ct), profile => profile));
            case JobKinds.NarrationTestTranscribe when configuration is not null:
                return Whisper(configuration, Of<NarrationTestDocument>(await db.Set<NarrationTest>().AsNoTracking()
                    .Where(test => test.TranscriptionJobId == job.Id).Select(test => test.DocumentJson).SingleOrDefaultAsync(ct), test => test.Profile));
            default:
                return new();
        }
    }

    /// <summary>The Whisper models take different memory, so each learns by itself: a configuration that goes
    /// back to a larger one must not find the reservation of the smaller.</summary>
    private static JobTurn Whisper(IConfiguration configuration, NarrationVoiceProfileDocument? profile)
    {
        if (profile?.Language is not { } language) return new();
        try { return new(MemoryLabel: WhisperNarrationTranscriber.SelectFor(configuration, language).Model); }
        catch (InvalidOperationException) { return new(); }            // a model that cannot be used: the job says so
    }

    /// <summary>The voices of the card share a row and one takes twice the memory of the other, so each model learns by itself.</summary>
    private static JobTurn Voice(NarrationVoiceProfileDocument? profile) => new(CpuVoice: profile?.ModelId == NarrationEngines.KokoroModelId,
        MemoryLabel: profile?.ModelId is { } modelId && NarrationEngines.IsGpu(modelId) ? modelId : null);

    private static NarrationVoiceProfileDocument? Of<T>(string? json, Func<T, NarrationVoiceProfileDocument> profile) where T : class
    {
        try
        {
            return json is not null && JsonSerializer.Deserialize<T>(json, ProductionJson.Options) is { } document ? profile(document) : null;
        }
        catch (JsonException) { return null; }
    }
}
