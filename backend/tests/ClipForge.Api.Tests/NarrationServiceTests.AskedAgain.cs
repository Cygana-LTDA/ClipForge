using ClipForge.Api.Models;
using ClipForge.Api.Services.Narration;

namespace ClipForge.Api.Tests;

public sealed partial class NarrationServiceTests
{
    private static string NewKey() => Guid.NewGuid().ToString();

    [Theory, AsksAgain(JobKinds.NarrationTest)]
    public async Task A_voice_test_that_was_given_up_can_be_asked_again(string kind)
    {
        using var store = new Sandbox();
        var service = store.OpenNarration();
        await JobTestSupport.AskAgainAsync(kind, store.Factory, async () => (await service.CreateTestAsync(new("kokoro", "am_michael", "en-us", ["One line."]), NewKey(), Ct)).Job.Id);
    }

    /// <summary>One production for both: making it takes longer than what is asked here.</summary>
    [Theory, AsksAgain(JobKinds.Narrate, JobKinds.NarrationTranscribe, Together = true)]
    public async Task A_narration_and_its_transcription_that_were_given_up_can_be_asked_again(string[] kinds)
    {
        using var store = new Sandbox();
        var service = store.OpenNarration();
        var script = await store.SeedAsync(approve: true);
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1m), NewKey(), Ct);
        async Task<Guid> SpeakAsync() => (await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, null), NewKey(), Ct)).Id;
        // The screen offers what the request accepts, also while the one that was given up stops.
        await JobTestSupport.AskAgainAsync(kinds[0], store.Factory, async () =>
        {
            Assert.True((await service.GetAsync(script.ProjectId, Ct)).Capabilities.CanGenerate);
            return await SpeakAsync();
        });

        await store.ProcessAsync(await SpeakAsync());
        var revision = (await service.GetAsync(script.ProjectId, Ct)).CurrentRevision!.Id;
        // The first is the one that the narration asked for: asking gets that same job.
        await JobTestSupport.AskAgainAsync(kinds[1], store.Factory, async () => (await service.RequestTranscriptionAsync(script.ProjectId, revision, new(), NewKey(), Ct)).JobId!.Value);
    }
}
