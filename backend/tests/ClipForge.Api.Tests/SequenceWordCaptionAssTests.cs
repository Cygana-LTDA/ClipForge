using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The text of a captioned sequence, without starting FFmpeg.</summary>
public sealed class SequenceWordCaptionAssTests
{
    private static readonly Guid Segment = Guid.NewGuid();
    private static readonly AssemblyTranscript Transcript = new(Guid.NewGuid(), new string('b', 64),
        [new(0, 0, .3m, "Você"), new(1, .3m, .7m, "avistou"), new(2, .7m, .9m, "a"), new(3, .9m, 1.3m, "Terra"), new(4, 1.3m, 2, "inteira.")]);
    private static readonly WordCaptions Words = new(Segment, Transcript.RevisionId, Transcript.ContentHash, 5);

    [Fact]
    public void OneWordIsLitPerFrameAndTheBlockUnderneathNeverMoves()
    {
        var document = Document(Words, new SetTextFinish(Segment, new(CaptionStyle: new(), Highlight: new("#FFE800", 1.2))));
        var ass = Text(document);
        var blocks = ass.Events;
        Assert.Equal(5, blocks.Count);
        Assert.Equal([(0L, 9L), (9L, 21L), (21L, 27L), (27L, 39L), (39L, 60L)], blocks.Select(item => (item.Start, item.End)));
        var lines = blocks.Select(item => item.Dialogue(item.Start, item.End).TrimEnd('\n').Split('\n')).ToArray();
        // The same words, in the same place, with the same line breaks, whichever is lit.
        var bodies = lines.Select(pair => Regex.Replace(pair[0].Split(",,", 3)[^1], @"\{\\alpha[^}]*\}", "")).ToArray();
        Assert.Single(bodies.Distinct());
        Assert.Contains("Você avistou", Regex.Replace(bodies[0], @"\{\\fsp[^}]*\}", ""));
        if (!File.Exists(Arial)) return; // Without the font file the colour changes inside the block and there is no second line.
        Assert.All(lines, pair => Assert.Equal(2, pair.Length));
        Assert.Equal(["Você", "avistou", "a", "Terra", "inteira."], lines.Select(pair => pair[1][(pair[1].LastIndexOf('}') + 1)..]));
        Assert.All(lines, pair => Assert.Contains(@"\fscx120\fscy120\1c&H0000E8FF&", pair[1]));
        Assert.All(lines, pair => Assert.Single(Regex.Matches(pair[0], @"\{\\alpha&HFF&\}")));

        // Legibility measures one event per caption, with every word enlarged.
        var measured = Assert.Single(document.Plan().Text(document.Whole(), measuring: true).Events);
        Assert.Equal(6, measured.Dialogue(0, 1).TrimEnd('\n').Split('\n').Length);
        Assert.DoesNotContain(@"\alpha&HFF&", measured.Dialogue(0, 1));
        Assert.Equal(6, Regex.Matches(measured.Dialogue(0, 1, masked: true), @"\\alpha&HFF&").Count);
    }

    [Theory]
    [InlineData("left", 1.5)]
    [InlineData("center", 1.15)]
    [InlineData("right", 1.3)]
    public void TheSpaceBesideTheLitWordIsNeverNarrowerThanTheFonts(string align, double scale)
    {
        if (!File.Exists(Arial)) return;
        var x = align switch { "left" => 70, "right" => 1010, _ => 540 };
        var style = new FinishType(Size: 48, Align: align, Tracking: 2, X: x);
        var events = Text(Document(Words, new SetTextFinish(Segment, new(CaptionStyle: style, Highlight: new("#FFE800", scale))))).Events;
        var metrics = FontMetrics.Load(Arial)!;
        double Width(string text) => metrics.Width(text, 48, 2)!.Value;
        // Where each word rests, from the widened spaces of the block, and where it is while lit, from its own line.
        var body = Regex.Replace(events[0].Dialogue(0, 9).Split('\n')[0].Split(",,", 3)[^1], @"\{\\(q2|alpha)[^}]*\}", "");
        var pieces = Regex.Matches(body, @"(?<word>[^\s{}]+)(\{\\fsp(?<gap>[\d.]+)\} \{\\fsp2\})?");
        var (at, rest) = (0d, new List<(double From, double To)>());
        foreach (Match piece in pieces)
        {
            rest.Add((at, at + Width(piece.Groups["word"].Value)));
            at = rest[^1].To + (piece.Groups["gap"].Success ? Width(" ") - 2 + double.Parse(piece.Groups["gap"].Value, System.Globalization.CultureInfo.InvariantCulture) : 0);
        }
        Assert.Equal(5, rest.Count);
        var left = x - at * (align switch { "left" => 0, "right" => 1, _ => .5 });
        for (var index = 0; index < 5; index++)
        {
            var lit = events[index].Dialogue(0, 9).Split('\n')[1];
            var centre = double.Parse(Regex.Match(lit, @"\\pos\(([\d.]+)").Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture) - left;
            var half = (rest[index].To - rest[index].From) * scale / 2;
            Assert.Equal((rest[index].From + rest[index].To) / 2, centre, 3);
            if (index > 0) Assert.True(centre - half - rest[index - 1].To >= Width(" ") - .01);
            if (index < 4) Assert.True(rest[index + 1].From - centre - half >= Width(" ") - .01);
        }
    }

