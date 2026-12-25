using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>The music in the clip in one request (docs/index.html#montagem-clipe).</summary>
public sealed class SequenceMontageMusicTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "rua.mp4", new string('a', 64), 0, 20_000_000,
        [new(0, "video", new(1, 90_000), 0, 1_800_000, null), new(1, "audio", new(1, 48_000), 0, 960_000, 48_000)]);
    private static readonly AssemblyTranscript Words = new(Guid.NewGuid(), "words", [new(0, .5m, 1, "um"), new(1, 4.5m, 5, "dois")]);
    private static readonly SequenceMusicAsset Track = new("tema", new(new string('b', 64), "wav", 1, 10 * 48_000, -16),
        new("Tema", "Teste", "Uso de teste", "Sintético", new(2026, 12, 24), null, null, null, []));
    private static readonly MontageContext Context = new(Guid.NewGuid(), Source, 1920, 1080, null, Track);

    // Two pieces cut by seconds and without captions: 3 s of clip.
    private static ClipMontage Montage(MontageMusic? music, bool transcript = false) => new(SequenceMontage.Contract, 1,
        Guid.Parse("4ac2a75c-6c65-44d2-9a4c-0a5f4be6a111"), null, "Clipe", null, transcript ? new(Words.RevisionId, Words.ContentHash) : null,
        [new(null, 0, 2, null, null, null, null), new(null, 4, 5, null, null, null, null)], null, null, null, Music: music);

    [Fact]
    public void WithoutMusicTheRequestAndTheDocumentKeepTheirBytes()
    {
        // The hash of a saved request covers this JSON.
        Assert.DoesNotContain("music", JsonSerializer.Serialize(Montage(null), Json));
        Assert.DoesNotContain("music", JsonSerializer.Serialize(SequenceMontage.Compile(Montage(null), Context).Document, Json));
        // A piece by seconds gets no transcript just because the document names one.
        var plain = SequenceMontage.Compile(Montage(new("tema", -6), true), Context with { Transcript = Words }).Document;
        Assert.All(plain.Segments, segment => Assert.Null(segment.Transcript));
    }

    [Fact]
    public void TheMusicGoesUnderTheWholeClipOrWhereTheRequestSaysAndFollowsTheWords()
    {
        var whole = SequenceMontage.Compile(Montage(new("tema", -6)), Context).Document.Assembly!.Music;
        Assert.Equal(new MusicBed("tema", 0, 90, 0, -6, 0, 0), whole);

        var assembly = SequenceMontage.Compile(Montage(new("tema", -6, 1, 2.5m, 3, 15, 30, 12, true), true), Context with { Transcript = Words }).Document.Assembly!;
        Assert.Equal(new MusicBed("tema", 30, 75, 3, -6, 15, 30, 12, true), assembly.Music);
        // «dois» is at 4.5 s of the original and at 2.5 s of the clip, where the music has already ended.
        Assert.Empty(SequenceMusic.Speech(assembly, new Dictionary<Guid, AssemblyTranscript> { [Words.RevisionId] = Words }).Where(region => region.StartSeconds > 2.6));
        Assert.NotEmpty(SequenceMusic.Speech(assembly, new Dictionary<Guid, AssemblyTranscript> { [Words.RevisionId] = Words }));
    }

    [Theory]
    [InlineData(null, -6d, null, null, "music", "assetId")]
    [InlineData("tema", null, null, null, "music", "gainDb")]
    [InlineData("tema", -6d, 4, null, "music", "3 s")]
    [InlineData("tema", -6d, null, 12d, "music.duckDb", "transcript")]
    [InlineData("tema", -90d, null, null, "music", "gainDb")]
    [InlineData("outra", -6d, null, null, "music", "acervo")]
    public void WhatIsWrongNamesTheFieldAndWhatToWrite(string? asset, double? gain, int? end, double? duck, string field, string says)
    {
        var problem = Assert.Single(Assert.Throws<MontageException>(() =>
            SequenceMontage.Compile(Montage(new(asset, gain, EndSeconds: end, DuckDb: duck)), Context)).Problems);
        Assert.Equal(field, problem.Field);
        Assert.Contains(says, problem.Message);
    }
}
