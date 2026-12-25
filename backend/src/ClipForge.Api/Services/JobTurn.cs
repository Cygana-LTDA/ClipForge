using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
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
/// <param name="RamMiB">Memory of this job, when what was asked tells it; null keeps the one of the row.</param>
internal sealed record JobTurn(double? EstimateS = null, bool Preview = false, bool CpuVoice = false, double? RamMiB = null)
{
    internal static async Task<JobTurn> ReadAsync(AppDbContext db, Job job, AnimationRendering? animation, CancellationToken ct)
    {
        switch (job.Kind)
        {
            case JobKinds.SequenceReview:
                return await SequenceReviewEstimate.ReadAsync(db, job.Id, ct) is { } review ?
                    new(review.Seconds, review.Preview, RamMiB: review.RamMiB) : new();
            case JobKinds.AnimationRender when animation is not null:
                return new(await animation.RenderEstimateAsync(job.Id, ct));
            case JobKinds.Narrate:
                return new(CpuVoice: IsCpuVoice<NarrationVoiceProfileDocument>(await db.Set<NarrationWork>().AsNoTracking()
                    .Where(work => work.JobId == job.Id)
                    .Join(db.Set<NarrationProfile>(), work => work.ProfileId, profile => profile.Id, (_, profile) => profile.DocumentJson)
                    .SingleOrDefaultAsync(ct), profile => profile));
            case JobKinds.NarrationTest:
                return new(CpuVoice: IsCpuVoice<NarrationTestDocument>(await db.Set<NarrationTest>().AsNoTracking()
                    .Where(test => test.JobId == job.Id).Select(test => test.DocumentJson).SingleOrDefaultAsync(ct), test => test.Profile));
            default:
                return new();
        }
    }

    private static bool IsCpuVoice<T>(string? json, Func<T, NarrationVoiceProfileDocument> profile) where T : class
    {
        try
        {
            return json is not null && JsonSerializer.Deserialize<T>(json, ProductionJson.Options) is { } document &&
                profile(document)?.ModelId == NarrationEngines.KokoroModelId;
        }
        catch (JsonException) { return false; }
    }
}
