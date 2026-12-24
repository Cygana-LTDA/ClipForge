using System.Text.Json;
using ClipForge.Core.Editing;
using ClipForge.Core.Tests.Animation;

namespace ClipForge.Core.Tests;

/// <summary>Titles that move (docs/index.html#titulo-tempo-proprio).</summary>
public sealed class SequenceTitleMotionTests
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "source.mp4", "hash", 0, 20_000_000,
        [new(0, "video", new(1, 15_360), 0, 307_200, null)]);

    private static JsonElement Passages => JsonDocument.Parse(AnimationFixtures.ReadText(AnimationFixtures.FullPath("lint", "passages.json"))).RootElement;

    /// <summary>Titles take points and curves, not repeat nor wobble.</summary>
    public static TheoryData<string> Names() => new(Passages.GetProperty("cases").EnumerateArray()
        .Where(item => !item.GetProperty("move").EnumerateObject().Any(move => move.Value.TryGetProperty("repeat", out _) || move.Value.TryGetProperty("wobble", out _))).Select(item => item.GetProperty("name").GetString()!));

    /// <summary>The cases of the animation lint: the two modules let a text cross the margin in the same way.</summary>
    [Theory]
    [MemberData(nameof(Names))]
    public void ATitleCrossesTheMarginLikeATextOfTheAnimation(string name)
    {
        var fixture = Passages;
        var item = fixture.GetProperty("cases").EnumerateArray().Single(entry => entry.GetProperty("name").GetString() == name);
        double Side(string side) => fixture.GetProperty("box").GetProperty(side).GetDouble();
        var (x, y) = ((Side("left") + Side("right")) / 2, (Side("top") + Side("bottom")) / 2);
        var keys = item.GetProperty("move").EnumerateObject().ToDictionary(move => move.Name, move => move.Value.GetProperty("points").EnumerateArray()
            .Select(point => new FinishKey(point.GetProperty("frame").GetInt64(), point.GetProperty("value").GetDouble() + (move.Name == "x" ? x : y),
                point.TryGetProperty("curve", out var curve) ? curve.GetString()! : "linear")).ToArray());
        var title = new TimedTitle(Guid.NewGuid(), "Texto", 30, 30 + fixture.GetProperty("durationFrames").GetInt64(), new(X: x, Y: y), Keys: keys);
        var problem = SequenceTitlePassage.Problem(title, Side("right") - Side("left"), Side("bottom") - Side("top"));
        Assert.True(item.GetProperty("accepted").GetBoolean() == problem is null, problem ?? "o título passou");
    }

    [Fact]
    public void TheProblemSaysWhereAndByHowMuch()
    {
        string? Problem(params FinishKey[] x) => SequenceTitlePassage.Problem(
            new(Guid.NewGuid(), "Texto", 0, 90, new(X: 450, Y: 800), Keys: new Dictionary<string, FinishKey[]> { ["x"] = x }), 500, 100);
        Assert.Null(Problem(new(0, 450), new(40, 450)));
        Assert.Null(SequenceTitlePassage.Problem(new(Guid.NewGuid(), "Parado", 0, 90, new(X: 0, Y: 0)), 500, 100));
        Assert.Contains("passa 98 px da margem da esquerda", Problem(new(0, -400, "ease-out"), new(20, 200)));
        Assert.Contains("nunca aparece", Problem(new(0, -900), new(20, -800)));
        Assert.Contains("o limite é 24", Problem(new(0, -400), new(80, 450)));
        Assert.Contains("não para dentro", Problem(new(0, -400, "speed(0.1,0.4)"), new(20, 300), new(89, 600)));
    }

    [Fact]
    public void TheKeysCountFromTheStartOfTheTitleAndMultiplyTheFade()
    {
        var put = Title(new() { ["x"] = [new(0, -400, "speed(0.1,0.35)"), new(20, 450)], ["opacity"] = [new(0, .5)] }) with { FadeInFrames = 10 };
        var title = Apply(put).Titles!.Single();
        Assert.Equal(new(-400, 330), title.PlaceAt(40));
        Assert.Equal(new(450, 330), title.PlaceAt(60));
        Assert.Equal(.25, title.OpacityAt(45));
        Assert.Contains("\"keys\":{\"x\":[{\"frame\":0,\"value\":-400,\"curve\":\"speed(0.1,0.35)\"}", JsonSerializer.Serialize(title, Json));
        // The saved hash of a request covers its JSON.
        Assert.DoesNotContain("keys", JsonSerializer.Serialize<AssemblyOperation>(put with { Keys = null }, Json));
        Assert.Null(Apply(put with { Keys = new Dictionary<string, FinishKey[]>() }).Titles!.Single().Keys);
    }

    [Theory]
    [InlineData("scaleX", 0, 1, "linear", "Parâmetro desconhecido")]
    [InlineData("x", -1081, 450, "linear", "x: use um valor entre -1080 e 2160")]
    [InlineData("x", 0, 450, "elastic(1.5,0.3)", "1, 2, 3 ou 4")]
    [InlineData("opacity", 0, 1, "bezier(0.3,0,0.3,1.8)", "opacity: a curva")]
    public void AKeyOutsideTheRulesIsRefused(string name, double from, double to, string curve, string message) =>
        Assert.Contains(message, Assert.Throws<AssemblyOperationException>(() => Apply(Title(new() { [name] = [new(0, from, curve), new(20, to)] }))).Message);

    [Fact]
    public void ATitleMovesForAtMostTenSecondsAndStandsStillForAsLongAsItWants()
    {
        Apply(Title(new() { ["x"] = [new(0, 100), new(300, 450)], ["y"] = [new(100, 300), new(200, 400)] }));
        var error = Assert.Throws<AssemblyOperationException>(() => Apply(Title(new() { ["x"] = [new(0, 100), new(200, 450)], ["y"] = [new(250, 300), new(400, 400)] })));
        Assert.Contains("aqui se move por 350", error.Message);
    }

    [Fact]
    public void TheMontageTakesTheMovementInSecondsOfTheFinishedClip()
    {
        MontageTitle title = new("Olá", 1, 3, new(X: 450, Y: 400), null, null, null, new Dictionary<string, MontageKey?[]?>
        {
            ["x"] = [new(1, -400, "speed(0.1,0.35)"), new(1.7m, 450, null), new(2.5m, 450, "ease-in"), new(3, 1500, null)]
        });
        var made = SequenceMontage.Compile(Montage(title), Context).Document.Assembly!.Titles!.Single();
        Assert.Equal(SequenceMontage.TitleId(Montage(title).RequestId!.Value, 0), made.Id);
        Assert.Equal([new(0, -400, "speed(0.1,0.35)"), new(21, 450), new(45, 450, "ease-in"), new(59, 1500)], made.Keys!["x"]);
        Assert.DoesNotContain("keys", JsonSerializer.Serialize(title with { Keys = null }, Json));

        var problems = Assert.Throws<MontageException>(() => SequenceMontage.Compile(Montage(title with
        {
            Keys = new Dictionary<string, MontageKey?[]?> { ["x"] = [new(.5m, 1, null), new(2, null, null)] }
        }), Context)).Problems;
        Assert.Equal(["titles[0].keys.x[0].seconds", "titles[0].keys.x[1]"], problems.Select(problem => problem.Field));
        Assert.Contains("de 1 a 3 s", problems[0].Message);
    }

    [Fact]
    public void ATitleOfTheSegmentTakesTheSameCurves()
    {
        var entry = Entry();
        var after = Apply([entry], new TrimSegment(entry.Input.Id, 0, 90, null, "close"), new SetTextFinish(entry.Input.Id,
            new("Oi", Keys: new Dictionary<string, FinishKey[]> { ["y"] = [new(0, 900, "bezier(0.16,1,0.3,1)"), new(20, 400)] })));
        Assert.InRange(SequenceFinishing.Sample(after.Segments[0].TextFinish!.Settings.Keys!["y"], 5, 0), 400, 520);
    }

    private static MontageContext Context => new(Guid.NewGuid(), Source, 1920, 1080, null);
    private static ClipMontage Montage(MontageTitle title) => new(SequenceMontage.Contract, 1, Guid.Parse("4ac2a75c-6c65-44d2-9a4c-0a5f4be6a111"), null,
        "Clipe", null, null, [new(null, 0, 4, null, null, null, null)], null, [title], null);

    private static PutTitle Title(Dictionary<string, FinishKey[]> keys) => new(Guid.NewGuid(), "Gancho", 40, 500, new(X: 450, Y: 330), Keys: keys);
    private static AssemblySegment Entry() => SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fonte", 0, 20, null, []), 0, false, true);
    private static SequenceAssembly Apply(PutTitle title) => Apply([Entry()], title);
    private static SequenceAssembly Apply(AssemblySegment[] segments, params AssemblyOperation[] commands) => SequenceAssembler.Apply(
        new(segments.Max(segment => segment.EndFrame), SequenceAssembler.DefaultTracks, segments), commands, false,
        new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
}
