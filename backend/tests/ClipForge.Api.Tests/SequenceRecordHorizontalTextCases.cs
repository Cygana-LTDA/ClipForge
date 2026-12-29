using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

internal static partial class SequenceRecordCases
{
    /// <summary>The text of the horizontal: what each kind draws, where it rests and where its lines break.</summary>
    private static RecordCase LyingTexts()
    {
        var edits = Cuts([new("Do corte", 0, 1.9, Style: CaptionStyles.Gaming)], captions: false);
        var ids = Enumerable.Range(0, 5).Select(index => Id(1, 30 + index)).ToArray();
        var basis = SequenceProjection.Build(Id(5, 21), "Original", Plain,
            [new(ids[0], null, null, Plain.FileName, 0, 12, null, []), new(ids[4], edits.Rows[0].Id, edits.Rows[0].ClipId, "Do corte", 0, 1.9m, null, [])], "horizontal");
        WordCaptions Spoken(int segment, int words, CaptionPosition? position = null) =>
            new(ids[segment], Transcript.RevisionId, Transcript.ContentHash, words, Position: position);
        var document = Assemble(basis, edits, "Textos deitados",
            new SplitSegment(ids[0], ids[1], 60), new SplitSegment(ids[1], ids[2], 120), new SplitSegment(ids[2], ids[3], 180),
            Spoken(0, 5), new SetTextFinish(ids[0], new("Título do trecho", CaptionStyle: SequenceGeometry.Horizontal.TextPresets["clean-caption"], Highlight: new("#FFE800", 1.2))),
            Spoken(1, 3), new SetTextFinish(ids[1], new(CaptionStyle: new(Size: 64, Align: "left", Outline: 0, Shadow: 0, X: 336, Y: 900),
                Highlight: new("#101010", 1.15, new("#FFD400", 14, 16, 4, 6, .12)))),
            new PutCaption(ids[2], "sem-estilo", 0, 20, "Legenda sem estilo escolhido"), new PutCaption(ids[2], "no-alto", 25, 50, "Outra, no alto"),
            new LayoutCaption(ids[2], "no-alto", null, new(960, 200)),
            Spoken(4, 5), new PutTitle(Id(6, 20), "DUAS CORES\nna tela deitada", 60, 120, new(Size: 100, X: 960, Y: 240), ["#FFFFFF", "#FFD400"], 4, 6,
                Keys(("x", [new(0, -600, "ease-out"), new(16, 960)]))));
        return new("v6-textos", document, edits.Documents,
            [Export, new("quadro-da-caixa", "frame", 70), new("leitura", RecordWindow.Measuring), new("so-titulos", "segment", 60, 90, SequenceTitles.TrackId)]);
    }
}
