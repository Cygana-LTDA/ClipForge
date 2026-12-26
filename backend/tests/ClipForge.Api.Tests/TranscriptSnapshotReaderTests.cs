using ClipForge.Api.Services;
using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Tests;

/// <summary>Who opens the file of a revision. What it says is tested with the Core.</summary>
public sealed class TranscriptSnapshotReaderTests
{
    [Fact]
    public async Task A_file_that_cannot_be_read_and_a_revision_refused_before_it_say_different_things()
    {
        var missing = new TranscriptRevisionSource(1, Path.Combine(Path.GetTempPath(), $"clipforge-{Guid.NewGuid():N}.json"), 19, 0, false);
        var error = await Assert.ThrowsAsync<TranscriptValidationException>(() => new TranscriptSnapshotReader().ReadAsync(missing));
        Assert.Equal("Não foi possível ler o JSON da revisão de transcrição.", error.Message);
        Assert.IsType<FileNotFoundException>(error.InnerException);

        // Nothing is opened for a schema that nobody can read.
        error = await Assert.ThrowsAsync<TranscriptValidationException>(() => new TranscriptSnapshotReader().ReadAsync(missing with { SchemaVersion = 2 }));
        Assert.Contains("schema", error.Message);
    }

    [Fact]
    public async Task The_content_of_the_file_reaches_the_core()
    {
        using var folder = new TempFolder("clipforge-transcript-");
        var path = Path.Combine(folder.Path, "transcript.json");
        await File.WriteAllTextAsync(path, """{"language":"pt","duration":1,"wordTimestamps":true,"segments":[{"start":0,"end":1,"text":"oi","words":[{"start":0,"end":1,"text":"oi"}]}]}""");
        var snapshot = await new TranscriptSnapshotReader().ReadAsync(new(1, path, 1, 1, true));
        Assert.Equal(("oi", true), (Assert.Single(snapshot.Words).Text, snapshot.IsWordAnalysisCompatible));
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => new TranscriptSnapshotReader().ReadAsync(new(1, path, 1, 1, true), new CancellationToken(true)));
    }
}
