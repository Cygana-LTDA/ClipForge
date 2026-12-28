using System.IO;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace ClipForge.Api.Tests;

/// <summary>Takes of a paragraph: a seed for one of them, and the way back to audio that already exists (docs/index.html#animacao-voz).</summary>
public sealed partial class NarrationServiceTests
{
    private const string BeforeTakes = "20261223093058_AddSourceRetentions";

    [Fact]
    public async Task One_paragraph_is_said_again_with_its_seed_and_goes_back_to_the_first_take_byte_for_byte()
    {
        using var store = new Sandbox(migrated);
        var (script, profile, first) = await NarrateAsync(store);
        var service = store.OpenNarration();
        var target = first.Segments[1];
        Assert.Equal([10, 10, 10, 10], first.Segments.Select(segment => segment.Seed!.Value));

        var second = await ChooseAsync(store, script, profile, first, "again", seeds: [new(target.ParagraphId, 77)]);
        Assert.Equal([false, true, false, false], Changed(first, second));
        Assert.Equal([10, 77, 10, 10], second.Segments.Select(segment => segment.Seed!.Value));
        Assert.Equal(77, store.Worker.Seeds[^1]);

        var takes = await service.GetTakesAsync(script.ProjectId, second.Id, Ct);
        Assert.Equal([1, 2, 1, 1], takes.Select(row => row.Takes.Count));
        Assert.Equal([(1, 10, false), (2, 77, true)], takes[1].Takes.Select(take => (take.RevisionNumber, take.Seed!.Value, take.Current)));

        var spoken = store.Worker.RenderCount;
        var third = await ChooseAsync(store, script, profile, second, "back", takes: [new(target.ParagraphId, takes[1].Takes[0].SegmentId)]);
        Assert.Equal(spoken, store.Worker.RenderCount);
        Assert.Equal(first.Segments.Select(segment => segment.AudioSha256), third.Segments.Select(segment => segment.AudioSha256));
        Assert.Equal((10, true), (third.Segments[1].Seed!.Value, third.Segments[1].Reused));

        // A take of a later revision is as good, and the next regeneration of another paragraph keeps the choice.
        var fourth = await ChooseAsync(store, script, profile, third, "forward", takes: [new(target.ParagraphId, second.Segments[1].Id)]);
        var fifth = await ChooseAsync(store, script, profile, fourth, "other", again: [first.Segments[0].ParagraphId]);
        Assert.Equal(second.Segments[1].AudioSha256, fifth.Segments[1].AudioSha256);
        Assert.Equal(14, fifth.Segments[0].Seed);
    }

    [Fact]
    public async Task A_first_narration_takes_a_seed_for_one_paragraph()
    {
        using var store = new Sandbox(migrated);
        var script = await store.SeedAsync(approve: true);
        var paragraph = script.Input.Document.Sections[2].Paragraphs[0].Id;
        var (_, _, first) = await NarrateAsync(store, script, [new(paragraph, 0)]);

        Assert.Equal([10, 10, 0, 10], first.Segments.Select(segment => segment.Seed!.Value));
    }

