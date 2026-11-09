using System.Security.Cryptography;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class TranscriptSnapshotReaderTests
{
    [Fact]
    public async Task Current_fixture_is_read_with_stable_global_indexes()
    {
        var path = Fixture("transcript-current.json");
        var source = await CurrentSource(path);

        var snapshot = await new TranscriptSnapshotReader().ReadAsync(source);

        Assert.True(snapshot.IsWordAnalysisCompatible);
        Assert.Equal(19, snapshot.Words.Count);
        Assert.Equal(Enumerable.Range(0, 19), snapshot.Words.Select(word => word.Index));
        Assert.Equal("The", snapshot.Words[3].Text);
        Assert.Equal("safely.", snapshot.Words[18].Text);
        Assert.Equal(3, snapshot.Segments[1].FirstWordIndex);
        Assert.Equal(8, snapshot.Segments[1].LastWordIndex);
    }

    [Fact]
    public async Task Legacy_fixture_remains_readable_but_is_marked_incompatible()
    {
        var source = new TranscriptRevisionSource(
            1, Fixture("transcript-legacy.json"), 19, 0, false,
            "Transcrição legada sem timestamps por palavra.");

        var snapshot = await new TranscriptSnapshotReader().ReadAsync(source);

        Assert.False(snapshot.IsWordAnalysisCompatible);
        Assert.Empty(snapshot.Words);
        Assert.Equal(2, snapshot.Segments.Count);
        Assert.Contains("legada", snapshot.IncompatibilityReason, StringComparison.OrdinalIgnoreCase);
        Assert.Throws<TranscriptIncompatibleException>(() => snapshot.EnsureWordAnalysisCompatible());
    }

    [Fact]
    public async Task Missing_words_override_an_incorrect_compatible_flag()
    {
        var source = new TranscriptRevisionSource(1, Fixture("transcript-legacy.json"), 19, 0, true);

        var snapshot = await new TranscriptSnapshotReader().ReadAsync(source);

        Assert.False(snapshot.IsWordAnalysisCompatible);
        Assert.Contains("legada", snapshot.IncompatibilityReason, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Registered_hash_is_verified()
    {
        var source = (await CurrentSource(Fixture("transcript-current.json"))) with { ContentHash = new string('0', 64) };

        var error = await Assert.ThrowsAsync<TranscriptValidationException>(
            () => new TranscriptSnapshotReader().ReadAsync(source));

        Assert.Contains("hash", error.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task Declared_word_count_is_verified()
    {
        var source = (await CurrentSource(Fixture("transcript-current.json"))) with { WordCount = 18 };

        var error = await Assert.ThrowsAsync<TranscriptValidationException>(
            () => new TranscriptSnapshotReader().ReadAsync(source));

        Assert.Contains("18", error.Message);
        Assert.Contains("19", error.Message);
    }

    [Theory]
    [InlineData("{not json", "inválido")]
    [InlineData("{\"duration\":19,\"wordTimestamps\":true,\"segments\":[{\"start\":0,\"end\":2,\"text\":\"bad\",\"words\":[{\"start\":2,\"end\":1,\"text\":\"bad\"}]}]}", "timestamp")]
    [InlineData("{\"duration\":19,\"wordTimestamps\":true,\"segments\":[{\"start\":0,\"end\":2,\"text\":\"bad\",\"words\":[{\"start\":0,\"end\":1,\"text\":\"\"}]}]}", "texto")]
    public async Task Invalid_transcripts_are_rejected(string json, string expectedMessage)
    {
        var path = Path.Combine(Path.GetTempPath(), $"clipforge-core-{Guid.NewGuid():N}.json");
        try
        {
            await File.WriteAllTextAsync(path, json);
            var source = new TranscriptRevisionSource(1, path, 19, 1, true);

            var error = await Assert.ThrowsAsync<TranscriptValidationException>(
                () => new TranscriptSnapshotReader().ReadAsync(source));

            Assert.Contains(expectedMessage, error.Message, StringComparison.OrdinalIgnoreCase);
        }
        finally
        {
            File.Delete(path);
        }
    }

    [Fact]
    public async Task Unsupported_schema_is_rejected_before_file_access()
    {
        var source = new TranscriptRevisionSource(2, "missing.json", 19, 0, false);

        var error = await Assert.ThrowsAsync<TranscriptValidationException>(
            () => new TranscriptSnapshotReader().ReadAsync(source));

        Assert.Contains("schema", error.Message, StringComparison.OrdinalIgnoreCase);
    }

    internal static string Fixture(string name) => Path.Combine(AppContext.BaseDirectory, "Fixtures", name);

    internal static async Task<TranscriptRevisionSource> CurrentSource(string path)
    {
        var hash = Convert.ToHexString(SHA256.HashData(await File.ReadAllBytesAsync(path))).ToLowerInvariant();
        return new(1, path, 19, 19, true, ContentHash: hash);
    }
}
