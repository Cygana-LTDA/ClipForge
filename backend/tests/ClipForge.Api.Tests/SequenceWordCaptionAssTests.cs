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
        Assert.Contains("Você avistou", bodies[0]);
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
