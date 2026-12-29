using System.IO;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.NarrationVoices;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed partial class NarrationServiceTests(MigratedDatabase migrated) : IClassFixture<MigratedDatabase>
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly ProductionActor Agent = new("request-1", "run-1", "clipforge-narration-producer", "1.0.0");
    private static readonly ReviewNarrationRequest Approval = new("approved", true);

    [Fact]
    public async Task Generates_and_reuses_exact_segments_with_human_review_preserved_after_selective_regeneration()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1m, Actor: Agent), "profile", Ct);
        Assert.Equal(profile, await store.OpenNarration().CreateProfileAsync(script.ProjectId,
            new(script.Id, "kokoro", "am_michael", 1m), "profile", Ct));
        var firstInput = new EnqueueNarrationRequest(script.Id, profile.Id, null, Actor: Agent);
        var preview = await service.PreviewJobAsync(script.ProjectId, firstInput, Ct);
        Assert.Equal(4, preview.EstimatedRenderCount);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Jobs);
        var first = await service.EnqueueAsync(script.ProjectId, firstInput, "generate", Ct);
        var active = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.EnqueueAsync(script.ProjectId, firstInput, "another-job", Ct));
        Assert.Equal("narration_generation_in_progress", active.Code);
        Assert.Equal(first.Id, (await store.OpenNarration().EnqueueAsync(script.ProjectId, firstInput, "generate", Ct)).Id);
        await store.ProcessAsync(first.Id);
        var original = Assert.IsType<NarrationRevisionDetail>((await service.GetAsync(script.ProjectId, Ct)).CurrentRevision);
        Assert.Equal(4, store.Worker.RenderCount);
        // Kokoro regression: no seed, style or finishing, and the segment hash keeps the pre-F4 profile JSON shape, so
        // audio rendered before F4 stays reusable.
        Assert.Null(profile.Document.Seed);
        Assert.Null(profile.Document.Style);
        Assert.All(store.Worker.Finishings, Assert.Null);
        Assert.All(store.Worker.Seeds, Assert.Null);
        var legacyProfile = new
        {
            modelId = profile.Document.ModelId, modelVersion = profile.Document.ModelVersion, modelSha256 = profile.Document.ModelSha256,
            voicesSha256 = profile.Document.VoicesSha256, voice = profile.Document.Voice, speed = profile.Document.Speed,
            language = profile.Document.Language,
        };
        Assert.Equal(ProductionArtifactStore.GetHash(System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(
                new { synthesisVersion = 1, profile = legacyProfile, text = store.Worker.SpokenTexts[0] }, ProductionJson.Options)),
            original.Segments[0].InputSha256);
        Assert.Contains("Ay Bee Cee", store.Worker.SpokenTexts[0]);
        Assert.Equal(-16m, original.LoudnessLufs);
        Assert.Equal(-2m, original.TruePeakDb);
        Assert.Null(original.Review);
        var needSegments = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(script.ProjectId, original.Id, null, Approval, "review-too-early", Ct));
        Assert.Equal("narration_segments_pending", needSegments.Code);
        var target = original.Segments[0];
        await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(script.ProjectId, original.Id, target.Id, Approval with { Actor = Agent }, "agent-approve", Ct));
        var missingConfirmation = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(script.ProjectId, original.Id, target.Id, Approval with { Confirmed = false }, "no-confirm", Ct));
        Assert.Equal("confirmation_required", missingConfirmation.Code);

        foreach (var segment in original.Segments)
            await service.ReviewAsync(script.ProjectId, original.Id, segment.Id, Approval, $"review-{segment.Id:N}", Ct);
        var approved = await service.ReviewAsync(script.ProjectId, original.Id, null, Approval, "approve-original", Ct);
        Assert.Equal(original.Id, approved.EffectiveApprovedRevisionId);

        var regenerate = new EnqueueNarrationRequest(script.Id, profile.Id, original.Id, [target.ParagraphId]);
        var estimate = await service.PreviewJobAsync(script.ProjectId, regenerate, Ct);
        Assert.Equal(3, estimate.EstimatedReusedCount);
        Assert.Equal(1, estimate.EstimatedRenderCount);
        var next = await service.EnqueueAsync(script.ProjectId, regenerate, "regenerate", Ct);
        await store.ProcessAsync(next.Id);
        var state = await store.OpenNarration().GetAsync(script.ProjectId, Ct);
        var latest = Assert.IsType<NarrationRevisionDetail>(state.CurrentRevision);
        Assert.Equal(5, store.Worker.RenderCount);
        Assert.Equal(original.Id, state.ApprovedRevisionId);
        Assert.Null(state.EffectiveApprovedRevisionId);
        Assert.Null(latest.Segments[0].Review);
        Assert.NotEqual(target.AudioSha256, latest.Segments[0].AudioSha256);
        Assert.Equal(target.InputSha256, latest.Segments[0].InputSha256);
        foreach (var (prior, current) in original.Segments.Skip(1).Zip(latest.Segments.Skip(1)))
        {
            Assert.True(current.Reused);
            Assert.Equal(prior.AudioSha256, current.AudioSha256);
            Assert.Equal(prior.Id, current.Review?.InheritedFromSegmentId);
            Assert.Equal("approved", current.Review?.Decision);
        }
        var master = await service.GetAudioAsync(script.ProjectId, original.Id, null, Ct);
        Assert.True(File.Exists(master.Path));
        Assert.Equal(original.AudioSha256, master.Sha256);
        Assert.Equal(latest.Id, state.Jobs.Single(job => job.Id == next.Id).ResultRevisionId);
        Assert.Equal("enqueue_narration", state.Audit.Last().Action);
        Assert.Equal("approved", (await service.GetRevisionAsync(script.ProjectId, original.Id, Ct)).Review?.Decision);
    }

    [Fact]
    public async Task Invalid_output_cancelled_and_stale_jobs_never_publish_partial_audio_or_revision()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: false);
        var service = store.OpenNarration();
        var profileInput = new CreateNarrationProfileRequest(script.Id, "kokoro", "am_michael", 1m);
        var scriptGate = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateProfileAsync(script.ProjectId, profileInput, "before-approval", Ct));
        Assert.Equal("approved_script_required", scriptGate.Code);
        await store.OpenScripts().ReviewAsync(script.ProjectId, script.Id, new("approved", true), "approve-script", Ct);
        var profile = await service.CreateProfileAsync(script.ProjectId, profileInput, "profile", Ct);
        var input = new EnqueueNarrationRequest(script.Id, profile.Id, null);

        store.Worker.InvalidMaster = true;
        var broken = await service.EnqueueAsync(script.ProjectId, input, "broken", Ct);
        await store.SetStatusAsync(broken.Id, JobStatus.Running);
        await Assert.ThrowsAsync<InvalidDataException>(() => store.OpenNarration().ProcessJobAsync(broken.Id, Ct));
        await store.SetStatusAsync(broken.Id, JobStatus.Failed);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
        Assert.Empty(store.AudioFiles());
        Assert.Empty(store.WorkDirectories());

        store.Worker.InvalidMaster = false;
        using var cancellation = new CancellationTokenSource();
        store.Worker.BeforeAssemble = cancellation.Cancel;
        var cancelled = await service.EnqueueAsync(script.ProjectId, input, "cancelled", Ct);
        await store.SetStatusAsync(cancelled.Id, JobStatus.Running);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => store.OpenNarration().ProcessJobAsync(cancelled.Id, cancellation.Token));
        await store.SetStatusAsync(cancelled.Id, JobStatus.Cancelled);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
        Assert.Empty(store.AudioFiles());
        Assert.Empty(store.WorkDirectories());

        store.Worker.BeforeAssemble = null;
        var stale = await service.EnqueueAsync(script.ProjectId, input, "stale", Ct);
        await store.OpenScripts().ImportAsync(script.ProjectId, script.Input with
        {
            ExpectedRevisionId = script.Id, Document = script.Input.Document with { Title = "A newer script" },
        }, "new-script", Ct);
        await store.SetStatusAsync(stale.Id, JobStatus.Running);
        var staleGate = await Assert.ThrowsAsync<ProductionRequestException>(() => store.OpenNarration().ProcessJobAsync(stale.Id, Ct));
        Assert.Equal("approved_script_required", staleGate.Code);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
    }


    [Fact]
    public async Task Gpu_profiles_validate_engine_options_voice_language_and_the_script_language()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        async Task<string> Rejected(CreateNarrationProfileRequest input, string key) =>
            (await Assert.ThrowsAsync<ProductionRequestException>(() => service.CreateProfileAsync(script.ProjectId, input, key, Ct))).Code;
        CreateNarrationProfileRequest Design(string language) =>
            new(script.Id, NarrationEngines.VoxCpmDesignModelId, NarrationEngines.VoxCpmDesignedPtBr, 1m, language);

        Assert.Equal("narration_speed_unsupported", await Rejected(Design("pt-br") with { Speed = 1.1m }, "speed"));
        Assert.Equal("narration_option_unsupported", await Rejected(new(script.Id, "kokoro", "am_michael", 1m, Seed: 3), "kokoro-seed"));
        Assert.Equal("narration_option_unsupported", await Rejected(new(script.Id, "kokoro", "am_michael", 1m, Style: "calm"), "kokoro-style"));
        Assert.Equal("invalid_narration_style", await Rejected(Design("pt-br") with { Style = new string('x', 301) }, "style"));
        Assert.Equal("invalid_narration_style", await Rejected(Design("pt-br") with { Style = "linha\nquebrada" }, "style-newline"));
        Assert.Equal("narration_style_unsupported", await Rejected(new(script.Id, NarrationEngines.VoxCpmCloneModelId,
            NarrationEngines.VoxCpmCloneUser, 1m, "pt-br", Style: "animado"), "clone-style"));
        Assert.Equal("invalid_narration_seed", await Rejected(Design("pt-br") with { Seed = -1 }, "seed"));
        Assert.Equal("invalid_narration_profile", await Rejected(Design("es-es"), "es"));
        var clone = await Assert.ThrowsAsync<ProductionRequestException>(() => service.CreateProfileAsync(script.ProjectId,
            new(script.Id, NarrationEngines.VoxCpmCloneModelId, NarrationEngines.VoxCpmCloneUser, 1m, "pt-BR"), "clone", Ct));
        Assert.Equal("narration_voice_unavailable", clone.Code);
        Assert.Contains("CloneReferenceWav", clone.Message);
        Assert.Equal("narration_language_unsupported", await Rejected(Design("en-us"), "designed-en"));
        Assert.Equal("narration_language_unsupported", await Rejected(new(script.Id, "kokoro-en", "am_michael", 1m, "pt-br"), "kokoro-pt"));
        // The approved script declares language=en: a pt-BR voice cannot narrate it (case-insensitive "pt-BR").
        var mismatch = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateProfileAsync(script.ProjectId, Design("pt-BR"), "designed-pt", Ct));
        Assert.Equal("narration_language_mismatch", mismatch.Code);
        Assert.Contains("language=en", mismatch.Message);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Profiles);

        // The engine options are exercised with a test GPU model that speaks en-us; the seed defaults to 1. pt-BR
        // profiles over a pt-BR script are covered by Pt_br_productions_narrate_and_transcribe_with_the_multilingual_model.
        var gpu = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "EN-US"), "gpu", Ct);
        Assert.Equal(("en-us", 1, (string?)null), (gpu.Document.Language, gpu.Document.Seed, gpu.Document.Style));
        var seeded = await service.CreateProfileAsync(script.ProjectId,
            new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us", Seed: 42), "seeded", Ct);
        Assert.Equal(42, seeded.Document.Seed);
        Assert.Equal("gpu-voices", seeded.Document.VoicesSha256[..10]);
        Assert.Equal("narration_style_unsupported", await Rejected(new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us",
            Style: "calm"), "test-style"));

        // Qwen is a peer engine: its English speakers take a style; its clone does not.
        var ryan = await service.CreateProfileAsync(script.ProjectId, new(script.Id, NarrationEngines.QwenCustomVoiceModelId,
            NarrationEngines.QwenRyan, 1m, "en-us", Style: "Speak with quiet excitement."), "ryan", Ct);
        Assert.Equal(("qwen:ryan", 1, "Speak with quiet excitement."), (ryan.Document.Voice, ryan.Document.Seed, ryan.Document.Style));
        Assert.Equal("narration_style_unsupported", await Rejected(new(script.Id, NarrationEngines.QwenBaseModelId,
            NarrationEngines.QwenCloneUser, 1m, "pt-br", Style: "animado"), "qwen-clone-style"));
        // An engine/voice pair that does not exist, even with valid parts, is refused with the catalog hint.
        var mixed = await Assert.ThrowsAsync<ProductionRequestException>(() => service.CreateProfileAsync(script.ProjectId,
            new(script.Id, NarrationEngines.VoxCpmCloneModelId, NarrationEngines.QwenRyan, 1m, "en-us"), "mixed", Ct));
        Assert.Equal("narration_model_unavailable", mixed.Code);
        Assert.Contains("/api/narration-models", mixed.Message);
    }

    [Fact]
    public async Task Profiles_without_model_and_voice_use_the_configured_default_of_the_language()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var english = await service.CreateProfileAsync(script.ProjectId, new(script.Id, null, null, 1m, "en-us"), "default-en", Ct);
        Assert.Equal(("kokoro", "am_michael", (int?)null), (english.Document.ModelId, english.Document.Voice, english.Document.Seed));

        async Task<string> Rejected(CreateNarrationProfileRequest input, string key) =>
            (await Assert.ThrowsAsync<ProductionRequestException>(() => service.CreateProfileAsync(script.ProjectId, input, key, Ct))).Code;
        // The pt-BR default is the VoxCPM2 clone; without a configured reference the reason is explicit.
        Assert.Equal("narration_voice_unavailable", await Rejected(new(script.Id, null, null, 1m, "pt-br"), "default-pt"));
        Assert.Equal("narration_default_unavailable", await Rejected(new(script.Id, null, null, 1m, "en-gb"), "default-gb"));
        Assert.Equal("invalid_narration_profile", await Rejected(new(script.Id, "kokoro", null, 1m, "en-us"), "half"));
        // Engine options are checked against the default model too: Kokoro takes no seed.
        Assert.Equal("narration_option_unsupported", await Rejected(new(script.Id, null, null, 1m, "en-us", Seed: 2), "default-seed"));
    }

    [Fact]
    public async Task Gpu_jobs_render_one_batch_with_take_seeds_and_finish_the_master()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId,
            new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us", Seed: 10), "profile", Ct);
        var first = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, null), "first", Ct);
        await store.ProcessAsync(first.Id);
        var original = Assert.IsType<NarrationRevisionDetail>((await service.GetAsync(script.ProjectId, Ct)).CurrentRevision);
        Assert.Equal(new[] { 4 }, store.Worker.BatchSizes);
        Assert.All(store.Worker.Seeds, seed => Assert.Equal(10, seed));
        Assert.Equal(10, Assert.Single(store.Worker.Finishings)?.Seed);
        Assert.Equal(98, (await store.JobAsync(first.Id)).Progress);

        // Revision 2 regenerates one paragraph with the next take seed; the others are reused without rendering.
        var target = original.Segments[1];
        var next = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, original.Id, [target.ParagraphId]), "next", Ct);
        await store.ProcessAsync(next.Id);
        Assert.Equal(new[] { 4, 1 }, store.Worker.BatchSizes);
        Assert.Equal(11, store.Worker.Seeds[^1]);
        Assert.Equal(11, store.Worker.Finishings[^1]?.Seed);
        var latest = Assert.IsType<NarrationRevisionDetail>((await service.GetAsync(script.ProjectId, Ct)).CurrentRevision);
        Assert.Equal(new[] { true, false, true, true }, latest.Segments.Select(segment => segment.Reused));

        // Nothing left to speak: the model does not open, and the next reservation must not follow what this one takes.
        var same = await service.CreateProfileAsync(script.ProjectId,
            new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us", Seed: 10), "same-voice", Ct);
        var meter = JobMemoryTests.Listen();
        await store.ProcessAsync((await service.EnqueueAsync(script.ProjectId, new(script.Id, same.Id, latest.Id), "joined", Ct)).Id);
        latest = Assert.IsType<NarrationRevisionDetail>((await service.GetAsync(script.ProjectId, Ct)).CurrentRevision);
        Assert.Equal(new[] { 4, 1 }, store.Worker.BatchSizes);
        Assert.True(meter.Reused);
        meter = JobMemoryTests.Listen();
        await store.ProcessAsync((await service.EnqueueAsync(script.ProjectId, new(script.Id, same.Id, latest.Id, [target.ParagraphId]), "again", Ct)).Id);
        Assert.Equal(new[] { 4, 1, 1 }, store.Worker.BatchSizes);
        Assert.False(meter.Reused);
    }

    /// <summary>Without its own estimate the queue took the median of the last narrations or, with none, 40,000 s.</summary>
    [Fact]
    public async Task The_queue_is_told_how_long_the_paragraphs_still_to_be_spoken_take()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us", Seed: 10), "profile", Ct);
        async Task<(int Texts, double? Seconds)> AskedAsync(Guid? expected, Guid[]? again, string key)
        {
            var work = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, expected, again), key, Ct);
            await using (var db = store.OpenDb())
            {
                var texts = await NarrationService.TextsToSpeakAsync(db, work.Id, Ct);
                var turn = await JobTestSupport.TurnAsync(db, await db.Jobs.SingleAsync(job => job.Id == work.Id, Ct));
                Assert.Equal(NarrationEstimate.Seconds("voxcpm2-test", texts), turn.EstimateS);
                await store.ProcessAsync(work.Id);
                return (texts!.Count, turn.EstimateS);
            }
        }

        var whole = await AskedAsync(null, null, "whole");
        var first = (await service.GetAsync(script.ProjectId, Ct)).CurrentRevision!;
        var one = await AskedAsync(first.Id, [first.Segments[1].ParagraphId], "one");

        Assert.Equal((4, 1), (whole.Texts, one.Texts));
        Assert.InRange(whole.Seconds!.Value, 65 + 4 * 6, 600);
        Assert.InRange(one.Seconds!.Value, 65 + 6, whole.Seconds.Value - 3 * 6);
    }

    [Theory]
    [InlineData("kokoro-fp32", 60, 8)]
    [InlineData("voxcpm2-design", 60, 93)]
    [InlineData("qwen3-tts-1.7b-base", 60, 65)]
    public void A_voice_of_the_card_costs_more_than_one_of_the_processor(string model, int words, double expected)
    {
        Assert.Equal(expected, NarrationEstimate.Seconds(model, [string.Join(' ', Enumerable.Repeat("word", words))])!.Value, 1.0);
        Assert.Equal(1, NarrationEstimate.Seconds(model, []));
        Assert.Null(NarrationEstimate.Seconds(null, ["x"]));
        Assert.Null(NarrationEstimate.Seconds(model, null));
    }

    [Fact]
    public async Task A_failed_gpu_batch_publishes_nothing_and_leaves_no_files()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId,
            new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us"), "profile", Ct);
        store.Worker.FailBatchAfter = 2;
        var job = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, null), "job", Ct);
        await store.SetStatusAsync(job.Id, JobStatus.Running);
        await Assert.ThrowsAsync<InvalidOperationException>(() => store.OpenNarration().ProcessJobAsync(job.Id, Ct));
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
        Assert.Empty(store.AudioFiles());
        Assert.Empty(store.WorkDirectories());
    }

    [Fact]
    public async Task Published_revisions_queue_one_whisper_pass_whose_immutable_transcript_links_the_animation()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1m), "profile", Ct);
        var narration = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, null), "generate", Ct);
        // Persisted before dispatch: nothing is queued for transcription until the narration publishes its revision.
        Assert.Empty(await store.TranscriptionJobsAsync());
        await store.ProcessAsync(narration.Id);
        var revision = Assert.IsType<NarrationRevisionDetail>((await service.GetAsync(script.ProjectId, Ct)).CurrentRevision);
        var queued = Assert.Single(await store.TranscriptionJobsAsync());
        Assert.Equal(JobStatus.Queued, queued.Status);
        Assert.Equal([queued.Id], await service.QueuedTranscriptionJobsAsync(narration.Id, Ct));
        Assert.Equal(("queued", queued.Id), (revision.Transcript.Status, revision.Transcript.JobId));
        // The narration revision is reviewable while its transcription waits: the gate only looks at narration jobs.
        Assert.True((await service.GetAsync(script.ProjectId, Ct)).Capabilities.CanReviewSegments);

        // Before the transcript exists the animation context has no linked transcript (audio.narration.transcript_missing).
        var animation = store.OpenAnimationSource();
        Assert.Null((await animation.FindNarrationAsync(revision.Id, null, Ct))!.Revision.TranscriptRevisionId);

        await store.TranscribeAsync(queued.Id);
        // English keeps the media pipeline's model and language, without looking for the model on the network.
        Assert.Equal(new WhisperSelection("small.en", "en", LocalOnly: true), Assert.Single(store.Transcriber.Calls));
        var transcribed = await service.GetRevisionAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal("completed", transcribed.Transcript.Status);
        var transcriptId = Assert.IsType<Guid>(transcribed.Transcript.TranscriptRevisionId);
        Assert.Equal(("en", "small.en", 2), (transcribed.Transcript.Language, transcribed.Transcript.Model, transcribed.Transcript.WordCount));
        var detail = await service.GetTranscriptAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal(revision.AudioSha256, detail.AudioSha256);
        Assert.Equal([(0, "Hello"), (1, "world")], detail.Words.Select(word => (word.Index, word.Text)));
        Assert.Equal(440, detail.DurationMilliseconds);

        var linked = await animation.FindNarrationAsync(revision.Id, null, Ct);
        Assert.Equal(transcriptId, linked!.Revision.TranscriptRevisionId);
        var snapshot = await animation.FindTranscriptAsync(transcriptId, Ct);
        Assert.Equal(2, snapshot!.Snapshot.Words.Count);

        // Idempotent and immutable: a new request returns the existing transcript instead of queueing another pass.
        var again = await service.RequestTranscriptionAsync(script.ProjectId, revision.Id, new(), "transcribe-again", Ct);
        Assert.Equal(("completed", transcriptId), (again.Status, again.TranscriptRevisionId));
        Assert.Single(await store.TranscriptionJobsAsync());
        Assert.Single(store.TranscriptDirectories());
        Assert.Single(store.Transcriber.Calls);
    }

    [Fact]
    public async Task Invalid_whisper_output_publishes_no_transcript_and_a_request_queues_a_new_pass()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1m), "profile", Ct);
        var narration = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, null), "generate", Ct);
        await store.ProcessAsync(narration.Id);
        var revision = (await service.GetAsync(script.ProjectId, Ct)).CurrentRevision!;
        var first = Assert.Single(await store.TranscriptionJobsAsync());

        store.Transcriber.WordsPastTheEnd = true;
        await store.SetStatusAsync(first.Id, JobStatus.Running);
        await Assert.ThrowsAsync<InvalidDataException>(() => store.OpenNarration().ProcessTranscriptionJobAsync(first.Id, Ct));
        await store.SetStatusAsync(first.Id, JobStatus.Failed);
        Assert.Empty(store.TranscriptDirectories());
        var failed = await service.GetRevisionAsync(script.ProjectId, revision.Id, Ct);
        Assert.Equal(("failed", (Guid?)null), (failed.Transcript.Status, failed.Transcript.TranscriptRevisionId));
        await Assert.ThrowsAsync<ProductionRequestException>(() => service.GetTranscriptAsync(script.ProjectId, revision.Id, Ct));

        // A request queues one new pass; repeating it (another key) returns the same queued job.
        var requested = await service.RequestTranscriptionAsync(script.ProjectId, revision.Id, new(), "retry", Ct);
        Assert.Equal("queued", requested.Status);
        Assert.NotEqual(first.Id, requested.JobId);
        Assert.Equal(requested.JobId, (await service.RequestTranscriptionAsync(script.ProjectId, revision.Id, new(), "retry-2", Ct)).JobId);
        store.Transcriber.WordsPastTheEnd = false;
        await store.TranscribeAsync(requested.JobId!.Value);
        Assert.Equal("completed", (await service.GetRevisionAsync(script.ProjectId, revision.Id, Ct)).Transcript.Status);
        Assert.Equal(2, (await store.TranscriptionJobsAsync()).Length);
    }

    [Fact]
    public async Task Pt_br_productions_narrate_and_transcribe_with_the_multilingual_model()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true, language: ProductionLanguages.BrazilianPortuguese);
        var service = store.OpenNarration();
        // An English voice cannot narrate the pt-BR script; the pt-BR designed voice can (case-insensitive language).
        var english = await Assert.ThrowsAsync<ProductionRequestException>(() => service.CreateProfileAsync(script.ProjectId,
            new(script.Id, "kokoro", "am_michael", 1m, "en-us"), "english", Ct));
        Assert.Equal("narration_language_mismatch", english.Code);
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, NarrationEngines.VoxCpmDesignModelId,
            NarrationEngines.VoxCpmDesignedPtBr, 1m, "pt-BR"), "profile", Ct);
        Assert.Equal("pt-br", profile.Document.Language);
        var narration = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, null), "generate", Ct);
        await store.ProcessAsync(narration.Id);
        Assert.Contains("a bê cê", store.Worker.SpokenTexts[0]);
        await store.TranscribeAsync(Assert.Single(await store.TranscriptionJobsAsync()).Id);
        Assert.Equal(new WhisperSelection("small", "pt", LocalOnly: true), Assert.Single(store.Transcriber.Calls));
        var revision = (await service.GetAsync(script.ProjectId, Ct)).CurrentRevision!;
        Assert.Equal(("completed", "pt", "small"), (revision.Transcript.Status, revision.Transcript.Language, revision.Transcript.Model));
    }

    [Fact]
    public async Task Whisper_arguments_stay_those_of_the_media_pipeline_for_english_and_switch_model_and_language_for_pt_br()
    {
        var root = Directory.CreateTempSubdirectory("clipforge-narration-whisper-");
        try
        {
            var paths = new AppPaths(Path.Combine(root.FullName, "data"));
            // The shipped appsettings.json values.
            var settings = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Worker:PythonExecutable"] = ".venv/Scripts/python.exe", ["Worker:WhisperModel"] = "small.en", ["Worker:Language"] = "en",
                ["Worker:CpuThreads"] = "10", ["Worker:BatchSize"] = "8", ["Worker:Hotwords"] = "",
            }).Build();
            var runner = new RecordingWhisper();
            var transcripts = new TranscriptService(runner, paths, settings);
            var narration = new WhisperNarrationTranscriber(transcripts, settings, _ => false);
            var audio = Path.Combine(root.FullName, "narration.wav");
            File.WriteAllBytes(audio, [0]);

            await transcripts.TranscribeAsync(audio, Path.Combine(root.FullName, "media"), Ct);
            await narration.TranscribeAsync(audio, Path.Combine(root.FullName, "media"), narration.Select("en-us"), null, Ct);
            await narration.TranscribeAsync(audio, Path.Combine(root.FullName, "media"), narration.Select("en-gb"), null, Ct);
            await narration.TranscribeAsync(audio, Path.Combine(root.FullName, "media"), narration.Select("pt-br"), null, Ct);
            var (media, english, british, portuguese) = (runner.Calls[0], runner.Calls[1], runner.Calls[2], runner.Calls[3]);
            // A narration never downloads a model; the media pipeline still may, on its first use.
            Assert.DoesNotContain("--local-files-only", media);
            Assert.Equal([.. media, "--local-files-only"], english);
            Assert.Equal(english, british);
            Assert.Equal("small.en", media[media.IndexOf("--model") + 1]);
            Assert.Equal("en", media[media.IndexOf("--language") + 1]);
            // pt-BR differs only in the model (multilingual) and the language.
            var expected = english.ToList();
            expected[media.IndexOf("--model") + 1] = "small";
            expected[media.IndexOf("--language") + 1] = "pt";
            Assert.Equal(expected, portuguese);

            var englishOnly = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Narration:Transcription:PortugueseModel"] = "base.en",
            }).Build();
            Assert.Throws<InvalidOperationException>(() => WhisperNarrationTranscriber.SelectFor(englishOnly, "pt-br"));
            Assert.Equal(new WhisperSelection("medium", "pt", LocalOnly: true), WhisperNarrationTranscriber.SelectFor(new ConfigurationBuilder()
                .AddInMemoryCollection(new Dictionary<string, string?> { ["Narration:Transcription:PortugueseModel"] = "medium" }).Build(), "pt-br"));
        }
        finally
        {
            root.Delete(recursive: true);
        }
    }

    /// <summary>Records the transcribe.py arguments and writes the two files TranscriptService expects.</summary>
    private sealed class RecordingWhisper : IExternalProcessRunner
    {
        public List<List<string>> Calls { get; } = [];

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new NotSupportedException();

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var list = arguments.ToList();
            Calls.Add(list);
            var output = list[list.IndexOf("--output-dir") + 1];
            File.WriteAllText(Path.Combine(output, "transcript.json"), "{}");
            File.WriteAllText(Path.Combine(output, "transcript.srt"), "");
            return Task.FromResult(new ProcessResult(0, "", ""));
        }
    }

    [Fact]
    public async Task A_voice_test_needs_no_production_and_is_marked_apart_from_every_narration()
    {
        using var store = new Sandbox(migrated);
        var service = store.OpenNarration();
        var input = new CreateNarrationTestRequest("voxcpm2-test", "voxcpm2:test", "en-US", [" This is ABC section number 1. ", "Second one."],
            Seed: 7, PauseAfterMilliseconds: 400, Transcribe: true, Actor: Agent);
        var created = await service.CreateTestAsync(input, "test", Ct);
        Assert.Equal(created.Id, (await store.OpenNarration().CreateTestAsync(input with { Actor = null }, "test", Ct)).Id);
        Assert.Equal("idempotency_conflict", (await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateTestAsync(input with { Seed = 8 }, "test", Ct))).Code);
        Assert.Equal(("clipforge.narration-test", 1, "test", "narration_test"),
            (created.Document.Contract, created.Document.Version, created.Document.Kind, created.Job.Kind));
        Assert.Null(created.Audio);

        await store.RunAsync(created.Job.Id, (narration, job) => narration.ProcessTestJobAsync(job, Ct));
        var pass = Assert.IsType<Guid>(await service.QueuedTestTranscriptionJobAsync(created.Job.Id, Ct));
        Assert.Equal(JobKinds.NarrationTestTranscribe, (await store.JobAsync(pass)).Kind);
        await store.RunAsync(pass, (narration, job) => narration.ProcessTestTranscriptionJobAsync(job, Ct));

        var done = Assert.Single(await service.ListTestsAsync(Ct));
        Assert.Equal("test", done.Document.Kind);
        Assert.Equal([400, 0], done.Audio!.Segments.Select(segment => segment.PauseAfterMilliseconds));
        Assert.Equal([7, 7], store.Worker.Seeds.Select(seed => seed!.Value));
        Assert.Equal(7, Assert.Single(store.Worker.Finishings)!.Seed);
        Assert.Equal(("completed", (Guid?)null), (done.Transcript.Status, done.Transcript.TranscriptRevisionId));
        Assert.Equal(["Hello", "world"], (await service.GetTestTranscriptAsync(done.Id, Ct)).Words.Select(word => word.Text));
        Assert.True(File.Exists((await service.GetTestAudioAsync(done.Id, null, Ct)).Path));
        Assert.Equal(done.Audio.Segments[1].AudioSha256, (await service.GetTestAudioAsync(done.Id, 2, Ct)).Sha256);
        Assert.Equal("narration_test_audio_not_found", (await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.GetTestAudioAsync(done.Id, 3, Ct))).Code);
        Assert.Empty(store.AudioFiles());
        Assert.Empty(store.WorkDirectories());
        Assert.Empty(store.TranscriptDirectories());

        // A production next to it does not see the test, does not reuse its audio and refuses its identifier.
        var script = await store.SeedAsync(approve: true);
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, Seed: 7), "profile", Ct);
        Assert.Equal(done.Document.Profile, profile.Document);
        var preview = await service.PreviewJobAsync(script.ProjectId, new(script.Id, profile.Id, null), Ct);
        Assert.Equal((4, 0), (preview.EstimatedRenderCount, preview.EstimatedReusedCount));
        var state = await service.GetAsync(script.ProjectId, Ct);
        Assert.Empty(state.Jobs);
        Assert.Empty(state.Revisions);
        Task[] uses =
        [
            service.GetRevisionAsync(script.ProjectId, done.Id, Ct),
            service.GetAudioAsync(script.ProjectId, done.Id, null, Ct),
            service.RequestTranscriptionAsync(script.ProjectId, done.Id, new(), "transcribe-test", Ct),
        ];
        foreach (var use in uses)
            Assert.Equal("narration_test_not_allowed", (await Assert.ThrowsAsync<ProductionRequestException>(() => use)).Code);
        // The animation engine then reports audio.narration.not_found: no document with a test can be saved or rendered.
        Assert.Null(await store.OpenAnimationSource().FindNarrationAsync(done.Id, null, Ct));
        await Assert.ThrowsAsync<SqliteException>(() => store.ExecuteAsync("UPDATE NarrationTests SET Kind = 'narration'"));

        // Deleting takes this test, its jobs and its folder. The other test and the production stay.
        var other = await service.CreateTestAsync(input, "test-2", Ct);
        async Task<string> Refused(Guid id) =>
            (await Assert.ThrowsAsync<ProductionRequestException>(() => service.DeleteTestAsync(id, Ct))).Code;
        Assert.Equal("narration_test_in_progress", await Refused(other.Id));
        using (File.OpenRead((await service.GetTestAudioAsync(done.Id, null, Ct)).Path))
            Assert.Equal("narration_test_in_use", await Refused(done.Id));
        Assert.True(File.Exists((await service.GetTestAudioAsync(done.Id, null, Ct)).Path));
        await service.DeleteTestAsync(done.Id, Ct);
        Assert.Equal(other.Id, Assert.Single(await service.ListTestsAsync(Ct)).Id);
        Assert.Empty(store.TestDirectories());
        Assert.Empty(store.WorkDirectories());
        await using (var db = store.OpenDb())
            Assert.Equal(other.Job.Id, (await db.Jobs.SingleAsync(Ct)).Id);
        Assert.Equal(profile.Id, Assert.Single((await service.GetAsync(script.ProjectId, Ct)).Profiles).Id);
        Assert.Equal("narration_test_not_found", await Refused(done.Id));
        Assert.Equal("narration_test_not_found", await Refused(profile.Id));
    }

    [Fact]
    public async Task The_script_is_timed_by_the_chosen_voice_and_keeps_the_default_rhythm_without_a_measurement()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var before = await store.OpenScripts().GetAsync(script.ProjectId, Ct);
        Assert.Null(before.VoiceDuration);
        var stored = before.CurrentRevision!.Duration;

        // This fake model has no measured rhythm: the default one, at the speed of the profile.
        await store.OpenNarration().CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1.1m), "fast", Ct);
        var state = await store.OpenScripts().GetAsync(script.ProjectId, Ct);
        Assert.Equal((false, 181.5m, "am_michael"), (state.VoiceDuration!.Measured, state.VoiceDuration.Duration.WordsPerMinute, state.VoiceDuration.Voice));
        Assert.EndsWith("-x1.1", state.VoiceDuration.Duration.Baseline);
        Assert.Equal(stored, state.CurrentRevision!.Duration);

        var measured = EnglishScriptValidation.DurationFor(new(368, 1000, 0, 165m, "", 10m), "en",
            new(NarrationEngines.KokoroModelId, "1", "", "", "af_heart", 1m, "en-us"));
        Assert.Equal((true, 184m, 121_000, "kokoro-af_heart-f0-93-clips"),
            (measured.Measured, measured.Duration.WordsPerMinute, measured.Duration.EstimatedMilliseconds, measured.Duration.Baseline));
    }

    [Fact]
    public async Task A_voice_test_always_names_its_voice_and_a_failed_one_leaves_no_file()
    {
        using var store = new Sandbox(migrated);
        var service = store.OpenNarration();
        var valid = new CreateNarrationTestRequest("kokoro", "am_michael", "en-us", ["Hello."]);
        async Task<string> Refusal(CreateNarrationTestRequest input) =>
            (await Assert.ThrowsAsync<ProductionRequestException>(() => service.CreateTestAsync(input, "refused", Ct))).Code;
        // The language's default can be a person's clone, so leaving the voice out is an error and not a choice.
        Assert.Equal("invalid_narration_test", await Refusal(valid with { ModelId = null, Voice = null }));
        Assert.Equal("invalid_narration_test_text", await Refusal(valid with { Texts = [" "] }));
        Assert.Equal("invalid_narration_test_text", await Refusal(valid with { Texts = Enumerable.Repeat("Hello.", 31).ToArray() }));
        Assert.Equal("narration_option_unsupported", await Refusal(valid with { Seed = 1 }));
        Assert.Equal("narration_voice_unavailable", await Refusal(valid with
        {
            ModelId = NarrationEngines.VoxCpmCloneModelId, Voice = NarrationEngines.VoxCpmCloneUser, Language = "pt-br",
        }));
        Assert.Empty(await service.ListTestsAsync(Ct));

        store.Worker.InvalidMaster = true;
        var broken = await service.CreateTestAsync(valid, "broken", Ct);
        await store.SetStatusAsync(broken.Job.Id, JobStatus.Running);
        await Assert.ThrowsAsync<InvalidDataException>(() => service.ProcessTestJobAsync(broken.Job.Id, Ct));
        Assert.Null((await service.GetTestAsync(broken.Id, Ct)).Audio);
        Assert.Empty(store.TestDirectories());
        Assert.Empty(store.WorkDirectories());

        // An attempt that died between moving its files and the commit left a folder: the retry replaces it.
        store.Worker.InvalidMaster = false;
        Directory.CreateDirectory(Path.Combine(store.Paths.Root, "production", "narration", "tests", broken.Id.ToString("N"), "stale"));
        await service.ProcessTestJobAsync(broken.Job.Id, Ct);
        var audio = await service.GetTestAudioAsync(broken.Id, null, Ct);
        Assert.Equal(["master.wav", "segment-01.wav"],
            Directory.GetFileSystemEntries(Path.GetDirectoryName(audio.Path)!).Select(Path.GetFileName).Order());
        Assert.Null(await service.QueuedTestTranscriptionJobAsync(broken.Job.Id, Ct));
    }

    private sealed record SeededScript(Guid ProjectId, Guid Id, EnglishScriptImport Input);

    private sealed class Sandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-narration-test-");
        private readonly AppPaths paths;
        private readonly Factory factory;

        public Sandbox(MigratedDatabase migrated)
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            migrated.CopyTo(Path.Combine(paths.Root, "database", "clipforge.db"));
            var connection = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(paths.Root, "database", "clipforge.db"), Pooling = false, ForeignKeys = true,
            };
            factory = new Factory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        public FakeWorker Worker { get; } = new();
        public FakeTranscriber Transcriber { get; } = new();
        public AppPaths Paths => paths;
        public NarrationService OpenNarration() => new(factory, Worker, paths, TimeProvider.System, Transcriber);
        public AnimationNarrationSource OpenAnimationSource() => new(factory, paths, new TranscriptSnapshotReader());
        public string[] TranscriptDirectories() => ListUnder("transcripts", Directory.GetDirectories);
        public AppDbContext OpenDb() => factory.CreateDbContext();
        public EnglishScriptService OpenScripts() => new(factory, OpenPlanning(), TimeProvider.System);
        private ProductionProjectService OpenProduction() => new(factory, new ProductionArtifactStore(paths), TimeProvider.System);
        private VideoPlanService OpenPlanning() => new(factory, OpenProduction(), TimeProvider.System);
        public string[] AudioFiles() => ListUnder("audio", Directory.GetFiles);
        public string[] WorkDirectories() => ListUnder("work", Directory.GetDirectories);

        private string[] ListUnder(string child, Func<string, string[]> list)
        {
            var directory = Path.Combine(paths.Root, "production", "narration", child);
            return Directory.Exists(directory) ? list(directory) : [];
        }

        public string[] TestDirectories() => ListUnder("tests", Directory.GetDirectories);

        public async Task ExecuteAsync(string sql)
        {
            await using var db = factory.CreateDbContext();
            await db.Database.ExecuteSqlRawAsync(sql, Ct);
        }

        /// <summary>Runs a voice test job twice before completing it, like <see cref="ProcessAsync"/>.</summary>
        public async Task RunAsync(Guid id, Func<NarrationService, Guid, Task> process)
        {
            await SetStatusAsync(id, JobStatus.Running);
            await process(OpenNarration(), id);
            await process(OpenNarration(), id);
            await SetStatusAsync(id, JobStatus.Completed);
        }

        public async Task<SeededScript> SeedAsync(bool approve, string language = "en")
        {
            var production = OpenProduction();
            var project = (await production.CreateAsync(new(new("Narration Test", language, "Curious viewers", "16:9", 30), null),
                "project", Ct)).Detail;
            await production.ReviewAsync(project.Id, project.CurrentRevisionId, new("approved", true, null, null), "brief", Ct);
            var research = new ResearchDossierService(factory, OpenPlanning(), TimeProvider.System);
            var researchDetail = await research.ImportAsync(project.Id, new(new("clipforge.research-import", 1,
                project.Id, project.CurrentRevisionId, null, new([], [new(Guid.NewGuid(), "An imagined town.", "creative", [])], []))),
                "research", Ct);
            var researchId = researchDetail.CurrentRevisionId!.Value;
            await research.ReviewAsync(project.Id, researchId, new("approved", true), "approve-research", Ct);
            var portuguese = language == ProductionLanguages.BrazilianPortuguese;
            var sections = new[] { "hook", "development", "payoff", "conclusion" }.Select((kind, index) =>
                new EnglishScriptSection(Guid.NewGuid(), kind, kind,
                    [new(Guid.NewGuid(), portuguese ? $"Esta é a seção número {index + 1} da ABC." : $"This is ABC section number {index + 1}.",
                        "editorial", [], 100)])).ToArray();
            // English seeds keep the v1 import (compatibility); pt-BR needs clipforge.script-import v2.
            var input = new EnglishScriptImport("clipforge.script-import", portuguese ? 2 : 1, project.Id, project.CurrentRevisionId,
                researchId, null, new("Narration test", language, sections, [new("ABC", portuguese ? "a bê cê" : "Ay Bee Cee")]));
            var scripts = OpenScripts();
            var script = await scripts.ImportAsync(project.Id, input, "script", Ct);
            if (approve)
                await scripts.ReviewAsync(project.Id, script.Revision.Id, new("approved", true), "approve-script", Ct);
            return new SeededScript(project.Id, script.Revision.Id, input);
        }

        public async Task ProcessAsync(Guid id)
        {
            await SetStatusAsync(id, JobStatus.Running);
            await OpenNarration().ProcessJobAsync(id, Ct);
            // Repeat before the queue commits its terminal status to model an interrupted response.
            await OpenNarration().ProcessJobAsync(id, Ct);
            await SetStatusAsync(id, JobStatus.Completed);
        }

        /// <summary>Runs a transcription job twice before completing it, like <see cref="ProcessAsync"/>.</summary>
        public async Task TranscribeAsync(Guid id)
        {
            await SetStatusAsync(id, JobStatus.Running);
            await OpenNarration().ProcessTranscriptionJobAsync(id, Ct);
            await OpenNarration().ProcessTranscriptionJobAsync(id, Ct);
            await SetStatusAsync(id, JobStatus.Completed);
        }

        public async Task<Job[]> TranscriptionJobsAsync()
        {
            await using var db = factory.CreateDbContext();
            // SQLite cannot order by DateTimeOffset; order on the client.
            return (await db.Jobs.AsNoTracking().Where(job => job.Kind == JobKinds.NarrationTranscribe).ToListAsync(Ct))
                .OrderBy(job => job.CreatedAt).ToArray();
        }

        public async Task<Job> JobAsync(Guid id)
        {
            await using var db = factory.CreateDbContext();
            return await db.Jobs.AsNoTracking().SingleAsync(job => job.Id == id, Ct);
        }

        public async Task SetStatusAsync(Guid id, string status)
        {
            await using var db = factory.CreateDbContext();
            await db.Jobs.Where(job => job.Id == id).ExecuteUpdateAsync(setters => setters.SetProperty(job => job.Status, status), Ct);
        }

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class Factory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }

    private sealed class FakeWorker : INarrationWorker
    {
        private const int Frames = 240;
        private const int SampleRate = 24000;
        public int RenderCount { get; private set; }
        public List<string> SpokenTexts { get; } = [];
        public List<int?> Seeds { get; } = [];
        public List<int> BatchSizes { get; } = [];
        public List<NarrationFinishing?> Finishings { get; } = [];
        public int? FailBatchAfter { get; set; }
        public bool InvalidMaster { get; set; }
        public Action? BeforeAssemble { get; set; }

        public Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct) =>
            Task.FromResult<IReadOnlyList<NarrationModel>>([
                new("kokoro", "1", "kokoro-onnx", new string('a', 64), new string('b', 64), ["am_michael"],
                    DefaultVoices: new Dictionary<string, string> { ["en-us"] = "am_michael" }),
                new("kokoro-en", "1", "kokoro-onnx", new string('a', 64), new string('b', 64), ["am_michael"], ["en-us", "en-gb"]),
                new(NarrationEngines.VoxCpmDesignModelId, "7936080b4116/pipeline-1", "voxcpm2-rocm", new string('e', 64),
                    new string('f', 64), [NarrationEngines.VoxCpmDesignedPtBr], ["pt-br"]),
                // Stand-in GPU model that speaks English, so job behavior can be tested while scripts only declare en.
                new("voxcpm2-test", "7936080b4116/pipeline-1", "voxcpm2-rocm", new string('e', 64),
                    "gpu-voices" + new string('2', 54), ["voxcpm2:test"], ["en-us"]),
                new(NarrationEngines.VoxCpmCloneModelId, "7936080b4116/pipeline-1", "voxcpm2-rocm", new string('e', 64),
                    new string('1', 64), [], ["pt-br"],
                    new Dictionary<string, string> { [NarrationEngines.VoxCpmCloneUser] = "Configure Narration:Gpu:CloneReferenceWav." },
                    new Dictionary<string, string> { ["pt-br"] = NarrationEngines.VoxCpmCloneUser }),
                new(NarrationEngines.QwenCustomVoiceModelId, "0c0e3051f131/pipeline-1", "qwen-rocm", new string('c', 64),
                    new string('d', 64), [NarrationEngines.QwenAiden, NarrationEngines.QwenRyan], ["en-us", "en-gb"]),
                new(NarrationEngines.QwenBaseModelId, "fd4b25438912/pipeline-1", "qwen-rocm", new string('3', 64),
                    new string('4', 64), [NarrationEngines.QwenCloneUser], ["pt-br"]),
            ]);

        public async Task<IReadOnlyList<NarrationAudioMeasurement>> RenderBatchAsync(NarrationVoiceProfileDocument profile,
            IReadOnlyList<NarrationRenderItem> items, Action<int>? onRendered, CancellationToken ct)
        {
            BatchSizes.Add(items.Count);
            var results = new List<NarrationAudioMeasurement>();
            foreach (var item in items)
            {
                if (results.Count == FailBatchAfter)
                    throw new InvalidOperationException("Paragraph failed twice.");
                Seeds.Add(item.Seed);
                results.Add(await RenderAsync(profile, item.Text, item.OutputPath, ct));
                onRendered?.Invoke(results.Count);
            }
            return results;
        }

        public Task<NarrationAudioMeasurement> RenderAsync(NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct)
        {
            SpokenTexts.Add(text);
            WriteWav(outputPath, Frames, (short)(++RenderCount));
            return Task.FromResult(new NarrationAudioMeasurement(Frames, SampleRate, null, null));
        }

        public Task<NarrationAudioMeasurement> AssembleAsync(IReadOnlyList<NarrationAssemblyPart> segments, NarrationFinishing? finishing,
            string outputPath, CancellationToken ct)
        {
            Finishings.Add(finishing);
            BeforeAssemble?.Invoke();
            ct.ThrowIfCancellationRequested();
            var frames = segments.Sum(segment => Frames + segment.PauseAfterMilliseconds * (SampleRate / 1000));
            WriteWav(outputPath, frames, InvalidMaster ? (short)100 : (short)RenderCount);
            return Task.FromResult(new NarrationAudioMeasurement(frames, SampleRate, InvalidMaster ? -3m : -16m, -2m));
        }

        private static void WriteWav(string path, int frames, short sample)
        {
            using var writer = new BinaryWriter(File.Create(path));
            writer.Write("RIFF"u8);
            writer.Write(36 + frames * 2);
            writer.Write("WAVEfmt "u8);
            writer.Write(16);
            writer.Write((ushort)1);
            writer.Write((ushort)1);
            writer.Write(SampleRate);
            writer.Write(SampleRate * 2);
            writer.Write((ushort)2);
            writer.Write((ushort)16);
            writer.Write("data"u8);
            writer.Write(frames * 2);
            for (var i = 0; i < frames; i++)
                writer.Write(sample);
        }
    }

    /// <summary>
    /// Stands in for worker/transcription/transcribe.py: the model choice is the real one, the transcript has two words
    /// inside the WAV it was given (or, when <see cref="WordsPastTheEnd"/>, a word after its end).
    /// </summary>
    private sealed class FakeTranscriber : INarrationTranscriber
    {
        private static IConfiguration Settings { get; } = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Worker:WhisperModel"] = "small.en", ["Worker:Language"] = "en",
        }).Build();

        public List<WhisperSelection> Calls { get; } = [];
        public bool WordsPastTheEnd { get; set; }
        /// <summary>What it hears, in place of the two words: text, start and end in seconds.</summary>
        public IReadOnlyList<(string Text, double Start, double End)>? Heard { get; set; }
        /// <summary>The passes to offer in place of the only one, and the models whose words pass the end or that do not run.</summary>
        public IReadOnlyList<WhisperSelection>? Passes { get; set; }
        public HashSet<string> Broken { get; } = [];
        public HashSet<string> Failing { get; } = [];
        public HashSet<string> NotInstalled { get; } = [];
        /// <summary>What the passes without a hint hear, when it is not what the others do; and whether they fail.</summary>
        public IReadOnlyList<(string Text, double Start, double End)>? Spoken { get; set; }
        public bool ChecksFail { get; set; }

        public WhisperSelection Select(string profileLanguage) => WhisperNarrationTranscriber.SelectFor(Settings, profileLanguage, _ => false);

        public IReadOnlyList<WhisperSelection> Attempts(string profileLanguage, IReadOnlyList<string> script) => Passes ?? [Select(profileLanguage)];

        public async Task<(string Json, string Srt)> TranscribeAsync(string audioPath, string outputDirectory, WhisperSelection whisper,
            Action<double>? onProgress, CancellationToken ct)
        {
            Calls.Add(whisper);
            if (NotInstalled.Contains(whisper.Model)) throw new ProcessFailedException("python", new(WhisperSelection.ModelNotInstalled, "", "não está"));
            if (Failing.Contains(whisper.Model) || whisper.Unprompted && ChecksFail) throw new ProcessFailedException("python", new(1, "", "sem memória"));
            Directory.CreateDirectory(outputDirectory);
            var bytes = await File.ReadAllBytesAsync(audioPath, ct);
            var duration = Math.Round((bytes.Length - 44) / 2 / 24000d, 3);
            onProgress?.Invoke(50);
            var end = WordsPastTheEnd || Broken.Contains(whisper.Model) ? duration + 2 : duration - 0.05;
            var json = Path.Combine(outputDirectory, "transcript.json");
            if ((whisper.Unprompted ? Spoken ?? Heard : Heard) is { } heard)
            {
                await File.WriteAllTextAsync(json, JsonSerializer.Serialize(new
                {
                    language = whisper.Language, duration, wordTimestamps = true,
                    processing = new { model = whisper.Model, device = "cpu", computeType = "int8", cpuThreads = 2, batchSize = 1 },
                    segments = new[] { new { start = heard[0].Start, end = heard[^1].End, text = string.Join(' ', heard.Select(word => word.Text)),
                        words = heard.Select(word => new { start = word.Start, end = word.End, text = word.Text, probability = 0.9 }) } },
                }), ct);
            }
            else await File.WriteAllTextAsync(json, $$"""
                {"language":"{{whisper.Language}}","duration":{{duration.ToString(System.Globalization.CultureInfo.InvariantCulture)}},"wordTimestamps":true,
                 "processing":{"model":"{{whisper.Model}}","device":"cpu","computeType":"int8","cpuThreads":2,"batchSize":8},
                 "segments":[{"start":0.0,"end":{{end.ToString(System.Globalization.CultureInfo.InvariantCulture)}},"text":"Hello world",
                   "words":[{"start":0.0,"end":0.1,"text":"Hello","probability":0.9},
                            {"start":0.12,"end":{{end.ToString(System.Globalization.CultureInfo.InvariantCulture)}},"text":"world","probability":0.8}]}]}
                """, ct);
            var srt = Path.Combine(outputDirectory, "transcript.srt");
            await File.WriteAllTextAsync(srt, "1\n00:00:00,000 --> 00:00:00,300\nHello world\n", ct);
            return (json, srt);
        }
    }

}
