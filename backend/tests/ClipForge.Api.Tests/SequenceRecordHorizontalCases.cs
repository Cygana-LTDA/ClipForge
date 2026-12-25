using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The horizontal sequences of the record, kept apart from the vertical ones, which nobody records again.</summary>
internal static partial class SequenceRecordCases
{
    internal static IReadOnlyList<string> HorizontalNames => HorizontalBuilders.Keys.ToArray();

    private static readonly Dictionary<string, Func<RecordCase>> HorizontalBuilders = new()
    {
        ["v6-cortes-com-som"] = LyingCuts,
        ["v6-graficos"] = LyingGraphics,
        ["v6-textos"] = LyingTexts
    };

    /// <summary>An animation over the horizontal video, at the exact size of the screen, inside a cut and across one.</summary>
    private static RecordCase LyingGraphics()
    {
        var basis = LyingCuts();
        var document = Assemble(basis.Document, null, "Gráficos", new PutGraphics(Id(6, 6), Id(7, 2), Id(7, 3), 100, 160, 20, .8),
            new PutGraphics(Id(6, 7), Id(7, 2), Id(7, 3), 0, 9, 90));
        return new("v6-graficos", document, NoEdits, [Export, new("trecho-dentro-do-grafico", "segment", 50, 95), new("som", "audio", 20, 50)]);
    }

    /// <summary>What the horizontal does today: pieces of the original that fill the screen, with fades and a mix.</summary>
    private static RecordCase LyingCuts()
    {
        var ids = Enumerable.Range(0, 3).Select(index => Id(1, 20 + index)).ToArray();
        var original = SequenceProjection.Build(Id(5, 20), "Original", Plain,
            [new(ids[0], null, null, Plain.FileName, 0, 12, null, [])], "horizontal");
        var document = Assemble(original, null, "Deitado", new SplitSegment(ids[0], ids[1], 60), new SplitSegment(ids[1], ids[2], 150),
            new DeleteSegment(ids[1], "close"), new TrimSegment(ids[2], 0, 90, null, "close"), new SetFade(ids[0], "video", 6, 0),
            new SetFade(ids[2], "audio", 0, 15), new SetTrackMix("audio", new(-3)));
        return new("v6-cortes-com-som", document, NoEdits, [Export, new("trecho", "segment", 50, 70), new("prancha", "board", Board: 4), new("som", "audio")]);
    }
}
