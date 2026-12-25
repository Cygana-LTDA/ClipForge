using System.Globalization;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>Captions and titles drawn on the lying screen (docs/index.html#texto-deitado), up to the text FFmpeg receives.</summary>
public sealed class SequenceHorizontalTextTests
{
    private const string Sentence = "Uma legenda comprida o bastante para ocupar a linha inteira e ainda precisar de outra.";
    private static readonly Guid Segment = Guid.NewGuid();
    private static readonly Guid Cut = Guid.NewGuid();
    private static readonly AssemblyTranscript Transcript = new(Guid.NewGuid(), new string('b', 64),
        Sentence.Split(' ').Select((word, index) => new AssemblyWord(index, index * .2m, (index + 1) * .2m, word)).ToArray());
    private static readonly WordCaptions Words = new(Segment, Transcript.RevisionId, Transcript.ContentHash, 12);
    private static readonly FinishType Rest = SequenceGeometry.Horizontal.TextPresets["clean-caption"];

    [Fact]
    public void TheCanvasTheMarginsAndTheRestingPlacesAreTheOnesOfTheScreen()
    {
        var text = Text(Document(null, new PutCaption(Segment, "a", 0, 30, "Oi"), new SetTextFinish(Segment, new("Aula"))));
        Assert.Contains("PlayResX: 1920\nPlayResY: 1080\n", text.Header);
        var styles = text.Header.Split('\n').Where(line => line.StartsWith("Style: ", StringComparison.Ordinal)).Select(line => line.TrimEnd().Split(',')).ToArray();
        // Size, left and right margin, and the distance to the bottom: 1080 - 928. A title is placed by its own event.
        Assert.Equal(["56 336 336 152", "76 96 96 0"], styles.Select(style => $"{style[2]} {style[^4]} {style[^3]} {style[^2]}"));
        Assert.Contains(@"{\pos(960,200)", text.Events.Single(item => item.Layer == 1).Dialogue(0, 1));
        Assert.Null(text.Events.Single(item => item.Layer == 0).Position);
    }

    /// <summary>Twelve words that take three lines standing take two here, and with or without a box none leaves the caption area.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void TheLinesOfALitCaptionBreakAtTheWidthOfTheCaptionArea(bool boxed)
    {
        if (!File.Exists(Arial)) return;
        var highlight = new CaptionHighlight("#101010", 1.1, boxed ? new("#FFD400", 10, 10, 4, 4, .1) : null);
        var events = Text(Document(null, Words, new SetTextFinish(Segment, new(CaptionStyle: Rest, Highlight: highlight)))).Events;
        var lines = events[0].Dialogue(0, 1);
        Assert.Equal(2, boxed ? Regex.Matches(lines, @"\\an1").Count : lines.Split('\n')[0].Split("\\N").Length);
        foreach (var item in events)
            foreach (Match box in Regex.Matches(item.Dialogue(0, 1), @"\\an7\\pos\((?<x>[\d.]+),(?<y>[\d.]+)\).*?\\p4\}(?<path>[^{]+)"))
            {
                var x = Regex.Matches(box.Groups["path"].Value, @"-?\d+").Where((_, index) => index % 2 == 0).Max(match => int.Parse(match.Value, CultureInfo.InvariantCulture)) / 8d;
                Assert.True(double.Parse(box.Groups["x"].Value, CultureInfo.InvariantCulture) is var left && left >= 335.9 && left + x <= 1584.1, $"{left} a {left + x}");
            }
    }

    [Fact]
    public void ACaptionFromACutKeepsItsLettersAndTakesThePlaceOfThisScreenAndSaysSo()
    {
        var edit = new EditDocument(1, 0, 4, new(), new(), new(true, [], CaptionStyles.Gaming));
        var (lying, edits) = (Document(Cut, Words), new Dictionary<Guid, EditDocument> { [Cut] = edit });
        var plan = new SequenceRenderPlan(lying, edits);
        var (style, cut) = (plan.DeliveredCaptionStyle(lying.Segments[0]), CaptionStyles.Resolve(CaptionStyles.Gaming, null));
        Assert.Equal(cut with { FontSize = 56, PositionY = 928 }, style);
        var warning = Assert.Single(SequenceTextWarnings.Find(lying, edits));
        Assert.Equal(("caption-from-vertical-cut", (Guid?)Segment), (warning.Code, warning.SegmentId));
        // Who chose a style in the sequence has nothing to be told, and neither has the vertical.
        Assert.Empty(SequenceTextWarnings.Find(Document(Cut, Words, new SetTextFinish(Segment, new(CaptionStyle: Rest))), edits));
        var standing = Standing(Cut, Words);
        Assert.Empty(SequenceTextWarnings.Find(standing, edits));
        Assert.Equal(cut, new SequenceRenderPlan(standing, edits).DeliveredCaptionStyle(standing.Segments[0]));
    }

    /// <summary>A style without x is read as 540. In the lying screen that is a third of the way, and nobody may have asked for it.</summary>
    [Fact]
    public void TheMiddleOfTheVerticalIsKeptAndPointedOut()
    {
        var (aside, middle) = (new FinishType(Y: 900), new FinishType(X: 960, Y: 900));
        AssemblyOperation[] Operations(FinishType style) => [Words, new SetTextFinish(Segment, new("Aula", style, style)), new PutTitle(Guid.NewGuid(), "Oi", 0, 30, style)];
        var document = Document(null, Operations(aside));
        var warnings = SequenceTextWarnings.Find(document, new Dictionary<Guid, EditDocument>());
        Assert.Equal(["captions", SequenceAssembler.TitleTrackId, SequenceTitles.TrackId], warnings.Select(warning => warning.TrackId));
        Assert.All(warnings, warning => Assert.True(warning.Code == "x-of-vertical" && warning.Message.Contains("o meio é 960")));
        Assert.Contains(@"\pos(540,900)", Text(document).Events[0].Dialogue(0, 1));
        Assert.Empty(SequenceTextWarnings.Find(Document(null, Operations(middle)), new Dictionary<Guid, EditDocument>()));
        Assert.Empty(SequenceTextWarnings.Find(Standing(null, Operations(aside)), new Dictionary<Guid, EditDocument>()));
    }

    [Fact]
    public void AMovingTitleIsMeasuredWithTheWidthOfThisScreen()
    {
        const string text = "Um título comprido que na tela deitada cabe numa linha só";
        var title = new TimedTitle(Segment, text, 0, 90, new(Size: 56, X: 960, Y: 200));
        Assert.Equal(64, SequenceTitleMotion.Size(title, SequenceGeometry.Horizontal).Height);
        Assert.True(SequenceTitleMotion.Size(title).Height > 64);
        string? Problem(double rest) => SequenceTitleMotion.Problem(Document(null, new PutTitle(Segment, "Aula", 0, 90, title.Style,
            Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, 2100, "ease-out"), new(16, rest)] })), Segment);
        Assert.Null(Problem(1700));
        Assert.Contains("da margem da direita", Problem(1820));
    }

    [Fact]
    public void TheContrastLooksBehindTheTextOfThisScreen()
    {
        var document = Document(null, new PutCaption(Segment, "a", 0, 30, "Legenda"), new SetTextFinish(Segment, new(CaptionStyle: Rest)));
        var sample = Assert.Single(Assert.Single(SequenceCaptionContrast.Looks(new(document, new Dictionary<Guid, EditDocument>()), 0, 30)).Samples);
        Assert.Equal((960, 928), ((sample.Left + sample.Right) / 2, sample.Bottom));
        // A frame at a quarter of the size, white only behind the caption.
        var pixels = new byte[480 * 270 * 3];
        for (var y = 200; y < 240; y++) Array.Fill(pixels, (byte)255, (y * 480 + 150) * 3, 180 * 3);
        Assert.Equal("#FFFFFF", SequenceCaptionContrast.Behind(pixels, 480, 270, sample, 1920));
    }

    [Fact]
    public void TheReadingProfileBelongsToTheScreen()
    {
        var (standing, lying) = (SequenceReelsProfile.For(SequenceGeometry.Vertical), SequenceReelsProfile.For(SequenceGeometry.Horizontal));
        Assert.Same(SequenceReelsProfile.Default, standing);
        Assert.Equal(new(96, 56, 1824, 944, 1264, 200, 20, 15), lying);
        lying.Validate(SequenceGeometry.Horizontal);
        Assert.Contains("1920 × 1080", Assert.Throws<ArgumentException>(() => standing.Validate(SequenceGeometry.Horizontal)).Message);
        Assert.Contains("1080 × 1920", Assert.Throws<ArgumentException>(() => lying.Validate()).Message);
    }

    /// <summary>The measure itself, by the pixels libass draws: the default place has nothing to say, and a caption under the
    /// bar of the player gets a proposal that takes it back.</summary>
    [Fact]
    public async Task ACaptionAtRestReadsWellAndOneUnderThePlayerIsBroughtBack()
    {
        var document = Document(null, new PutCaption(Segment, "certa", 0, 90, "Uma legenda deitada,\nem duas linhas, já lida."), new PutCaption(Segment, "baixa", 90, 120, "Embaixo do player"),
            new SetTextFinish(Segment, new(CaptionStyle: Rest)), new LayoutCaption(Segment, "baixa", null, new(960, 1060)));
        var work = Directory.CreateTempSubdirectory("clipforge-lying-text-").FullName;
        try
        {
            var plan = new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>());
            var report = await SequenceTextLegibility.InspectAsync(new ProcessRunner(NullLogger<ProcessRunner>.Instance), plan,
                new("text-legibility", 0, 120, [], null, null, null, SequenceReelsProfile.For(plan.Geometry)), Guid.Empty, "", work, _ => Task.CompletedTask, default);
            Assert.Equal((1920, 1080), (report.Width, report.Height));
            var (right, low) = (report.Captions.Single(cue => cue.CueId == "certa"), report.Captions.Single(cue => cue.CueId == "baixa"));
            Assert.Empty(right.Findings);
            Assert.InRange(right.Bounds!.X + right.Bounds.Width / 2d, 955, 965);
            Assert.Contains(low.Findings, finding => finding.Code == "controls");
            Assert.Empty(low.Proposal!.RemainingGeometryFindings);
            Assert.True(low.Proposal.Bounds!.Bottom <= 944);
        }
        finally { Directory.Delete(work, true); }
    }

    [Fact]
    public void TheCapabilitiesBringThePlacesAndTheReadingProfileOfEachScreen()
    {
        var screens = JsonSerializer.SerializeToElement(SequenceAssemblyContract.Capabilities(), SequenceAssemblyContract.Json).GetProperty("formats").GetProperty("screens");
        foreach (var (name, screen, bottom) in new[] { ("vertical", SequenceGeometry.Vertical, 1520), ("horizontal", SequenceGeometry.Horizontal, 944) })
        {
            var published = screens.GetProperty(name);
            Assert.Equal(screen.TextPresets["clean-caption"].Y, published.GetProperty("textPresets").GetProperty("clean-caption").GetProperty("y").GetDouble());
            Assert.Equal(screen.Title["y"].Max, published.GetProperty("title").GetProperty("y").GetProperty("max").GetDouble());
            Assert.Equal(screen.TimedTitle["x"].Min, published.GetProperty("timedTitle").GetProperty("x").GetProperty("min").GetDouble());
            Assert.Equal(bottom, published.GetProperty("textLegibility").GetProperty("bottom").GetInt32());
        }
    }

    private static string Arial => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Fonts), "arialbd.ttf");

    private static SequenceAssDocument Text(SequenceDocument document) =>
        new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()).Text(new("export", 0, document.DurationFrames, [], null, null, null));

    private static SequenceDocument Document(Guid? cut, params AssemblyOperation[] operations) => Build(cut, "horizontal", operations);
    private static SequenceDocument Standing(Guid? cut, params AssemblyOperation[] operations) => Build(cut, null, operations);

    private static SequenceDocument Build(Guid? cut, string? format, AssemblyOperation[] operations)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mkv", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 90_000), 0, 360_000, null)]);
        var input = new SequenceSegmentInput(Segment, cut, cut, "Fonte", 0, 4, null, []);
        var assembly = SequenceAssembler.Apply(new(120, SequenceAssembler.DefaultTracks, [SequenceAssembler.FromCut(input, 0, false, true)], Format: format), operations, false,
            new Dictionary<int, AssemblySegment>(), Enumerable.Range(0, operations.Length).ToDictionary(index => index, _ => Transcript));
        return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", source, [], format), "Teste", assembly);
    }
}