    [Fact]
    public void TheBoxIsOneStretchAndIsTheSameWhicheverWordIsLit()
    {
        var events = Text(Document(Words, new SetTextFinish(Segment, new(CaptionStyle: new(Size: 64, Box: true), Highlight: new("#FFE800", 1.3))))).Events;
        var boxes = events.Select(item => item.Dialogue(0, 9).Split('\n')[0]).Distinct().ToArray();
        // One override at the start of the line and none among the words, so the box has no seams.
        Assert.Matches(@"\{[^{}]*\\1a&HFF&\}\{\\fsp[\d.]+\}Você avistou a Terra inteira\.$", Assert.Single(boxes));
        Assert.All(events, item => Assert.Contains(@"\3a&HFF&\4a&HFF&}", item.Dialogue(0, 9).Split('\n')[1]));
        if (!File.Exists(Arial)) return;
        // As wide as the letters, which have the room between the words instead of between the letters, plus the room
        // for the last word, the longest at an end, to grow outwards on either side.
        var room = FontMetrics.Load(Arial)!.Width("inteira.", 64, 0)!.Value * .3;
        double Sum(string line) => Regex.Matches(line, @"\{\\fsp([\d.]+)\} ").Sum(match => double.Parse(match.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture));
        var spread = double.Parse(Regex.Match(boxes[0], @"\\fsp([\d.]+)").Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture);
        Assert.True(spread > 0);
        Assert.Equal(Sum(events[0].Dialogue(0, 9).Split('\n')[1]) + room, spread * "Você avistou a Terra inteira.".Length, 3);
    }

    [Theory]
    [InlineData("center", 5, 1.25, null)]
    [InlineData("left", 5, 1.5, 8d)]
    [InlineData("right", 2, 1.1, null)]
    [InlineData("center", 1, 1.4, null)]
    public void TheBoxComesInWithItsWordAndNothingElseMoves(string align, int maxWords, double scale, double? border)
    {
        if (!File.Exists(Arial)) return;
        const int size = 92, outline = 4, move = 6;
        var style = new FinishType(Size: size, Align: align, Outline: outline, Shadow: 0, X: align switch { "left" => 70, "right" => 1010, _ => 540 }, Y: 1400);
        var box = new CaptionWordBox("#FFD400", 14, 16, 4, move, .12, border, maxWords == 1 ? .6 : null);
        var events = Text(Document(Words with { MaxWords = maxWords }, new SetTextFinish(Segment, new(CaptionStyle: style, Highlight: new("#101010", scale, box))))).Events;
        var metrics = FontMetrics.Load(Arial)!;
        // Every frame is drawn once, and the whole clip is covered.
        Assert.Equal(Enumerable.Range(0, 60).Select(frame => (long)frame), events.SelectMany(item => Range(item.Start, item.End)));
        var bodies = new Dictionary<string, string>();
        foreach (var item in events)
        {
            var lines = item.Dialogue(item.Start, item.End).TrimEnd('\n').Split('\n');
            var body = lines.Where(line => line.Contains("\\an1")).ToArray();
            var still = Regex.Replace(string.Join("\n", body.Select(line => line.Split(",,", 3)[^1])), @"\{\\alpha[^}]*\}", "");
            if (!bodies.TryAdd(item.Item.Id, still)) Assert.Equal(bodies[item.Item.Id], still);
            var drawn = Regex.Match(lines.Single(line => line.Contains(@"\p4")), @"\\pos\((?<x>[\d.]+),(?<y>[\d.]+)\).*\\p4\}(?<path>[^{]+)");
            var numbers = Regex.Matches(drawn.Groups["path"].Value, @"-?\d+").Select(match => int.Parse(match.Value) / 8d).ToArray();
            Assert.Equal(border is null ? 1 : 2, drawn.Groups["path"].Value.Count(c => c == 'm'));
            var (left, top) = (Value(drawn, "x"), Value(drawn, "y"));
            var right = left + numbers.Where((_, index) => index % 2 == 0).Max();
            var bottom = top + numbers.Where((_, index) => index % 2 == 1).Max();
            Assert.InRange(left, 69.9, 1010.1);
            Assert.InRange(right, 69.9, 1010.1);
            // The letters of the other words: placed from the start of their line, with the widened spaces.
            foreach (var line in body)
            {
                var start = Regex.Match(line, @"\\pos\((?<x>[\d.]+),(?<y>[\d.]+)\)");
                var (at, baseline) = (Value(start, "x"), Value(start, "y"));
                foreach (Match piece in Regex.Matches(line.Split(",,", 3)[^1][(line.Split(",,", 3)[^1].IndexOf('}') + 1)..],
                    @"(?<hidden>\{\\alpha&HFF&\})?(?<word>[^\s{}]+)(\{\\alpha\})?(\{\\fsp(?<gap>[\d.]+)\} \{\\fsp0\})?"))
                {
                    var to = at + metrics.Width(piece.Groups["word"].Value, size, 0)!.Value;
                    if (!piece.Groups["hidden"].Success)
                        Assert.True(left >= to + outline || right <= at - outline || top >= baseline || bottom <= baseline - size);
                    at = to + metrics.Width(" ", size, 0)!.Value + (piece.Groups["gap"].Success ? Value(piece, "gap") : 0);
                }
            }
        }
        // Six frames of entrance, past the final size and back to it, then one event until the next word.
        var first = events.Take(move + 1).Select(item => double.Parse(Regex.Match(item.Dialogue(0, 1), @"\\fscx([\d.]+)").Groups[1].Value,
            System.Globalization.CultureInfo.InvariantCulture)).ToArray();
        Assert.True(first.Max() > first[^1] && first[0] < first.Max());
        Assert.Equal(scale * 100, first[^1], 3);
        Assert.All(events, item => Assert.Contains(@"\alpha&HFF&", item.Dialogue(0, 1, masked: true).Split('\n').First(line => line.Contains(@"\p4"))));

        static IEnumerable<long> Range(long from, long to) { for (var frame = from; frame < to; frame++) yield return frame; }
        static double Value(Match match, string group) => double.Parse(match.Groups[group].Value, System.Globalization.CultureInfo.InvariantCulture);
    }

