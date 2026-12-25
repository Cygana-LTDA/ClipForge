using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The picture of the horizontal in the record: originals and B-roll of other shapes, finishes, zoom, saved cuts and layouts.</summary>
internal static partial class SequenceRecordCases
{
    internal static IReadOnlyList<string> PictureNames => PictureBuilders.Keys.ToArray();

    private static readonly Dictionary<string, Func<RecordCase>> PictureBuilders = new() { ["v6-imagem"] = LyingPicture, ["v6-montagem"] = LyingMontage };

    /// <summary>A phone recording, standing and with pixels that are not square, shown whole over its own blur where nobody says otherwise.</summary>
    private static RecordCase LyingPicture()
    {
        var edits = Cuts([new("Corte aproximado", 6, 7, new(1.3, .1, .1)), new("Corte recortado", 8, 9, new(1, 0, 0, .2, .1, .6, .8))], captions: false);
        var original = SequenceProjection.Build(Id(5, 30), "Original", Plain, [new(Id(1, 30), null, null, Plain.FileName, 0, 5, null, []),
            .. edits.Rows.Select((row, index) => new SequenceSegmentInput(Id(1, 40 + index), row.Id, row.ClipId, edits.Cuts[index].Title,
                (decimal)edits.Cuts[index].Start, (decimal)edits.Cuts[index].End, null, []))], "horizontal", new(1080, 1920, .75, "fit", "blur"));
        var document = Assemble(original, edits, "Imagem", new SplitSegment(Id(1, 30), Id(1, 31), 30), new SplitSegment(Id(1, 31), Id(1, 32), 60), new SplitSegment(Id(1, 32), Id(1, 33), 90),
            new SetVideoFinish(Id(1, 31), new("fill", "black", Transition: new("slide-left", 10), Keys: Keys(("rotation", [new(0, 0), new(29, 4)])))),
            new SetVideoFinish(Id(1, 32), new("fill", "black", Framing: new([new(0, .5, .2), new(29, .5, .6, "ease-in-out")], .9, 16d / 9))),
            new ZoomSegment(Id(1, 33), "in", 95, null, new(.5, .4, .2, .2), 1.4, 6, null),
            new PutBroll(Id(6, 30), Still.Id, 40, 50, true), new PutBroll(Id(6, 31), Film.Id, 60, 75, true, new("fit", "blur")), new PutBroll(Id(6, 32), Still.Id, 80, 88, true, new("fit", "black")));
        return new("v6-imagem", document, edits.Documents, [Export, new("dentro-do-broll", "segment", 65, 85), new("prancha", "board", Board: 4)]);
    }

    private static RecordCase LyingMontage()
    {
        MontageLayout empty = new(null, null, null, null, null, null, null, null, null, null, null, null);
        MontageView left = new([new(null, .25, .5, null)], .8), right = new([new(2, .7, .5, null), new(3, .8, .5, null)], .8);
        var montage = new ClipMontage(SequenceMontage.Contract, 1, Id(4, 30), null, "Montagem", null, null,
        [
            new("Sem layout", 0, 1, null, null, null, null), new("Inteira", 1, 2, null, empty with { Kind = "fit", Background = "black" }, null, null),
            new("Lado a lado", 2, 3, null, empty with { Kind = "split", Left = left, Right = right, DividerX = 1100, Gap = 16 }, null, null),
            new("Câmera", 3, 4, null, empty with { Kind = "camera-game", Camera = new(0, .6, .25, .4), CameraWidth = 560, CameraSide = "right", Game = new([new(null, .7, .4, null)], .9) }, null, null),
            new("Tela cheia", 4, 5, null, empty with { Kind = "full-screen", View = left }, null, null)
        ], null, null, null);
        return new("v6-montagem", SequenceMontage.Compile(montage, new(Id(5, 31), Plain, 1920, 1080, null, Format: "horizontal")).Document, NoEdits, [Export, new("lado-a-lado", "segment", 65, 85)]);
    }
}
