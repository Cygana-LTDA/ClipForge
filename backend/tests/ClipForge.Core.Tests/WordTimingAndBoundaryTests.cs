using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class WordTimingAndBoundaryTests
{
    [Fact]
    public async Task Word_indexes_map_exactly_to_measured_timestamps()
    {
        var snapshot = await ReadCurrent();

        var timestamps = WordTimestampMapper.Map(snapshot, new(3, 14));

        Assert.Equal(new TimestampRange(4, 13.3), timestamps);
    }

    [Fact]
    public async Task Inverted_and_nonexistent_indexes_are_rejected_instead_of_clamped()
    {
        var snapshot = await ReadCurrent();

        Assert.Throws<ArgumentOutOfRangeException>(() => WordTimestampMapper.Map(snapshot, new(4, 3)));
        Assert.Throws<ArgumentOutOfRangeException>(() => WordTimestampMapper.Map(snapshot, new(-1, 3)));
        Assert.Throws<ArgumentOutOfRangeException>(() => WordTimestampMapper.Map(snapshot, new(0, 19)));
    }

    [Fact]
    public async Task Range_from_another_chunk_is_rejected()
    {
        var snapshot = await ReadCurrent();
        var chunk = new TranscriptChunker().Chunk(snapshot, new(10, 4, 100, 2, 0.6))[0];

        var error = Assert.Throws<ArgumentException>(() =>
            WordTimestampMapper.Map(snapshot, new(3, 14), chunk));

        Assert.Contains("janela", error.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Boundary_refinement_expands_to_sentence_boundaries()
    {
        var snapshot = await ReadCurrent();

        var refined = new BoundaryRefiner().Refine(snapshot, new(4, 12));

        Assert.Equal(new WordRange(3, 14), refined);
        Assert.Equal(new TimestampRange(4, 13.3), WordTimestampMapper.Map(snapshot, refined));
    }

    [Fact]
    public async Task Boundary_refinement_is_idempotent()
    {
        var snapshot = await ReadCurrent();
        var refiner = new BoundaryRefiner();

        var once = refiner.Refine(snapshot, new(4, 12));
        var twice = refiner.Refine(snapshot, once);

        Assert.Equal(once, twice);
    }

    [Fact]
    public void Pauses_are_valid_boundaries_even_without_punctuation()
    {
        var snapshot = Snapshot([
            Word(0, 0, 0.5, "first"),
            Word(1, 0.6, 1, "thought"),
            Word(2, 2, 2.4, "second"),
            Word(3, 2.5, 3, "thought")]);

        var refined = new BoundaryRefiner().Refine(snapshot, new(2, 3));

        Assert.Equal(new WordRange(2, 3), refined);
    }

    private static TranscriptWordSnapshot Word(int index, double start, double end, string text) =>
        new(index, start, end, text, 1);

    private static TranscriptSnapshot Snapshot(IReadOnlyList<TranscriptWordSnapshot> words) =>
        new(1, "en", words[^1].EndSeconds, [], words, "hash", true, null);

    private static async Task<TranscriptSnapshot> ReadCurrent()
    {
        var path = TranscriptSnapshotReaderTests.Fixture("transcript-current.json");
        return await new TranscriptSnapshotReader().ReadAsync(await TranscriptSnapshotReaderTests.CurrentSource(path));
    }
}
