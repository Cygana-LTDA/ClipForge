using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The fast transparency in the record: every place that fades, and a segment that keeps the exact way.</summary>
internal static partial class SequenceRecordCases
{
    internal static IReadOnlyList<string> FadeNames => FadeBuilders.Keys.ToArray();

    private static readonly Dictionary<string, Func<RecordCase>> FadeBuilders = new() { ["v3-transparencia-rapida"] = FastFades };

    private static RecordCase FastFades()
    {
        var edits = Cuts([new("Fade sem acabamento", 0, .5), new("Some e volta", 1, 1.5), new("Passa pelo preto", 2, 2.5), new("Exato", 3, 3.5)], captions: false);
        return new("v3-transparencia-rapida", Assemble(Historical(Plain, edits, 9), edits, "Rápida", FadeEdits(true)), edits.Documents,
            [Export, new("no-meio-da-passagem", "segment", 28, 40)]);
    }

    /// <summary>The same edit with and without the option, for whoever compares the two.</summary>
    internal static SequenceDocument FadingDocument(SequenceSource source, bool? fast, bool? last = false) => Assemble(
        SequenceProjection.Build(Id(5, 9), "Cortes", source, Enumerable.Range(0, 4).Select(index =>
            new SequenceSegmentInput(Id(1, index), null, null, $"{index}", index, index + .5m, null, [])).ToArray()), null, "Rápida", FadeEdits(fast, last));

    private static AssemblyOperation[] FadeEdits(bool? fast, bool? last = false) =>
    [
        new SetFade(Id(1, 0), "video", 6, 5),
        new SetVideoFinish(Id(1, 1), new("fill", "transparent", Transition: new("dissolve", 6), Keys: Keys(("opacity", [new(4, 1, "ease-in"), new(9, .2), new(14, 1)]),
                ("x", [new(0, -30), new(7, 30)]), ("scaleX", [new(0, 1.2)]), ("scaleY", [new(0, 1.2)])),
            Live: new Dictionary<string, LiveMotion> { ["x"] = new(new("ping-pong", Passes: 2)), ["rotation"] = new(Wobble: new(1, 2, .5, 7)) })),
        new SetVideoFinish(Id(1, 2), new(Background: "black", Transition: new("dip-black", 8))),
        new SetVideoFinish(Id(1, 3), new(Transition: new("dissolve", 6))),
        new SetFastFade(null, fast), new SetFastFade(Id(1, 3), last)
    ];
}