    [Fact]
    public void ALineThatOnlyFitsAtRestIsDividedAndAWordTooWideGrowsLess()
    {
        if (!File.Exists(Arial)) return;
        var metrics = FontMetrics.Load(Arial)!;
        // 940 pixels between the margins: the five words fit at rest and not with room to grow.
        var size = (int)(930 / metrics.Width("Você avistou a Terra inteira.", 1, 0)!.Value);
        SequenceAssEvent First(double scale, int size) => Text(Document(Words, new SetTextFinish(Segment,
            new(CaptionStyle: new(Size: size), Highlight: new("#FFE800", scale))))).Events[1];
        Assert.DoesNotContain("\\N", First(1, size).Dialogue(0, 1));
        Assert.Contains("\\N", First(1.3, size).Dialogue(0, 1));

        var wide = Text(Document(Words with { MaxWords = 1 }, new PutCaption(Segment, "w0", null, null, "Desproporcionadamente"),
            new SetTextFinish(Segment, new(CaptionStyle: new(Size: 88), Highlight: new("#FFE800", 1.5))))).Events[0];
        var grown = double.Parse(Regex.Match(wide.Dialogue(0, 1), @"\\fscx([\d.]+)").Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture) / 100;
        Assert.InRange(grown * metrics.Width("Desproporcionadamente", 88, 0)!.Value, 900, 940.01);
        Assert.InRange(grown, 1, 1.49);
    }

    [Fact]
    public void OnlyTheCaptionsWithALitWordGoToTheFileThatKeepsTheirColour()
    {
        var title = new PutTitle(Guid.NewGuid(), "Gancho", 0, 30, new());
        var lit = Text(Document(Words, new SetTextFinish(Segment, new(Highlight: new("#FFE800", 1.2))), title));
        Assert.Contains("YCbCr Matrix: None", lit.RenderWords());
        Assert.DoesNotContain("Gancho", lit.RenderWords());
        Assert.DoesNotContain("YCbCr", lit.RenderOthers());
        Assert.Single(Regex.Matches(lit.RenderOthers(), "Dialogue:"));
        var plain = Text(Document(Words, title));
        Assert.Null(plain.RenderWords());
        Assert.Equal(plain.Render(), plain.RenderOthers());
    }