    [Fact]
    public async Task A_choice_that_does_not_fit_the_paragraph_is_refused_before_the_job()
    {
        using var store = new Sandbox(migrated);
        var (script, profile, first) = await NarrateAsync(store);
        var service = store.OpenNarration();
        var (one, two) = (first.Segments[0], first.Segments[1]);
        var kokoro = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1m), "kokoro", Ct);
        async Task RefusedAsync(string code, EnqueueNarrationRequest input) => Assert.Equal(code,
            (await Assert.ThrowsAsync<ProductionRequestException>(async () => await service.PreviewJobAsync(script.ProjectId, input, Ct))).Code);
        var plain = new EnqueueNarrationRequest(script.Id, profile.Id, first.Id);

        await RefusedAsync("invalid_narration_paragraph", plain with { Seeds = [new(one.ParagraphId, 1), new(one.ParagraphId, 2)] });
        await RefusedAsync("invalid_narration_paragraph", plain with { Seeds = [new(one.ParagraphId, 1)], Takes = [new(one.ParagraphId, one.Id)] });
        await RefusedAsync("invalid_narration_paragraph", plain with { RegenerateParagraphIds = [one.ParagraphId], Takes = [new(one.ParagraphId, one.Id)] });
        await RefusedAsync("invalid_narration_paragraph", plain with { Seeds = [new(Guid.NewGuid(), 1)] });
        await RefusedAsync("invalid_narration_seed", plain with { Seeds = [new(one.ParagraphId, -1)] });
        await RefusedAsync("narration_take_not_found", plain with { Takes = [new(one.ParagraphId, Guid.NewGuid())] });
        await RefusedAsync("narration_take_mismatch", plain with { Takes = [new(one.ParagraphId, two.Id)] });
        await RefusedAsync("narration_take_current", plain with { Takes = [new(one.ParagraphId, one.Id)] });
        await RefusedAsync("narration_option_unsupported", plain with { ProfileId = kokoro.Id, Seeds = [new(one.ParagraphId, 1)] });
        await RefusedAsync("regeneration_base_required", plain with { ProfileId = kokoro.Id, Takes = [new(one.ParagraphId, one.Id)] });
        await RefusedAsync("regeneration_selection_required", plain with { Seeds = [], Takes = [] });

        var preview = await service.PreviewJobAsync(script.ProjectId, plain with { Seeds = [new(one.ParagraphId, 5)] }, Ct);
        Assert.Equal((1, 3, 1), (preview.RequestedRegenerationCount, preview.EstimatedReusedCount, preview.EstimatedRenderCount));
    }

    /// <summary>The queue is told only what will be spoken, and a take whose file is gone fails instead of becoming another audio.</summary>
    [Fact]
    public async Task A_chosen_take_speaks_nothing_and_its_missing_file_stops_the_job()
    {
        using var store = new Sandbox(migrated);
        var (script, profile, first) = await NarrateAsync(store);
        var service = store.OpenNarration();
        var target = first.Segments[1];
        var second = await ChooseAsync(store, script, profile, first, "again", seeds: [new(target.ParagraphId, 77)]);
        var job = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, second.Id, Takes: [new(target.ParagraphId, target.Id)]), "back", Ct);
        await using (var db = store.OpenDb())
            Assert.Empty((await NarrationService.TextsToSpeakAsync(db, job.Id, Ct))!);

        File.Delete(Path.Combine(store.Paths.Root, "production", "narration", "audio", target.AudioSha256 + ".wav"));
        await store.SetStatusAsync(job.Id, JobStatus.Running);
        await Assert.ThrowsAsync<InvalidDataException>(() => store.OpenNarration().ProcessJobAsync(job.Id, Ct));
        Assert.Equal(second.Id, (await service.GetAsync(script.ProjectId, Ct)).CurrentRevisionId);
    }

    /// <summary>A database from before the takes gets the two columns, keeps its narrations and can already go back in them.</summary>
    [Fact]
    public async Task Narrations_of_an_old_database_have_takes()
    {
        using var store = new Sandbox(migrated);
        var (script, profile, first) = await NarrateAsync(store);
        var target = first.Segments[1].ParagraphId;
        var second = await ChooseAsync(store, script, profile, first, "again", again: [target]);
        await using (var db = store.OpenDb()) await db.GetService<IMigrator>().MigrateAsync(BeforeTakes);
        await Assert.ThrowsAnyAsync<Microsoft.Data.Sqlite.SqliteException>(() => store.ExecuteAsync("SELECT Seed FROM NarrationSegments"));

        // The copy the server makes before a migration has its own tests (EditorActivityTests).
        await using (var db = store.OpenDb()) await db.Database.MigrateAsync(Ct);

        var takes = (await store.OpenNarration().GetTakesAsync(script.ProjectId, second.Id, Ct))[1].Takes;
        // The seed was not saved: it is the one every new paragraph of that revision had.
        Assert.Equal([(1, 10, false), (2, 11, true)], takes.Select(take => (take.RevisionNumber, take.Seed!.Value, take.Current)));
        var third = await ChooseAsync(store, script, profile, second, "back", takes: [new(target, takes[0].SegmentId)]);
        Assert.Equal(first.Segments.Select(segment => segment.AudioSha256), third.Segments.Select(segment => segment.AudioSha256));
    }

    private static bool[] Changed(NarrationRevisionDetail before, NarrationRevisionDetail after) =>
        [.. before.Segments.Zip(after.Segments, (one, other) => one.AudioSha256 != other.AudioSha256)];

    /// <summary>A narration of four paragraphs by a voice of the card, with seed 10.</summary>
    private static async Task<(SeededScript Script, NarrationVoiceProfile Profile, NarrationRevisionDetail First)> NarrateAsync(Sandbox store,
        SeededScript? seeded = null, IReadOnlyList<NarrationSeedChoice>? seeds = null)
    {
        var script = seeded ?? await store.SeedAsync(approve: true);
        var profile = await store.OpenNarration().CreateProfileAsync(script.ProjectId,
            new(script.Id, "voxcpm2-test", "voxcpm2:test", 1m, "en-us", Seed: 10), "profile", Ct);
        return (script, profile, await ChooseAsync(store, script, profile, null, "first", seeds: seeds));
    }

    private static async Task<NarrationRevisionDetail> ChooseAsync(Sandbox store, SeededScript script, NarrationVoiceProfile profile,
        NarrationRevisionDetail? from, string key, Guid[]? again = null, IReadOnlyList<NarrationSeedChoice>? seeds = null, IReadOnlyList<NarrationTakeChoice>? takes = null)
    {
        var service = store.OpenNarration();
        var job = await service.EnqueueAsync(script.ProjectId, new(script.Id, profile.Id, from?.Id, again, Seeds: seeds, Takes: takes), key, Ct);
        await store.ProcessAsync(job.Id);
        return (await service.GetAsync(script.ProjectId, Ct)).CurrentRevision!;
    }
}
