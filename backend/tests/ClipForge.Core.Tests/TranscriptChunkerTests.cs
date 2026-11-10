using System.Text.Json;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class TranscriptChunkerTests
{
    [Fact]
    public void Default_window_is_calibrated_to_the_candidate_duration_budget()
    {
        var options = new TranscriptChunkingOptions();

        Assert.Equal(120, options.MaximumDurationSeconds);
        Assert.Equal(45, options.OverlapSeconds);
        Assert.True(options.MaximumDurationSeconds > options.OverlapSeconds);
    }

    [Fact]
    public async Task Overlap_and_global_indexes_match_the_golden_file()
    {
        var snapshot = await ReadCurrent();
        var chunks = new TranscriptChunker().Chunk(snapshot, GoldenOptions());
        var projection = chunks.Select((chunk, index) => new GoldenChunk(
            chunk.Index,
            chunk.StartWordIndex,
            chunk.EndWordIndex,
            index == 0
                ? []
                : chunks[index - 1].Words.Select(word => word.Index)
                    .Intersect(chunk.Words.Select(word => word.Index)).ToArray())).ToArray();
        var actual = JsonSerializer.Serialize(projection, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = true
        }).ReplaceLineEndings("\n") + "\n";
        var expected = (await File.ReadAllTextAsync(
            TranscriptSnapshotReaderTests.Fixture("chunking-overlap.golden.json"))).ReplaceLineEndings("\n");

        Assert.Equal(expected, actual);
    }

    [Fact]
    public async Task Story_that_crosses_the_first_window_is_complete_in_the_second()
    {
        var snapshot = await ReadCurrent();
        var chunks = new TranscriptChunker().Chunk(snapshot, GoldenOptions());

        Assert.Equal(new WordRange(0, 8), chunks[0].WordRange);
        Assert.Equal(new WordRange(3, 14), chunks[1].WordRange);
        Assert.Equal(
            "The stranded hiker found a light. That signal brought rescuers before dawn.",
            string.Join(' ', chunks[1].Words.Select(word => word.Text)));
    }

    [Fact]
    public async Task Every_chunk_respects_duration_and_token_budgets()
    {
        var snapshot = await ReadCurrent();
        var options = GoldenOptions();
        var chunks = new TranscriptChunker().Chunk(snapshot, options);

        Assert.All(chunks, chunk =>
        {
            Assert.True(chunk.EndSeconds - chunk.StartSeconds <= options.MaximumDurationSeconds);
            Assert.True(chunk.EstimatedTokens <= options.MaximumEstimatedTokens);
            Assert.Equal(chunk.StartWordIndex, chunk.Words[0].Index);
            Assert.Equal(chunk.EndWordIndex, chunk.Words[^1].Index);
        });
    }

    [Fact]
    public async Task Tiny_token_budget_still_progresses_without_losing_words()
    {
        var snapshot = await ReadCurrent();
        var chunks = new TranscriptChunker().Chunk(snapshot, new(
            MaximumDurationSeconds: 10,
            OverlapSeconds: 0,
            MaximumEstimatedTokens: 2,
            BoundarySearchWords: 0));

        Assert.True(chunks.Count > 5);
        Assert.Equal(0, chunks[0].StartWordIndex);
        Assert.Equal(18, chunks[^1].EndWordIndex);
        Assert.Equal(Enumerable.Range(0, 19), chunks.SelectMany(chunk => chunk.Words).Select(word => word.Index).Distinct());
    }

    [Fact]
    public async Task Incompatible_legacy_transcript_cannot_be_chunked()
    {
        var source = new TranscriptRevisionSource(
            1, TranscriptSnapshotReaderTests.Fixture("transcript-legacy.json"), 19, 0, false);
        var snapshot = await new TranscriptSnapshotReader().ReadAsync(source);

        Assert.Throws<TranscriptIncompatibleException>(() => new TranscriptChunker().Chunk(snapshot));
    }

    [Fact]
    public void Configuration_fingerprint_is_stable_and_changes_with_overlap()
    {
        var first = GoldenOptions();
        var equivalent = GoldenOptions();
        var changed = GoldenOptions() with { OverlapSeconds = 3 };

        Assert.Equal(first.Fingerprint(), equivalent.Fingerprint());
        Assert.NotEqual(first.Fingerprint(), changed.Fingerprint());
        Assert.Equal(64, first.Fingerprint().Length);
    }

    [Theory]
    [InlineData(0, 0)]
    [InlineData(10, 10)]
    [InlineData(10, -1)]
    public async Task Invalid_window_options_are_rejected(double duration, double overlap)
    {
        var snapshot = await ReadCurrent();
        var options = new TranscriptChunkingOptions(duration, overlap, 100, 2);

        Assert.Throws<ArgumentOutOfRangeException>(() => new TranscriptChunker().Chunk(snapshot, options));
    }

    private static TranscriptChunkingOptions GoldenOptions() => new(
        MaximumDurationSeconds: 10,
        OverlapSeconds: 4,
        MaximumEstimatedTokens: 100,
        BoundarySearchWords: 2,
        MinimumWindowFillRatio: 0.6);

    private static async Task<TranscriptSnapshot> ReadCurrent()
    {
        var path = TranscriptSnapshotReaderTests.Fixture("transcript-current.json");
        return await new TranscriptSnapshotReader().ReadAsync(await TranscriptSnapshotReaderTests.CurrentSource(path));
    }

    private sealed record GoldenChunk(
        int Index,
        int StartWordIndex,
        int EndWordIndex,
        IReadOnlyList<int> OverlapWithPrevious);
}
