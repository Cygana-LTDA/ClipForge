using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceFormatTests
{
    private const string Lying = "horizontal";
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly Guid Piece = Guid.NewGuid();
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0, 1_500_000_000,
        [new(0, "video", new(1, 30), 0, 45_000, null), new(1, "audio", new(1, 48_000), 0, 72_000_000, 48_000)]);
    private static readonly SequenceBrollPlacement Film = new(Guid.NewGuid(), 0, 30, new("asset", new(new string('b', 64), "mp4", 1, 1920, 1080, 9),
        new("T", "C", "CC0", "Autorizado", new(2026, 12, 1), null, null, null, [])));
    private static readonly SequenceGraphicsItem Drawing = new(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), new string('c', 64), 0, 30, 0, 30,
        new(Guid.NewGuid(), new string('d', 64), 1));

    private static SequenceDocument Original(string? format) => SequenceProjection.Build(Guid.NewGuid(), "Original", Source,
        [new(Piece, null, null, "Aula", 0, 60, null, [])], format);

    [Fact]
    public void TheVerticalIsNeverWrittenAndTheHorizontalIsVersionSix()
    {
        Assert.Null(SequenceFormat.Stored(null));
        Assert.Null(SequenceFormat.Stored("vertical"));
        Assert.DoesNotContain("format", JsonSerializer.Serialize(Original(null), Json));
        var lying = Original(SequenceFormat.Stored(Lying));
        Assert.Equal((6, 1, 1920, 1080), (lying.Version, lying.BaseVersion, lying.Geometry.Width, lying.Geometry.Height));
        Assert.EndsWith("\"format\":\"horizontal\"}", JsonSerializer.Serialize(lying, Json));
        Assert.Contains("vertical ou horizontal", Assert.Throws<ArgumentException>(() => SequenceFormat.Stored("quadrado")).Message);
    }

    /// <summary>Each layer comes and goes as in the vertical, and what is left is the same document, byte by byte.</summary>
    [Fact]
    public void TheLayersOfAHorizontalDocumentLeaveNoTraceWhenTheyAreRemoved()
    {
        var lying = Original(Lying);
        var film = SequenceBroll.Project(lying, lying.Name, [Film]);
        var both = SequenceGraphics.Project(film, lying.Name, [Drawing]);
        Assert.Equal((6, 1), (film.Version, film.Broll!.BaseVersion));
        Assert.Equal((6, 4, 1), (both.Version, both.Graphics!.BaseVersion, both.BaseVersion));
        Assert.Equal(5, SequenceFormat.Unwrap(both)!.Version);
        Assert.Equal(4, SequenceFormat.Unwrap(film)!.Version);
        Assert.Equal(Text(film), Text(SequenceGraphics.Strip(both)));
        Assert.Equal(Text(lying), Text(SequenceBroll.Project(SequenceGraphics.Strip(both), lying.Name, null)));

        static string Text(SequenceDocument document) => JsonSerializer.Serialize(document, Json);
    }

    [Fact]
    public void AVersionThatContradictsTheFormatIsNotOpened()
    {
        var (standing, lying) = (Original(null), Original(Lying));
        Assert.Same(standing, SequenceFormat.Unwrap(standing));
        Assert.Equal((1, null), (SequenceFormat.Unwrap(lying)!.Version, SequenceFormat.Unwrap(lying)!.Format));
        Assert.All([standing with { Version = 6 }, standing with { Format = Lying }, lying with { Version = 3 }, lying with { Format = "vertical" },
            lying with { Format = "quadrado" }], document => Assert.Null(SequenceFormat.Unwrap(document)));
    }

    [Fact]
    public void TheFirstRevisionChoosesAndTheOthersKeep()
    {
        Assert.Equal(Lying, SequenceFormat.Next(null, Lying));
        Assert.Equal(Lying, SequenceFormat.Next(Original(Lying), null));
        Assert.Equal(Lying, SequenceFormat.Next(Original(Lying), Lying));
        Assert.Null(SequenceFormat.Next(Original(null), "vertical"));
        Assert.Contains("vertical (1080 × 1920), e o formato não muda", Assert.Throws<ArgumentException>(() => SequenceFormat.Next(Original(null), Lying)).Message);
        Assert.Contains("deitada (1920 × 1080)", Assert.Throws<ArgumentException>(() => SequenceFormat.Next(Original(Lying), "vertical")).Message);
    }

    [Fact]
    public void CuttingMovingAndMixingWorkInTheHorizontal()
    {
        var right = Guid.NewGuid();
        var document = Edit(new SplitSegment(Piece, right, 300), new DeleteSegment(Piece, "close"), new TrimSegment(right, 0, 600, null, "close"),
            new SetFade(right, "video", 10, 10), new SetAudioFinish(right, new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, -6)] })),
            new SetTrackMix("audio", new(-3)));
        Assert.Equal((6, 3, Lying, 600L), (document.Version, document.BaseVersion, document.Format, document.DurationFrames));
    }

    [Fact]
    public void WhatStillAssumesTheVerticalScreenIsRefusedWithItsPlaceInTheBatch()
    {
        AssemblyOperation[] refused =
        [
            new SetVideoFinish(Piece, new()), new ZoomSegment(Piece, "in", 10, null, new(.5, .5, .2, .2), 1.2, 6, null),
            new PutBroll(Guid.NewGuid(), "asset", 0, 10, true), new PutGraphics(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), 0, 10, 0),
            new SetCaptions(Piece, true), new PutCaption(Piece, "a", 0, 10, "Oi"), new LayoutCaption(Piece, "a", "Oi", null),
            new WordCaptions(Piece, Guid.NewGuid(), "", 3), new SetTextFinish(Piece, new("Oi")), new PutTitle(Guid.NewGuid(), "Oi", 0, 10, new())
        ];
        foreach (var operation in refused)
        {
            var error = Assert.Throws<AssemblyOperationException>(() => Edit(new SetFade(Piece, "video", 1, 1), operation));
            Assert.Equal(1, error.Index);
            Assert.EndsWith("ainda não funciona no vídeo deitado (1920 × 1080).", error.Message);
        }
        // The list is what the capabilities publish: every entry has to be a real operation, tried above.
        Assert.Equal(refused.Length, SequenceHorizontal.Gaps.Sum(gaps => gaps.Operations.Count));
    }

    [Fact]
    public void AMontageSaysEverythingItCannotDoAtOnce()
    {
        var layout = new MontageLayout("fit", null, null, null, null, null, null, null, null, null, null, null);
        var montage = Montage(60) with { Captions = new(3, null, null, null), Titles = [new("Oi", 0, 1, new(), null, null, null)] };
        montage = montage with { Segments = [montage.Segments![0]! with { Layout = layout }] };
        var problems = Assert.Throws<MontageException>(() => Compile(montage)).Problems;
        Assert.Equal(["segments[0].layout", "captions", "titles"], problems.Take(3).Select(problem => problem.Field));
        Assert.Equal(["layout", "captions", "titles"], SequenceHorizontal.Gaps.SelectMany(gaps => gaps.Montage));
        Assert.All(problems.Take(3), problem => Assert.Contains("no vídeo deitado (1920 × 1080).", problem.Message));
        Assert.Equal((6, Lying), (Compile(Montage(60)).Document.Version, Compile(Montage(60)).Document.Format));
    }

    [Fact]
    public void TheHorizontalGoesUpToTwentyMinutes()
    {
        Assert.Equal(36_000, Compile(Montage(1200)).Document.DurationFrames);
        var problem = Assert.Single(Assert.Throws<MontageException>(() => Compile(Montage(1201))).Problems);
        Assert.Equal(("segments", "O vídeo deitado tem no máximo 20 minutos, e este tem 20 min 1 s. Corte a sequência antes."), (problem.Field, problem.Message));
        Assert.Equal(36_030, SequenceMontage.Compile(Montage(1201), new(Guid.NewGuid(), Source, 1920, 1080, null)).Document.DurationFrames);
    }

    [Fact]
    public void TheLimitsAndTheRestingPlacesComeFromTheScreen()
    {
        var (standing, lying) = (SequenceGeometry.Vertical, SequenceGeometry.Horizontal);
        Assert.Same(SequenceFinishing.Video, standing.Video);
        Assert.Same(SequenceTitles.Motion, standing.TimedTitle);
        Assert.Equal((SequenceFraming.CanvasAspect, 16d / 9), (standing.Aspect, lying.Aspect));
        Assert.Equal((-1920, 1080), (lying.Video["x"].Min, lying.Video["y"].Max));
        Assert.Equal((-1080, 2160), (lying.TimedTitle["y"].Min, lying.TimedTitle["y"].Max));
        Assert.Equal(standing.Video["scaleX"], lying.Video["scaleX"]);
        // The size of the letter is not the size of the screen: each place has to be accepted by its own screen only.
        foreach (var geometry in new[] { standing, lying })
            foreach (var style in geometry.TextPresets.Values) SequenceFinishing.Validate(new TextFinish("Oi", style), 30, geometry);
        Assert.Throws<ArgumentException>(() => SequenceFinishing.Validate(new TextFinish("Oi", new(X: 960, Y: 1500)), 30, lying));
        Assert.Throws<ArgumentException>(() => SequenceFinishing.Validate(new TextFinish("Oi", new(X: 1500, Y: 300)), 30));
        Assert.Equal((960, 928), (lying.TextPresets["clean-caption"].X, lying.TextPresets["clean-caption"].Y));
    }

    [Theory]
    [InlineData(1920, 1080, true, true)]
    [InlineData(3840, 2160, true, true)]
    [InlineData(1920, 1088, true, true)]
    [InlineData(1080, 1920, true, false)]
    [InlineData(2560, 1080, true, false)]
    [InlineData(1440, 1080, true, false)]
    [InlineData(1920, 1080, false, false)]
    [InlineData(0, 0, true, false)]
    public void OnlyAnOriginalWithTheShapeOfTheScreenStartsAHorizontalSequence(int width, int height, bool square, bool accepted) =>
        Assert.Equal(accepted, SequenceHorizontalPicture.SourceProblem(width, height, square) is null);

    private static SequenceDocument Edit(params AssemblyOperation[] operations)
    {
        var basis = Original(Lying);
        var assembly = new SequenceAssembly(basis.DurationFrames, SequenceAssembler.DefaultTracks,
            [SequenceAssembler.FromCut(new(Piece, null, null, "Aula", 0, 60, null, []), 0, true, true)], Format: basis.Format);
        return SequenceAssembler.Project(basis, "Deitado", SequenceAssembler.Apply(assembly, operations, true,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()));
    }

    private static ClipMontage Montage(decimal seconds) => new(SequenceMontage.Contract, 1, Guid.NewGuid(), null, "Aula", null, null,
        [new(null, 0, seconds, null, null, null, null)], null, null, null);

    private static MontageResult Compile(ClipMontage montage) =>
        SequenceMontage.Compile(montage, new(Guid.NewGuid(), Source, 1920, 1080, null, Format: Lying));
}
