using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The fast transparency as an option (docs/index.html#transparencia-rapida).</summary>
public sealed class SequenceFastFadeTests
{
    private const string ByPixel = "geq=lum='p(X,Y)'";
    private static readonly SequenceSource Source = new(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);

    [Fact]
    public void NoChoiceAndTheExactOneWriteTheSameFiltersAndTheFastOneNoneOfThem()
    {
        var today = Graph(null, null);
        Assert.Equal(today, Graph(false, null));
        Assert.Equal(today, Graph(true, false, all: false));
        // The four pictures, the last frame of the first two held under the next one (each with its own opacity) and that frame leaving in the dip.
        Assert.Equal(7, Regex.Count(today, Regex.Escape(ByPixel)));
        Assert.DoesNotContain(ByPixel, Graph(true, null));
        // Only the last segment asked to stay as it was: its own fade and nothing else.
        Assert.Equal(1, Regex.Count(Graph(true, false), Regex.Escape(ByPixel)));
    }

    [Fact]
    public void AMissingAnswerIsRefusedInsteadOfGuessed()
    {
        AssemblyRequest Parse(string operation) => SequenceAssemblyContract.Parse(JsonDocument.Parse($$"""
            {"contract":"clipforge.sequence-operations","version":1,"requestId":"{{Guid.NewGuid()}}","expectedCurrentRevisionId":"{{Guid.NewGuid()}}",
             "name":"Teste","operations":[{{operation}}]}
            """).RootElement);
        Assert.Equal(new SetFastFade(null, true), Assert.Single(Parse("""{"op":"fast-fade","segmentId":null,"fast":true}""").Operations));
        Assert.ThrowsAny<Exception>(() => Parse("""{"op":"fast-fade","fast":true}"""));
        Assert.ThrowsAny<Exception>(() => Parse("""{"op":"fast-fade","segmentId":null}"""));
    }

    /// <summary>From the end of the dissolve to the second half of the dip, over the same picture: opacity on a transparent background, with
    /// repetition and tremble, and the frame that leaves while the next one comes in.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheTwoWaysDrawTheSameVideoToWithinOneLevel()
    {
        var folder = Directory.CreateTempSubdirectory("clipforge-fade-").FullName;
        try
        {
            async Task RunAsync(params string[] arguments)
            {
                var result = await new ProcessRunner(NullLogger<ProcessRunner>.Instance).RunAsync("ffmpeg", ["-v", "error", "-nostdin", .. arguments], default, folder);
                Assert.True(result.ExitCode == 0, result.StandardError);
            }
            await RunAsync("-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=4", "-c:v", "libx264", "-qp", "0", "-video_track_timescale", "30", "fonte.mp4");
            foreach (var (name, fast) in new[] { ("exata", false), ("rapida", true) })
            {
                var (arguments, graph) = Compile(SequenceRecordCases.FadingDocument(Source, fast, null), new("segment", 20, 37, [], null, null, null),
                    "-map", "[video]", "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", $"{name}.mkv");
                await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), graph);
                await RunAsync([.. arguments]);
            }
            await RunAsync("-i", "exata.mkv", "-i", "rapida.mkv", "-filter_complex",
                "[0:v][1:v]blend=all_mode=difference,signalstats,metadata=print:file=diferenca.txt", "-f", "null", "-");
            var levels = Regex.Matches(await File.ReadAllTextAsync(Path.Combine(folder, "diferenca.txt")), @"signalstats\.[YUV]MAX=(\d+)")
                .Select(match => int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture)).ToArray();
            Assert.Equal(17 * 3, levels.Length);
            Assert.InRange(levels.Max(), 0, 1);
        }
        finally { Directory.Delete(folder, true); }
    }

    /// <param name="all">False chooses the exact way in every segment, one by one, against the project.</param>
    private static string Graph(bool? fast, bool? last, bool all = true)
    {
        var document = SequenceRecordCases.FadingDocument(Source, fast, last);
        if (!all) document = document with { Assembly = document.Assembly! with { Segments = document.Assembly.Segments.Select(entry => entry with { FastFade = false }).ToArray() } };
        return Compile(document, new("export", 0, document.DurationFrames, [], null, null, null)).Graph;
    }

    private static (IReadOnlyList<string> Arguments, string Graph) Compile(SequenceDocument document, SequenceReviewSpec spec, params string[] output) =>
        new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()).Compile("fonte.mp4", spec,
            "saida.mp4", video: true, audio: false, measure: false, image: false, wave: false, output);
}
