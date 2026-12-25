using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The horizontal sequences of the record, kept apart from the vertical ones, which nobody records again.</summary>
internal static partial class SequenceRecordCases
{
    internal static IReadOnlyList<string> HorizontalNames => HorizontalBuilders.Keys.ToArray();

    private static readonly Dictionary<string, Func<RecordCase>> HorizontalBuilders = new()
    {
        ["v6-cortes-com-som"] = LyingCuts,
        ["v6-textos"] = LyingTexts
    };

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
