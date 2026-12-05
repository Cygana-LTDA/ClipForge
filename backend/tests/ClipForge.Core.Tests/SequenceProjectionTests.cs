using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceProjectionTests
{
    [Fact]
    public void ProjectsIndependentClocksAndKeepsSegmentIdentitiesAcrossReordering()
    {
        var source = new SequenceSource(Guid.NewGuid(), "stream.mp4", "hash", 500_000, 2_000_000,
            [new(0, "video", new(1, 90_000), 45_000, 180_000, null),
                new(1, "audio", new(1, 44_100), 24_255, 80_000, 44_100)]);
        var first = new SequenceSegmentInput(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), "Primeiro", 0m, 0.0625m,
            null, [new("cue", 0.01m, 0.012m, "Olá")]);
        var second = new SequenceSegmentInput(Guid.NewGuid(), null, null, "Segundo", 0.1m, 0.2m, null, []);
        var id = Guid.NewGuid();

        var document = SequenceProjection.Build(id, "Montagem", source, [first, second]);

        Assert.Equal(5, document.DurationFrames);
        Assert.Equal((0L, 2L), (document.Segments[0].StartFrame, document.Segments[0].EndFrame));
        Assert.Equal((2L, 5L), (document.Segments[1].StartFrame, document.Segments[1].EndFrame));
        var audio = document.Tracks.Single(track => track.Kind == "audio");
        Assert.Equal("sample", audio.Unit);
        Assert.Equal((2400L, 3000L), (audio.Items[0].Start, audio.Items[0].End));
        Assert.Equal(new(1, 24_255, 24_807), audio.Items[0].Source);
        Assert.Equal((3200L, 8000L), (audio.Items[1].Start, audio.Items[1].End));
        var video = document.Tracks.Single(track => track.Kind == "video");
        Assert.Equal(new(0, 54_000, 63_000), video.Items[1].Source);
        var cue = Assert.Single(document.Tracks.Single(track => track.Kind == "captions").Items);
        Assert.Equal((0L, 1L, "Olá"), (cue.Start, cue.End, cue.Text));

        var reordered = SequenceProjection.Build(id, "Reordenado", source, [second, first]);
        Assert.Equal(video.Items[0].Id, reordered.Tracks[0].Items[1].Id);
        Assert.Equal(cue.Id, reordered.Tracks[2].Items[0].Id);
        Assert.Equal((3L, 4L), (reordered.Tracks[2].Items[0].Start, reordered.Tracks[2].Items[0].End));
    }

    [Fact]
    public void KeepsSourceExtentAndLegacyCaptionTailWithinTheTimeline()
    {
        var source = new SequenceSource(Guid.NewGuid(), "stream.mkv", "hash", 0, 1_000_000,
            [new(0, "video", new(1, 1_000), null, null, null)]);
        var segment = new SequenceSegmentInput(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), "Recorte", 0.5m, 1.02m,
            null, [new("tail", 0.5m, 0.5205m, "fim")]);

        var document = SequenceProjection.Build(Guid.NewGuid(), "Montagem", source, [segment]);

        Assert.Equal(16, document.DurationFrames);
        var video = Assert.Single(document.Tracks[0].Items);
        Assert.Equal((0L, 15L, new SequenceSourceRange(0, 500, 1000)), (video.Start, video.End, video.Source));
        Assert.Empty(document.Tracks[1].Items);
        Assert.Equal(document.DurationFrames, Assert.Single(document.Tracks[2].Items).End);
    }
}