    [Fact]
    public void LettersTheFontCannotMeasureOnlyChangeColour()
    {
        var document = Document(Words, new PutCaption(Segment, "w0", null, null, "Você avistou a Terra 🌍"),
            new SetTextFinish(Segment, new(CaptionStyle: new(), Highlight: new("#FFE800", 1.2))));
        var last = Text(document).Events[^1];
        Assert.EndsWith(@"Você avistou a Terra {\1c&H0000E8FF&}🌍{\1c}" + "\n", last.Dialogue(last.Start, last.End));
    }

    [Fact]
    public void WithoutAHighlightTheCaptionIsTheSameEventAsBefore()
    {
        var plain = Text(Document(Words)).Events.Single();
        Assert.Null(plain.Words);
        var manual = Text(Document(new PutCaption(Segment, "w0", 0, 60, "Você avistou a Terra inteira."))).Events.Single();
        Assert.Equal(manual.Dialogue(0, 60), plain.Dialogue(0, 60));
    }

    [Fact]
    public void AFontThatDoesNotExistIsReportedAndKeepsTheOldFallback()
    {
        var document = Document(Words, new SetTextFinish(Segment, new("Título", new(Font: "serif", Weight: "heavy"), new(Font: "Montserrat"), Highlight: null)),
            new PutTitle(Guid.NewGuid(), "Gancho", 0, 30, new()));
        var warnings = SequenceTextWarnings.Find(document, new Dictionary<Guid, EditDocument>());
        Assert.All(warnings, warning => Assert.Equal("font-missing", warning.Code));
        Assert.Contains(warnings, warning => warning.TrackId == "captions" && warning.SegmentId == Segment && warning.Message.Contains("«Montserrat»"));
        Assert.Contains(warnings, warning => warning.TrackId == SequenceAssembler.TitleTrackId && warning.Message.Contains("negrito"));
        Assert.Equal(2, warnings.Length);
        var fallback = new SequenceFonts().Resolve(new(Font: "Montserrat"));
        Assert.Equal(new SequenceFonts().Resolve(new()).Family, fallback.Family);
        Assert.Empty(SequenceTextWarnings.Find(Document(Words, new SetTextFinish(Segment, new(CaptionStyle: new()))), new Dictionary<Guid, EditDocument>()));

        // A cut names its own font; Arial is the starting point of every style, never a request.
        EditDocument Cut(string font) => new(1, 0, 2, new(), new(), new(true, [], CaptionStyles.Custom, new(font, null, null, null, null)));
        Assert.Contains("«Fonte Que Nao Existe»", SequenceTextWarnings.MissingFont(Cut("Fonte Que Nao Existe")));
        Assert.Null(SequenceTextWarnings.MissingFont(Cut("Arial")));
    }

    [Fact]
    public void AHighlightWithoutWordTimesIsReported()
    {
        var document = Document(new PutCaption(Segment, "manual", 0, 60, "Texto livre"), new SetTextFinish(Segment, new(Highlight: new("#FFE800", 1.2))));
        Assert.Equal("highlight-without-words", Assert.Single(SequenceTextWarnings.Find(document, new Dictionary<Guid, EditDocument>())).Code);
        Assert.Null(Assert.Single(Text(document).Events).Words);
    }

    // Documents from before the assembly have captions and no entry for their segments.
    [Fact]
    public void AnOldSequenceWithoutAssemblyHasNothingToWarnAbout()
    {
        var old = Document(Words) with { Version = 1, Assembly = null };
        Assert.Contains(old.Tracks, track => track.Kind == "captions" && track.Items.Count != 0);
        Assert.Empty(SequenceTextWarnings.Find(old, new Dictionary<Guid, EditDocument>()));
        Assert.Empty(SequenceCaptionContrast.Looks(old.Plan(), 0, old.DurationFrames));
    }

    private static string Arial => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Fonts), "arialbd.ttf");

    private static SequenceAssDocument Text(SequenceDocument document) => document.Plan().Text(document.Whole());

    private static SequenceDocument Document(params AssemblyOperation[] operations)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mkv", new string('a', 64), 0, 2_000_000,
            [new(0, "video", new(1, 90_000), 0, 180_000, null)]);
        var entry = SequenceAssembler.FromCut(new(Segment, null, null, "Fonte", 0, 2, null, []), 0, false, true);
        var assembly = SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), operations, false,
            new Dictionary<int, AssemblySegment>(), Enumerable.Range(0, operations.Length).ToDictionary(index => index, _ => Transcript));
        return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", source, []), "Teste", assembly);
    }
}

file static class Plans
{
    internal static SequenceRenderPlan Plan(this SequenceDocument document) => new(document, new Dictionary<Guid, EditDocument>());
    internal static SequenceReviewSpec Whole(this SequenceDocument document) =>
        new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), "export", null, null, null, null, null, null).Resolve(document, null);
}
