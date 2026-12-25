using System.Text.Json;
using ClipForge.Core.Animation;
using ClipForge.Core.Editing;
using ClipForge.Core.Tests.Animation;

namespace ClipForge.Core.Tests;

/// <summary>
/// clipforge.sequence-document v5 (graphics track, F5 overlay mode): v1–v4 stay byte-identical, v5 exists only with items,
/// and every graphics validation error carries its stable code.
/// </summary>
public sealed class SequenceGraphicsTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "source.mp4", "hash", 0, 4_000_000,
        [new(0, "video", new(1, 15_360), 0, 61_440, null), new(1, "audio", new(1, 48_000), 0, 192_000, 48_000)]);
    private static readonly Guid AnimationProject = Guid.NewGuid();
    private static readonly Guid AnimationRevision = Guid.NewGuid();
    private static readonly SequenceGraphicsOverlay Overlay = new(Guid.NewGuid(), new string('a', 64), 1234);

    [Fact]
    public void V1_document_without_graphics_keeps_its_bytes_and_v5_round_trips_back_to_them()
    {
        var v1 = V1();
        var before = Serialize(v1);
        Assert.Equal(before, Serialize(SequenceGraphics.Project(v1, v1.Name, null)));
        Assert.DoesNotContain("graphics", before, StringComparison.Ordinal);

        var item = Item(Guid.NewGuid(), from: 10, to: 40, start: 15);
        var v5 = SequenceGraphics.Project(v1, v1.Name, [item]);
        Assert.Equal(SequenceGraphics.DocumentVersion, v5.Version);
        Assert.Equal(1, v5.Graphics!.BaseVersion);
        Assert.Equal(1, v5.BaseVersion);
        var track = Assert.Single(v5.Tracks, t => t.Id == SequenceGraphics.TrackId);
        Assert.Equal(("graphics", "frame"), (track.Kind, track.Unit));
        // Composition order: right after the last video track, before audio and captions.
        Assert.Equal(v5.Tracks.ToList().FindLastIndex(t => t.Kind == "video") + 1, v5.Tracks.ToList().IndexOf(track));
        Assert.Equal((15L, 45L), (track.Items[0].Start, track.Items[0].End));

        var parsed = JsonSerializer.Deserialize<SequenceDocument>(Serialize(v5), Json)!;
        Assert.Equal(item, parsed.Graphics!.Items[0]);
        Assert.Equal(before, Serialize(SequenceGraphics.Project(parsed, v1.Name, [])));
    }

    [Fact]
    public void Graphics_over_a_v4_broll_projection_keep_both_base_versions_and_strip_back_to_v4()
    {
        var v1 = V1();
        var asset = new SequenceBrollAsset("a1", new(new string('b', 64), "png", 10, 1080, 1920, null),
            new("T", "C", "L", "A", new DateOnly(2026, 12, 1), null, null, null, []));
        var v4 = SequenceBroll.Project(v1, v1.Name, [new(Guid.NewGuid(), 0, 30, asset)]);
        var v4Bytes = Serialize(v4);
        var v5 = SequenceGraphics.Project(v4, v4.Name, [Item(Guid.NewGuid(), 0, 30, 30)]);
        Assert.Equal((5, 4, 1, 1), (v5.Version, v5.Graphics!.BaseVersion, v5.Broll!.BaseVersion, v5.BaseVersion));
        var ids = v5.Tracks.Select(t => t.Id).ToList();
        Assert.True(ids.IndexOf(SequenceGraphics.TrackId) == ids.IndexOf(SequenceBroll.TrackId) + 1, "gráficos acima do B-roll");
        Assert.Equal(v4Bytes, Serialize(SequenceGraphics.Strip(v5)));

        // Removing the B-roll under the graphics keeps v5 with a v1 base; removing both returns v1 bytes.
        var noBroll = SequenceBroll.Project(v5, v5.Name, []);
        Assert.Equal((5, 1), (noBroll.Version, noBroll.Graphics!.BaseVersion));
        Assert.Null(noBroll.Broll);
        Assert.Equal(Serialize(v1), Serialize(SequenceGraphics.Project(noBroll, noBroll.Name, null)));
    }

    [Fact]
    public void Assembly_keeps_graphics_on_the_absolute_grid_across_segment_edits()
    {
        var first = SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "A", 0, 2, null, []), 0, true, true);
        var second = SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "B", 2, 4, null, []), 60, true, true);
        var basis = new SequenceAssembly(120, SequenceAssembler.DefaultTracks, [first, second]);
        var id = Guid.NewGuid();
        var withGraphics = Apply(basis, Put(id, from: 0, to: 30, start: 50));
        var moved = Apply(withGraphics, new MoveSegment(second.Input.Id, 70));
        Assert.Equal((50L, 80L), (moved.Graphics![0].StartFrame, moved.Graphics[0].EndFrame));

        var document = SequenceAssembler.Project(V1(), "Montagem", moved);
        Assert.Equal((5, 2), (document.Version, document.Graphics!.BaseVersion));
        Assert.Equal(2, document.BaseVersion);

        // A delete that would leave the item past the end of the sequence is refused, never moved.
        var tail = Apply(basis, Put(id, 0, 30, 90));
        var error = Assert.Throws<AssemblyOperationException>(() => Apply(tail, new DeleteSegment(second.Input.Id, "close")));
        Assert.Contains(SequenceGraphics.PositionInvalid, error.Message, StringComparison.Ordinal);
        var removed = Apply(withGraphics, new DeleteGraphics(id));
        Assert.Empty(removed.Graphics!);
        Assert.Equal(2, SequenceAssembler.Project(V1(), "Montagem", removed).Version);
    }

    public static TheoryData<string, AssemblyOperation[], SequenceGraphicsSource?> InvalidBatches()
    {
        var id = Guid.NewGuid();
        var other = Guid.NewGuid();
        var source = Source30(0, 30);
        return new()
        {
            { SequenceGraphics.IdInvalid, [Put(Guid.Empty, 0, 30, 0)], source },
            { SequenceGraphics.RevisionNotFound, [Put(id, 0, 30, 0)], null },
            { SequenceGraphics.RevisionNotFound, [Put(id, 0, 30, 0)], source with { AnimationRevisionId = Guid.NewGuid() } },
            { SequenceGraphics.FpsMismatch, [Put(id, 0, 30, 0)], source with { Fps = 60 } },
            // Said before the missing overlay: rendering one would not help.
            { SequenceGraphics.SizeMismatch, [Put(id, 0, 20, 0)], source with { Format = "horizontal" } },
            { SequenceGraphics.RangeInvalid, [Put(id, 30, 30, 0)], source },
            { SequenceGraphics.RangeInvalid, [Put(id, 0, 400, 0)], source with { OverlayEndFrame = 400 } },
            { SequenceGraphics.OverlayMissing, [Put(id, 0, 20, 0)], source },
            { SequenceGraphics.OpacityInvalid, [Put(id, 0, 30, 0) with { Opacity = 0 }], source },
            { SequenceGraphics.OpacityInvalid, [Put(id, 0, 30, 0) with { Opacity = 1.5 }], source },
            { SequenceGraphics.PositionInvalid, [Put(id, 0, 30, -1)], source },
            { SequenceGraphics.PositionInvalid, [Put(id, 0, 30, 100)], source },
            { SequenceGraphics.Overlap, [Put(id, 0, 30, 0), Put(other, 0, 30, 29)], source },
            { SequenceGraphics.NotFound, [new DeleteGraphics(id)], source },
        };
    }

    [Theory]
    [MemberData(nameof(InvalidBatches))]
    public void Invalid_graphics_operations_fail_at_their_index_with_a_stable_code(string code, AssemblyOperation[] batch,
        SequenceGraphicsSource? source)
    {
        var basis = new SequenceAssembly(120, SequenceAssembler.DefaultTracks, []);
        var sources = new Dictionary<int, SequenceGraphicsSource>();
        if (source is not null)
            for (var index = 0; index < batch.Length; index++) sources[index] = source;
        var error = Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(basis, batch, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), graphicsSources: sources));
        Assert.EndsWith($"({code})", error.Message, StringComparison.Ordinal);
        Assert.Equal(batch.Length - 1, error.Index);
    }

    /// <summary>The overlay covers the screen exactly, so only an animation of the same format enters.</summary>
    [Fact]
    public void A_horizontal_sequence_takes_a_horizontal_overlay_and_says_the_two_sizes_when_it_refuses()
    {
        var put = Put(Guid.NewGuid(), 0, 30, 0);
        var basis = new SequenceAssembly(120, SequenceAssembler.DefaultTracks, [], Format: "horizontal");
        Assert.Equal(put.Id, Assert.Single(Change("horizontal").Graphics!).Id);
        var error = Assert.Throws<AssemblyOperationException>(() => Change(null));
        Assert.StartsWith("A animação é vertical (1080 × 1920) e a sequência é deitada (1920 × 1080).", error.Message, StringComparison.Ordinal);

        SequenceAssembly Change(string? format) => SequenceAssembler.Apply(basis, [put], true, new Dictionary<int, AssemblySegment>(),
            new Dictionary<int, AssemblyTranscript>(), graphicsSources: new Dictionary<int, SequenceGraphicsSource> { [0] = Source30(0, 30) with { Format = format } });
    }

    [Fact]
    public void Track_limit_and_default_opacity_are_enforced_and_never_written()
    {
        var basis = new SequenceAssembly(5400, SequenceAssembler.DefaultTracks, []);
        var batch = Enumerable.Range(0, SequenceGraphics.MaxItems + 1).Select(index => (AssemblyOperation)Put(Guid.NewGuid(), 0, 30, index * 30)).ToArray();
        var sources = Enumerable.Range(0, batch.Length).ToDictionary(index => index, _ => Source30(0, 30));
        var error = Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(basis, batch, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), graphicsSources: sources));
        Assert.EndsWith($"({SequenceGraphics.Limit})", error.Message, StringComparison.Ordinal);

        var one = Apply(basis, Put(Guid.NewGuid(), 0, 30, 0) with { Opacity = 1 });
        Assert.Null(one.Graphics![0].Opacity);
        var json = Serialize(SequenceAssembler.Project(V1(), "x", one));
        Assert.DoesNotContain("opacity", json, StringComparison.Ordinal);
        var half = Apply(basis, Put(Guid.NewGuid(), 0, 30, 0) with { Opacity = .5 });
        Assert.Contains("\"opacity\":0.5", Serialize(SequenceAssembler.Project(V1(), "x", half)), StringComparison.Ordinal);
    }

    [Fact]
    public void Overlay_check_refuses_bad_ranges_audio_and_entries_without_alpha()
    {
        var composition = Validate("template-and-layers.json");
        var manifest = AnimationFixtures.DefaultContext.Manifest;
        Assert.Contains(AnimationOverlay.Check(composition, manifest, 0, 181), issue => issue.Code == AnimationOverlay.RangeInvalid);
        Assert.Contains(AnimationOverlay.Check(composition, manifest, 10, 10), issue => issue.Code == AnimationOverlay.RangeInvalid);
        // The fixture manifest declares no alpha entry: the template scene and the solid layer are refused by path.
        Assert.Equal(["/scenes/0/template"], AnimationOverlay.Check(composition, manifest, 0, 60).Select(issue => issue.Path));
        Assert.Equal(["/scenes/1/layers/0/element", "/scenes/1/layers/1/element"],
            AnimationOverlay.Check(composition, manifest, 60, 180).Select(issue => issue.Path));

        var withText = Alpha(manifest, "basic.text");
        // Layer 0 (basic.solid) still blocks [60, 180); a range where only the text is drawn would need the solid gone.
        Assert.Equal(["/scenes/1/layers/0/element"], AnimationOverlay.Check(composition, withText, 60, 180).Select(issue => issue.Path));
        Assert.Empty(AnimationOverlay.Check(composition, Alpha(withText, "basic.solid"), 60, 180));

        var narrated = Validate("v2-full-audio-word-timed.json");
        Assert.Contains(AnimationOverlay.Check(narrated, manifest, 0, 30), issue => issue.Code == AnimationOverlay.AudioNotAllowed);
        Assert.Contains(AnimationOverlay.Check(composition with { Fps = 60 }, manifest, 0, 30), issue => issue.Code == AnimationOverlay.FpsMismatch);
    }

    [Fact]
    public void Overlay_plan_shifts_the_static_chunks_to_the_range()
    {
        var plan = AnimationRenderPlan.ForRange(100, 1000);
        Assert.Equal(3, plan.Workers);
        Assert.Equal([(100, 400, 0), (400, 700, 1), (700, 1000, 2)], plan.Chunks.Select(chunk => (chunk.StartFrame, chunk.EndFrame, chunk.Worker)));
        Assert.Equal(AnimationRenderPlan.ForVideo(900).Chunks.Select(chunk => chunk.EndFrame - chunk.StartFrame),
            plan.Chunks.Select(chunk => chunk.EndFrame - chunk.StartFrame));
        Assert.Throws<ArgumentOutOfRangeException>(() => AnimationRenderPlan.ForRange(10, 10));
        Assert.Equal(AnimationRenderCapture.ForProfile(AnimationRenderProfiles.Frame), AnimationRenderCapture.ForProfile(AnimationRenderProfiles.Overlay));
    }

    private static AnimationComposition Validate(string document) =>
        AnimationDocumentValidator.Validate(File.ReadAllBytes(AnimationFixtures.FullPath("documents", "valid", document)),
            AnimationFixtures.DefaultContext).Composition!;

    private static AnimationManifest Alpha(AnimationManifest manifest, string element) => manifest with
    {
        Elements = manifest.Elements.Select(entry => entry.Id == element
            ? entry with { Constraints = entry.Constraints with { Alpha = true } } : entry).ToArray()
    };

    private static SequenceAssembly Apply(SequenceAssembly basis, params AssemblyOperation[] commands) =>
        SequenceAssembler.Apply(basis, commands, true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(),
            graphicsSources: Enumerable.Range(0, commands.Length).Where(index => commands[index] is PutGraphics)
                .ToDictionary(index => index, index => Source30(((PutGraphics)commands[index]).FromFrame, ((PutGraphics)commands[index]).ToFrame)));

    private static PutGraphics Put(Guid id, int from, int to, long start) =>
        new(id, AnimationProject, AnimationRevision, from, to, start);

    private static SequenceGraphicsSource Source30(int from, int to) =>
        new(AnimationProject, AnimationRevision, new string('d', 64), 30, 300, from, to, Overlay);

    private static SequenceGraphicsItem Item(Guid id, int from, int to, long start) =>
        new(id, AnimationProject, AnimationRevision, new string('d', 64), from, to, start, start + to - from, Overlay);

    private static SequenceDocument V1() => SequenceProjection.Build(Guid.NewGuid(), "Original", Source,
        [new(Guid.NewGuid(), null, null, "source.mp4", 0, 4, null, [])]);

    private static string Serialize(SequenceDocument document) => JsonSerializer.Serialize(document, Json);
}
