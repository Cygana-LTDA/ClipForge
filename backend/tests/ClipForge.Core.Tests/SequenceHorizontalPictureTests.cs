using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceHorizontalPictureTests
{
    private const string Lying = "horizontal";
    private static readonly Guid Piece = Guid.NewGuid();
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0, 60_000_000,
        [new(0, "video", new(1, 30), 0, 1800, null), new(1, "audio", new(1, 48_000), 0, 2_880_000, 48_000)]);
    private static readonly SequenceOriginal Standing = new(1080, 1920, null, "fit", "blur");
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [Theory]
    [InlineData(1920, 1080, 0, null, 1920, 1080, null, false)]
    [InlineData(1920, 1080, -90, null, 1080, 1920, null, true)]
    [InlineData(1920, 1080, 180, null, 1920, 1080, null, false)]
    [InlineData(1440, 1080, 0, 4d / 3, 1920, 1080, 1.333333, false)]
    [InlineData(1440, 1080, 90, 4d / 3, 1080, 1920, .75, true)]
    [InlineData(720, 576, 0, 12d / 11, 786, 576, 1.090909, false)]
    [InlineData(1920, 1080, 0, 1d, 1920, 1080, null, false)]
    public void APictureIsMeasuredAsItIsShown(int width, int height, double angle, double? pixel, int shownWidth, int shownHeight, double? shownPixel, bool turned) =>
        Assert.Equal(new PictureShape(shownWidth, shownHeight, shownPixel, turned), PictureShape.From(width, height, angle, pixel));

    [Fact]
    public void AnOriginalOfAnotherShapeOnlyEntersWhenSomebodySaysHow()
    {
        Assert.Null(SequenceHorizontalPicture.Original(new(3840, 2160), null));
        Assert.Null(SequenceHorizontalPicture.Original(new(1920, 1088), null));
        Assert.Equal(new SequenceOriginal(1920, 1080, 1.333333), SequenceHorizontalPicture.Original(new(1920, 1080, 1.333333), null));
        Assert.Equal(new SequenceOriginal(1440, 1080, null, "fill"), SequenceHorizontalPicture.Original(new(1440, 1080), new("fill")));

        var standing = Refused(() => SequenceHorizontalPicture.Original(new(1080, 1920), null));
        Assert.Contains("Esta gravação tem 1080 × 1920, e a tela deitada tem 1920 × 1080. Escolha como a imagem entra: preencher a tela", standing);
        Assert.Contains("ou mostrar a imagem inteira, com fundo desfocado ou preto dos lados.", standing);
        AssertPlain(standing);
        var asked = Assert.Throws<SequenceChoiceException>(() => SequenceHorizontalPicture.Original(new(1080, 1920), null));
        Assert.Equal(("original", "picture-fit-missing"), (asked.Field, asked.Reason));
        // Each value offered is one the program takes.
        Assert.All(Assert.IsAssignableFrom<IReadOnlyList<object>>(asked.Accepts), choice => Assert.NotNull(SequenceHorizontalPicture.Original(new(1080, 1920), (PictureFit)choice)));
        Assert.Contains("corta em cima e embaixo e mostra 32% da imagem", standing);
        Assert.Contains("corta dos lados e mostra 75%", Refused(() => SequenceHorizontalPicture.Original(new(2560, 1080), null)));
        AssertChoice("original.background", ["blur", "black"], () => SequenceHorizontalPicture.Original(new(1080, 1920), new("fit")));
        AssertChoice("original.background", ["blur", "black"], () => SequenceHorizontalPicture.Original(new(1080, 1920), new("fit", "red")));
        AssertChoice("original.fit", ["fill", "fit"], () => SequenceHorizontalPicture.Original(new(1080, 1920), new("stretch")));
        Assert.Contains("ler o tamanho", Refused(() => SequenceHorizontalPicture.Original(default, new("fill"))));
    }

    [Fact]
    public void TheChoiceStaysInTheDocumentAndOnlyThere()
    {
        var plain = JsonSerializer.Serialize(Document(null), Json);
        Assert.DoesNotContain("original", plain);
        var document = Apply(Standing, new SplitSegment(Piece, Guid.NewGuid(), 300), new SetTrackMix("audio", new(-3)));
        Assert.Equal((6, Standing), (document.Version, document.Original));
        Assert.DoesNotContain("original", JsonSerializer.Serialize(document.Assembly, Json));
        Assert.Equal(document.Original, JsonSerializer.Deserialize<SequenceDocument>(JsonSerializer.Serialize(document, Json), Json)!.Original);
        // A vertical document never has it: one that does contradicts itself.
        Assert.Null(SequenceFormat.Unwrap(document with { Version = 2, Format = null }));
    }

    [Fact]
    public void WhatAFinishLeavesOutFollowsTheSequenceInsteadOfTheVertical()
    {
        VideoFinish Finish(SequenceOriginal? original, VideoFinish said, params string[] unsaid) =>
            Apply(original, new SetVideoFinish(Piece, said) { Unsaid = unsaid }).Assembly!.Segments[0].VideoFinish!.Settings;
        string[] both = [SetVideoFinish.FitField, SetVideoFinish.BackgroundField];
        var light = new VideoFinish(Keys: Keys(("brightness", .1)));
        var small = new VideoFinish(Keys: Keys(("scaleX", .5), ("scaleY", .5)));
        Assert.Equal(("fill", "black"), Look(Finish(null, light, both)));
        Assert.Equal(("fit", "blur"), Look(Finish(Standing, light, both)));
        Assert.Equal(("fit", "blur"), Look(Finish(Standing, small, both)));
        Assert.Equal(("fill", "black"), Look(Finish(null, new("fill", "black"))));
        // Everything that would show and nobody said is asked for.
        Assert.Contains("Diga em background", Refused(() => Finish(null, small, both)));
        Assert.Contains("Diga em background", Refused(() => Finish(null, new(Crop: new(.25, 0, .25)), SetVideoFinish.BackgroundField)));
        Assert.Contains("Diga em fit", Refused(() => Finish(null, new(Crop: new(.25, 0, .25)), both)));
        Assert.Contains("no quadro 11 ", Refused(() => Finish(null, new(Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 0), new(10, 0), new(20, 200)] }), both)));
        // The window that says no shape has the one of the screen; the default of the record is the vertical.
        var framed = Finish(null, new(Framing: new([new(0, .5, .5)], .5)), [.. both, SetVideoFinish.AspectField]);
        Assert.Equal((16d / 9, "fill"), (framed.Framing!.Aspect, framed.Fit));

        static (string, string) Look(VideoFinish finish) => (finish.Fit, finish.Background);
    }

    [Fact]
    public void AZoomStartsFromWhatIsOnTheScreenAndNeverShowsAnEdgeNobodyChose()
    {
        var near = new ZoomSegment(Piece, "in", 10, null, new(.8, .5, .2, .2), 1.5, 6, null);
        var far = near with { Preset = "out", Region = new(.5, .5, .2, .2), Factor = .8 };
        var zoomed = Apply(null, near).Assembly!.Segments[0].VideoFinish!.Settings;
        Assert.Equal(("fill", "black", 1.5), (zoomed.Fit, zoomed.Background, zoomed.Keys!["scaleX"][^1].Value));
        Assert.Equal(("fit", "blur"), Apply(Standing, near).Assembly!.Segments[0].VideoFinish!.Settings is var kept ? (kept.Fit, kept.Background) : default);
        Assert.Contains("aparecer a borda", Refused(() => Apply(null, far)));
        Assert.NotNull(Apply(Standing, far));
        // From closer, moving away uncovers nothing.
        Assert.NotNull(Apply(null, new SetVideoFinish(Piece, new("fill", "black", Keys: Keys(("scaleX", 1.5), ("scaleY", 1.5)))), far));
    }

    [Fact]
    public void ASavedCutBringsItsFramingWhenNothingIsLeftToChoose()
    {
        static VideoFinish Cut(FinishCrop crop, double scale = 1, double x = 0) => new("fill", "black", crop, Keys: Keys(("scaleX", scale), ("scaleY", scale), ("x", x)));
        Assert.Null(SequenceHorizontalPicture.CutProblem(Cut(new(), 1.3, 200), null, false));
        Assert.Null(SequenceHorizontalPicture.CutProblem(Cut(new(.1, .1, .1, .1)), null, false));
        Assert.Contains("não tem a forma", SequenceHorizontalPicture.CutProblem(Cut(new(.3, 0, .3)), null, false)!.Message);
        Assert.Null(SequenceHorizontalPicture.CutProblem(Cut(new(.3, 0, .3)), null, true));
        Assert.Contains("sem imagem", SequenceHorizontalPicture.CutProblem(Cut(new(), 1, 200), null, false)!.Message);
        Assert.Contains("sem imagem", SequenceHorizontalPicture.CutProblem(Cut(new(), .8), null, true)!.Message);
        Assert.Null(SequenceHorizontalPicture.CutProblem(Cut(new(.3, 0, .3), .8) with { Fit = "fit", Background = "blur" }, Standing, false));
    }

    [Fact]
    public void ABrollOfAnotherShapeAsksForTheSameChoice()
    {
        Assert.Null(SequenceHorizontalPicture.BrollProblem(new(1600, 900), null));
        Assert.Null(SequenceHorizontalPicture.BrollProblem(new(1080, 1920), new("fill")));
        var asked = Assert.IsType<SequenceChoiceException>(SequenceHorizontalPicture.BrollProblem(new(1080, 1920, Turned: true), null));
        Assert.Contains("Este B-roll tem 1080 × 1920", asked.Message);
        AssertPlain(asked.Message);
        Assert.Equal(("picture", "picture-fit-missing"), (asked.Field, asked.Reason));
        Assert.Contains("sairia esticado", SequenceHorizontalPicture.BrollProblem(new(1920, 1080, 1.333333), new("fill"))!.Message);
        var asset = new SequenceBrollAsset("a", new(new string('b', 64), "png", 1, 1080, 1920, null), new("a", "b", "c", "d", new(2026, 12, 1), null, null, null, []));
        SequenceDocument Put(PictureFit? picture) => SequenceAssembler.Project(Document(null), "B", SequenceAssembler.Apply(Assembly(null), [new PutBroll(Guid.NewGuid(), "a", 0, 30, true, picture)],
            true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), visualAssets: new Dictionary<int, SequenceBrollAsset> { [0] = asset }));
        Assert.Equal(new PictureFit("fit", "black"), Put(new("fit", "black")).Broll!.Items[0].Picture);
        Assert.DoesNotContain("picture", JsonSerializer.Serialize(Put(null), Json));
        AssertChoice("picture.background", ["blur", "black"], () => Put(new("fit")));
    }

    [Fact]
    public void TheSmallPictureRestsInsideTheCornerOfTheWideScreen()
    {
        foreach (var preset in SequenceHorizontalPicture.VideoPresets.Values) SequenceFinishing.Validate(preset, 30, geometry: SequenceGeometry.Horizontal);
        var (keys, area) = (SequenceHorizontalPicture.VideoPresets["picture-in-picture"].Keys!, SequenceGeometry.Horizontal.TitleArea);
        var (x, y, scale) = (keys["x"][0].Value, keys["y"][0].Value, keys["scaleX"][0].Value);
        Assert.Equal((area.Right, area.Top), (Math.Round(960 + x + 960 * scale, 6), Math.Round(540 + y - 540 * scale, 6)));
    }

    [Fact]
    public void TheMontageDividesTheWideScreenSideBySide()
    {
        var view = new MontageView([new(null, .3, .5, null)], null);
        var empty = new MontageLayout(null, null, null, null, null, null, null, null, null, null, null, null);
        var split = Compile(empty with { Kind = "split", Left = view, Right = view, DividerX = 1200, Gap = 8 }).Document.Assembly!.Segments;
        Assert.Equal((1196d / 1080, 716d / 1080), (Aspect(split, "à esquerda"), Aspect(split, "à direita")));
        Assert.Equal((598 - 960, 1204 + 358 - 960), (Place(split, "à esquerda"), Place(split, "à direita")));
        foreach (var part in split) Assert.Equal(["x"], part.VideoFinish!.Settings.Keys!.Keys);

        var camera = empty with { Kind = "camera-game", Camera = new(0, 0, .25, .3), Game = new([new(null, .7, .5, null)], null), CameraWidth = 480, CameraSide = "right" };
        var game = Compile(camera).Document.Assembly!.Segments;
        Assert.Equal((480d / 1080, 1440d / 1080), (Aspect(game, "câmera"), Aspect(game, "jogo")));
        Assert.Equal((720, -240), (Place(game, "câmera"), Place(game, "jogo")));
        Assert.Equal(-720, Place(Compile(camera with { CameraSide = "left" }).Document.Assembly!.Segments, "câmera"));
        Assert.Equal((16d / 9, "fill"), Compile(empty with { Kind = "full-screen", View = view }).Document.Assembly!.Segments[0].VideoFinish!.Settings is var full ? (full.Framing!.Aspect, full.Fit) : default);

        Assert.Equal("segments[0].layout.cameraSide", Problem(camera with { CameraSide = null }).Field);
        Assert.Contains("deixe 270 de cada lado", Problem(camera with { CameraWidth = 200 }).Message);
        Assert.Equal("segments[0].layout.background", Problem(empty with { Kind = "fit" }).Field);
        Assert.Contains("left, right, dividerX, gap", Problem(empty with { Kind = "split", Left = view, Right = view, DividerX = 960, Top = view }).Message);
        // The new names mean nothing in the vertical, and the saved hash of an old request does not see them.
        var standing = Assert.Throws<MontageException>(() => SequenceMontage.Compile(Montage(empty with { Kind = "split", Top = view, Bottom = view, DividerY = 960, DividerX = 960 }),
            new(Guid.NewGuid(), Source, 1920, 1080, null)));
        Assert.Equal("segments[0].layout.dividerX", Assert.Single(standing.Problems).Field);
        Assert.DoesNotContain("dividerX", JsonSerializer.Serialize(empty, Json));

        static AssemblySegment Named(IReadOnlyList<AssemblySegment> parts, string name) => parts.Single(part => part.Input.Label.EndsWith($"({name})", StringComparison.Ordinal));
        static double Aspect(IReadOnlyList<AssemblySegment> parts, string name) => Named(parts, name).VideoFinish!.Settings.Framing!.Aspect;
        static double Place(IReadOnlyList<AssemblySegment> parts, string name) => Named(parts, name).VideoFinish!.Settings.Keys!["x"][0].Value;
        static MontageProblem Problem(MontageLayout layout) => Assert.Throws<MontageException>(() => Compile(layout)).Problems[0];
    }

    [Fact]
    public void ALayoutMeasuresTheOriginalAsItIsShown()
    {
        // Stored lying and shown standing: the camera takes half of the width that is seen, not of the one that is stored.
        var layout = new MontageLayout("camera-game", null, null, null, null, null, null, new(0, 0, .5, .5), null, null, new([new(null, .5, .8, null)], .5), null, CameraWidth: 540, CameraSide: "left");
        // The compiler orders segments by a drawn identifier, so the camera is found by its tall window, not by position.
        var camera = Compile(layout, Standing).Document.Assembly!.Segments.Single(segment => segment.VideoFinish!.Settings.Framing!.Aspect < 1).VideoFinish!.Settings.Framing!;
        var window = SequenceFraming.Window(camera, 0, Standing.Width, Standing.Height);
        Assert.Equal((0, 0, 480, 960), (window.Left - 30, window.Top, window.Width, window.Height));
    }

    private static MontageResult Compile(MontageLayout layout, SequenceOriginal? original = null) =>
        SequenceMontage.Compile(Montage(layout), new(Guid.NewGuid(), Source, 1920, 1080, null, Format: Lying, Original: original));

    private static ClipMontage Montage(MontageLayout layout) => new(SequenceMontage.Contract, 1, Guid.NewGuid(), null, "Aula", null, null,
        [new(null, 0, 2, null, layout, null, null)], null, null, null);

    private static SequenceDocument Document(SequenceOriginal? original) =>
        SequenceProjection.Build(Guid.NewGuid(), "Original", Source, [new(Piece, null, null, "Aula", 0, 60, null, [])], Lying, original);

    private static SequenceAssembly Assembly(SequenceOriginal? original) => new(1800, SequenceAssembler.DefaultTracks,
        [SequenceAssembler.FromCut(new(Piece, null, null, "Aula", 0, 60, null, []), 0, true, true)], Format: Lying, Original: original);

    private static SequenceDocument Apply(SequenceOriginal? original, params AssemblyOperation[] operations) => SequenceAssembler.Project(Document(original), "Deitado",
        SequenceAssembler.Apply(Assembly(original), operations, true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()));

    private static Dictionary<string, FinishKey[]> Keys(params (string Name, double Value)[] keys) => keys.ToDictionary(key => key.Name, key => new FinishKey[] { new(0, key.Value) });

    /// <summary>The sentence is for the screen; the field and its values are for whoever wrote the request.</summary>
    private static void AssertChoice(string field, object[] accepts, Action action)
    {
        var error = Assert.ThrowsAny<Exception>(action);
        var choice = Assert.IsType<SequenceChoiceException>(error as SequenceChoiceException ?? error.InnerException);
        Assert.Equal((field, "picture-fit-invalid"), (choice.Field, choice.Reason));
        Assert.Equal(accepts, choice.Accepts);
        AssertPlain(choice.Message);
    }

    private static void AssertPlain(string message) =>
        Assert.DoesNotMatch("original|picture|background|blur|black|fill|fit|\"", message);

    private static string Refused(Action action) => Assert.ThrowsAny<Exception>(action) is var error && error is ArgumentException or AssemblyOperationException ? error.Message : throw error;
}
