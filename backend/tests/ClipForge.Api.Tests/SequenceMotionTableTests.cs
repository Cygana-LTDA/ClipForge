using System.Globalization;
using System.Text.RegularExpressions;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using ClipForge.Core.Motion;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The values FFmpeg receives for the shaped curves (docs/index.html#ritmo-edicao), read back from the graph.</summary>
public sealed partial class SequenceMotionTableTests
{
    private const string Fast = "bezier(0.16,1,0.3,1)";
    private const string Steady = "speed(0.2,0.6)";
    /// <summary>Straight, but written as a shaped curve: the new path has to draw what the simple one draws.</summary>
    private const string Straight = "bezier(0,0,1,1)";

    private static readonly Dictionary<string, FinishKey[]> Movement = new()
    {
        ["x"] = [new(0, -300, Steady), new(130, 200), new(400, 200)], ["y"] = [new(20, 100, "ease-in-out"), new(150, -80)],
        ["scaleX"] = [new(0, 1, Fast), new(90, 1.4)], ["scaleY"] = [new(0, 1, Fast), new(90, 1.4)],
        ["anchorX"] = [new(0, .3)], ["rotation"] = [new(60, 0, Fast), new(160, 12)]
    };

    [Fact]
    public void EveryFrameHasOneFilterWithTheCornersOfThatFrame()
    {
        var graph = Graph(new(Background: "black", Keys: Movement), 420);
        var filters = Filters(graph);
        Assert.InRange(filters.Count, 2, 4);
        for (var frame = 0; frame < 420; frame++)
        {
            var filter = Assert.Single(filters, item => frame >= item.From && frame <= item.To);
            double Now(string name) => SequenceFinishing.Sample(Movement.GetValueOrDefault(name), frame, SequenceFinishing.Video[name].Default);
            var angle = Now("rotation") * Math.PI / 180;
            foreach (var (index, cornerX, cornerY) in new[] { (0, 0, 0), (1, 1084, 0), (2, 0, 1924), (3, 1084, 1924) })
            {
                var x = (cornerX - 2 - 1080 * Now("anchorX")) * Now("scaleX");
                var y = (cornerY - 2 - 1920 * Now("anchorY")) * Now("scaleY");
                Assert.Equal(542 + Now("x") + x * Math.Cos(angle) - y * Math.Sin(angle), Value(filter.Places[2 * index], frame + 1), .0001);
                Assert.Equal(962 + Now("y") + x * Math.Sin(angle) + y * Math.Cos(angle), Value(filter.Places[2 * index + 1], frame + 1), .0001);
            }
        }
        // The end stands still: one filter without a table, whatever its length.
        Assert.DoesNotContain("eval=frame", filters[^1].Text);
    }

    [Fact]
    public void AWindowInTheMiddleReceivesTheValuesOfTheWholeSequence()
    {
        var whole = Filters(Graph(new(Keys: Movement), 420));
        var part = Assert.Single(Filters(Graph(new(Keys: Movement), 420, 95, 125)));
        for (var frame = 0; frame < 30; frame++)
            for (var place = 0; place < 8; place++)
                Assert.Equal(Value(whole.Single(item => frame + 95 >= item.From && frame + 95 <= item.To).Places[place], frame + 96),
                    Value(part.Places[place], frame + 1));
    }

    [Fact]
    public void ATrembleIsWrittenFrameByFrameAlsoInThePieceThatIsRenderedApart()
    {
        var finish = new VideoFinish(Background: "black", Live: new Dictionary<string, LiveMotion> { ["x"] = new(Wobble: new(8, .7, .8, 11)) });
        var values = SequenceLive.Sampler(finish with { Live = new Dictionary<string, LiveMotion> { ["x"] = new(Wobble: new(8, .7, .8, 11), Frames: 150) } }, "x", 0);
        var whole = Filters(Graph(finish, 150));
        var part = Assert.Single(Filters(Graph(finish, 150, 60, 90)));
        for (var frame = 0; frame < 150; frame++)
            Assert.Equal(values(frame), Value(whole.Single(item => frame >= item.From && frame <= item.To).Places[0], frame + 1), .0001);
        for (var frame = 0; frame < 30; frame++) Assert.Equal(values(frame + 60), Value(part.Places[0], frame + 1), .0001);
        Assert.DoesNotContain("perspective", Graph(new(Background: "black"), 150));
    }

    [Fact]
    public void ColourAndFramingReceiveTheirValuesAndTheSimpleCurvesKeepTheirText()
    {
        var keys = new Dictionary<string, FinishKey[]> { ["contrast"] = [new(0, 1, Steady), new(40, 1.5)], ["brightness"] = [new(0, 0, "ease-out"), new(40, .1)] };
        var framing = new SourceFraming([new(0, .2, .5, "ease-in"), new(30, .5, .5, Fast), new(60, .8, .5)]);
        var graph = Graph(new(Keys: keys, Framing: framing), 90);
        Assert.Contains("brightness='if(lt((n+0),40),0+(0.1)*(1-pow(1-(clip(((n+0)-0)/40,0,1)),3)),0.1)'", graph);
        var contrast = Regex.Match(graph, "contrast='([^']+)'").Groups[1].Value;
        var steady = MotionCurve.Parse(Steady, out _)!;
        for (var frame = 0; frame < 90; frame++) Assert.Equal(1 + .5 * steady.At(frame / 40d), Value(contrast, frame), 6);
        // The first stretch is still an expression; the second one is how much of the way was travelled.
        Assert.Contains("*(pow(clip((n+0-0)/30,0,1),3))+(", graph);
        var way = Regex.Match(graph, @"0,1\),3\)\)\+\([^']*?\)\*\((if.*?)\)':'").Groups[1].Value;
        var fast = MotionCurve.Parse(Fast, out _)!;
        for (var frame = 0; frame < 90; frame++) Assert.Equal(fast.At((frame - 30) / 30d), Value(way, frame), 6);
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheTablesDrawWhatTheExpressionsDrawAlsoWhereTwoWindowsMeet()
    {
        Dictionary<string, FinishKey[]> Keys(string curve) => new()
        {
            ["x"] = [new(0, -200, curve), new(118, 260)], ["rotation"] = [new(0, -6, curve), new(118, 9)],
            ["scaleX"] = [new(0, 1, curve), new(118, 1.5)], ["scaleY"] = [new(0, 1.3, curve), new(118, .8)]
        };
        string Chain(string curve) => string.Join(',', Filters(Graph(new(Keys: Keys(curve)), 120)).Select(item => item.Text));
        var tables = Chain(Straight);
        Assert.Contains($"between(n,{SequenceRenderPlan.MotionWindow},119)", tables);
        // A window shifted by one frame falls below 30 dB here.
        await SameAsync("testsrc2=s=1084x1924:r=30,trim=end_frame=120,format=yuva420p,split=2[a][b];" +
            $"[a]{Chain("linear")}[old];[b]{tables}[new];[old][new]", 120, 50);
    }

    [Theory]
    [Trait("Category", "Render")]
    [InlineData("transparent")]
    [InlineData("black")]
    public async Task TheMaskFadesLikeTheExpressionToWithinOneLevel(string background)
    {
        string Layer(string curve, string name) => Regex.Replace(string.Join(';', Graph(new(Background: background,
                Keys: new Dictionary<string, FinishKey[]> { ["opacity"] = [new(0, 1, curve), new(5, .3), new(8, .3, curve), new(11, 1)] }), 12).Split(";\n")
            .SkipWhile(part => !part.StartsWith("[b0][f0]", StringComparison.Ordinal) && !part.EndsWith("[m0]", StringComparison.Ordinal))
            .TakeWhile(part => !part.Contains("[layer0]overlay", StringComparison.Ordinal) && !part.StartsWith("[layer0]", StringComparison.Ordinal))), @"\[([bfcmsat]|layer)0\]", $"[$1{name}]");
        var (old, mask) = (Layer("linear", "old"), Layer(Straight, "new"));
        Assert.Contains("geq=lum='p(X,Y)'", old);
        Assert.DoesNotContain("p(X,Y)", mask);
        // The picture is smaller than the canvas and half see-through already.
        await SameAsync($"color=c=black@{(background == "black" ? 1 : 0)}:s=1080x1920:r=30,format=yuva420p,trim=end_frame=12,split=2[bold][bnew];" +
            $"color=c=red@0.5:s=1080x608:r=30,format=yuva420p,trim=end_frame=12,split=2[fold][fnew];{old};{mask};" +
            "[layerold]extractplanes=a[x];[layernew]extractplanes=a[y];[x][y]", 12, 48.1);
    }

    /// <summary>Compares two pictures frame by frame. <paramref name="graph"/> ends in their two labels.</summary>
    private static async Task SameAsync(string graph, int frames, double decibels)
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-motion-").FullName;
        try
        {
            await RunAsync(folder, graph + "psnr=stats_file=psnr.log[out]");
            var worst = (await File.ReadAllLinesAsync(Path.Combine(folder, "psnr.log"))).Select(line => Regex.Match(line, "psnr_avg:([0-9.]+|inf)").Groups[1].Value)
                .Select(value => value == "inf" ? 100 : double.Parse(value, CultureInfo.InvariantCulture)).ToArray();
            Assert.Equal(frames, worst.Length);
            Assert.True(worst.Min() > decibels, $"Quadro {Array.IndexOf(worst, worst.Min())}: {worst.Min()} dB");
        }
        finally { Directory.Delete(folder, true); }
    }

    private static async Task RunAsync(string folder, string graph)
    {
        await File.WriteAllTextAsync(Path.Combine(folder, "graph.txt"), graph);
        var result = await new ProcessRunner(NullLogger<ProcessRunner>.Instance).RunAsync("ffmpeg", ["-v", "error", "-nostdin", "-/filter_complex", "graph.txt",
            "-map", "[out]", "-f", "null", "-"], default, folder);
        Assert.True(result.ExitCode == 0, result.StandardError);
    }

    [Fact]
    public async Task AFramingWithAShapedCurveBetweenEveryPointFitsTheExpressionParser()
    {
        var points = Enumerable.Range(0, SequenceFraming.MaxPoints).Select(i => new FramingPoint(i * 56, i % 2, (i + 1) % 2, "bezier(0.3,-0.5,0.7,1.5)")).ToArray();
        // Half of the points are pulled in: the curve passes its ends and may not pass the picture's.
        points = points.Select(point => point with { X = .25 + point.X / 2, Y = .25 + point.Y / 2 }).ToArray();
        var graph = Graph(new(Framing: new(points)), 3570);
        Assert.Contains(",0,iw-ow)':'clip(", graph);
        var crop = Regex.Match(graph, "crop=[^;]*exact=1").Value;
        var folder = Directory.CreateTempSubdirectory("clipforge-motion-").FullName;
        try { await RunAsync(folder, $"color=s=320x180:r=30,trim=end_frame=2,format=yuv444p,{crop}[out]"); }
        finally { Directory.Delete(folder, true); }
    }

    private sealed record Filter(string Text, long From, long To, string[] Places);

    private static List<Filter> Filters(string graph) => PerspectiveFilter().Matches(graph).Select(match =>
    {
        var enable = Regex.Match(match.Value, @"between\(n,(\d+),(\d+)\)");
        return new Filter(match.Value, enable.Success ? long.Parse(enable.Groups[1].Value, CultureInfo.InvariantCulture) : 0,
            enable.Success ? long.Parse(enable.Groups[2].Value, CultureInfo.InvariantCulture) : long.MaxValue,
            Regex.Matches(match.Value, "[xy][0-3]='([^']+)'").Select(place => place.Groups[1].Value).ToArray());
    }).ToList();

    /// <summary>Reads a table the way FFmpeg does: nested ifs over the clock.</summary>
    private static double Value(string table, long clock)
    {
        while (table.StartsWith("if(lt(", StringComparison.Ordinal))
        {
            var limit = Regex.Match(table, @"^if\(lt\(\w+,(\d+)\),").Groups[1];
            var (at, depth) = (limit.Index + limit.Length + 2, 0);
            var comma = at;
            for (; table[comma] != ',' || depth > 0; comma++) depth += table[comma] switch { '(' => 1, ')' => -1, _ => 0 };
            table = clock < long.Parse(limit.Value, CultureInfo.InvariantCulture) ? table[at..comma] : table[(comma + 1)..^1];
        }
        return double.Parse(table, CultureInfo.InvariantCulture);
    }

    private static string Graph(VideoFinish finish, long frames, long from = 0, long? to = null)
    {
        var id = Guid.NewGuid();
        var micros = frames * 1_000_000 / 30;
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", "hash", 0, micros, [new(0, "video", new(1, 15_360), 0, frames * 512, null)]);
        var entry = SequenceAssembler.FromCut(new(id, null, null, "Fonte", 0, micros / 1_000_000m, null, []), 0, false, false);
        var assembly = SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), [new SetVideoFinish(id, finish)],
            false, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
        var document = SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", source, []), "Teste", assembly);
        return new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()).Compile("fonte.mp4",
            new("export", from, to ?? document.DurationFrames, [], null, null, null), "saida.mp4",
            video: true, audio: false, measure: false, image: false, wave: false).Graph;
    }

    [GeneratedRegex(@"perspective=sense=destination:(?:eval=frame:)?(?:[xy][0-3]='[^']*':?)+(?:enable='[^']*')?")]
    private static partial Regex PerspectiveFilter();
}
