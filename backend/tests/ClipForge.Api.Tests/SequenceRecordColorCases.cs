using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The grades in the record (docs/index.html#cor-render): the graph and the names of the files it reads. The tables themselves are of the Core.</summary>
internal static partial class SequenceRecordCases
{
    internal static IReadOnlyList<string> ColorNames => ColorBuilders.Keys.ToArray();

    private static readonly Dictionary<string, Func<RecordCase>> ColorBuilders = new()
    {
        ["v6-cor"] = Colours, ["v6-cor-conversao"] = Converted, ["v6-cor-mascaras"] = () => Masks("v6-cor-mascaras", new("bt709", "tv")),
        ["v6-cor-mascaras-rgb"] = () => Masks("v6-cor-mascaras-rgb", new(null, "pc", Rgb: true))
    };

    // The colours, and not only the rows, change places: another order would not go unseen.
    private static readonly CubeLut Swap = CubeLut.Read("LUT_3D_SIZE 2\n0 0 0\n0 0 1\n0 1 0\n0 1 1\n1 0 0\n1 0 1\n1 1 0\n1 1 1\n"u8.ToArray());

    private static GradeDocument Grade(params GradeLayer[] layers) => new(1, 1, layers);
    private static GradeLayer Exposure(double value, string id = "base") => new(id, "adjust", Values: new Dictionary<string, double> { ["exposure"] = value });
    private static GradeLayer Rising(int from, int to) => new("sobe", "adjust", Keys: Keys(("exposure", [new(from, -.4), new(to, .3)])));
    private static GradeMaskPart Part(string type, string combine = GradeMasks.Add, bool invert = false, double strength = 1, params (string Name, double Value)[] values) =>
        new($"{type}-{combine}", type, combine, invert, strength, values.ToDictionary(value => value.Name, value => value.Value));

    /// <summary>One second for each grade, over a sequence with a colour of its own.</summary>
    private static SequenceDocument Graded(string name, string? format, GradeDocument? whole, params VideoFinish?[] finishes)
    {
        var ids = finishes.Select((_, index) => Id(1, 60 + index)).ToArray();
        var original = SequenceProjection.Build(Id(5, 60), "Original", Plain, [new(ids[0], null, null, Plain.FileName, 0, finishes.Length, null, [])], format);
        return Assemble(original, null, name, [.. ids.Skip(1).Select((id, index) => new SplitSegment(ids[index], id, 30 * (index + 1))),
            .. finishes.Select((finish, index) => (Finish: finish, Id: ids[index])).Where(entry => entry.Finish is not null).Select(entry => new SetVideoFinish(entry.Id, entry.Finish)),
            .. whole is null ? Array.Empty<AssemblyOperation>() : [new SetSequenceGrade(whole)]]);
    }

    /// <summary>Tables that stand still and that move, an imported one, the old controls, halation and grain, alone and under the colour of the sequence.</summary>
    private static RecordCase Colours()
    {
        var look = Grade(Exposure(.2), new("tom", "sepia"));
        var document = Graded("Cor", null, Grade(Exposure(-.1, "tudo")) with { Grain = new() },
            new(Fit: "fill", Background: "black", Grade: look with { Halation = new(), Grain = new(false) }),
            new(Transition: new("dissolve", 6), Grade: Grade(Rising(2, 9), Exposure(.1))),
            new(Keys: Keys(("brightness", [new(0, -.1), new(9, .1)]), ("contrast", [new(0, 1.2)]))),
            new(Grade: Grade(new GradeLayer("lut", "lut", Options: new Dictionary<string, string> { ["table"] = Swap.Sha256, ["role"] = "creative" })) with
                { Grain = new(Values: new Dictionary<string, double> { ["amount"] = 40, ["color"] = 30 }) }), null);
        return new("v6-cor", document, NoEdits, [Export, new("na-passagem", "segment", 28, 40), new("quadro", "frame", 33), new("prancha", "board", Board: 5)])
        { Prepare = (plan, _) => plan with { Color = new("bt709", "tv"), Luts = new Dictionary<string, CubeLut> { [Swap.Sha256] = Swap } } };
    }

    /// <summary>A Log recording that does not say its matrix, whole and with a mask. The segment that nobody converted leaves with the same marks.</summary>
    private static RecordCase Converted()
    {
        var log = new GradeLayer("conversao", "log", Options: new Dictionary<string, string> { ["profile"] = "v-log" });
        var document = Graded("Conversão", "horizontal", null, new("fill", "black", Grade: Grade(log, Exposure(.2))), null,
            new("fill", "black", Grade: Grade(log, Exposure(.3, "janela") with { Mask = new([Part(GradeMasks.Ellipse)]) })));
        return new("v6-cor-conversao", document, NoEdits, [Export, new("quadro", "frame", 45)]) { Prepare = (plan, _) => plan with { Color = new(null, null) { Silent = true }, FullRange = true, Recording = (1920, 1080) } };
    }

    /// <summary>Every kind of mask and of joint, still and moving, with the halo between the layers.</summary>
    private static RecordCase Masks(string name, SourceColor marks)
    {
        GradeLayer Placed(GradeLayer layer, bool invert, params GradeMaskPart[] parts) => layer with { Mask = new(parts, invert) };
        var moving = Part(GradeMasks.Ellipse) with { Keys = Keys(("x", [new(0, .2), new(9, .8)])) };
        var skin = Part(GradeMasks.Range, GradeMasks.Subtract, true, .5, ("lumaStart", .6), ("clean", 40), ("blur", .004));
        var document = Graded("Máscaras", "horizontal", null,
            new("fill", "black", Grade: Grade(Exposure(.1), Placed(Exposure(.4, "janela"), true, Part(GradeMasks.Rectangle), Part(GradeMasks.Gradient, GradeMasks.Subtract, strength: .3)) with { Strength = .7 })),
            new("fill", "black", Grade: Grade(Placed(Exposure(-.3, "segue"), false, moving, skin, Part(GradeMasks.Rectangle, GradeMasks.Intersect))) with { Halation = new() }),
            new("fill", "black", Grade: Grade(Rising(0, 5), Placed(Exposure(.4, "pessoa"), false, Part(GradeMasks.Person, values: ("blur", .01)), Part(GradeMasks.Range, GradeMasks.Intersect, values: ("lumaEnd", .5)),
                    Part(GradeMasks.Rectangle, values: ("width", .1))),
                Placed(Exposure(.2, "fundo"), true, Part(GradeMasks.Person)))));
        return new(name, document, NoEdits, [Export, new("janela-que-anda", "segment", 32, 38), new("quadro", "frame", 65)])
        {
            Prepare = (plan, folder) => plan with
            {
                Color = marks, Recording = (1920, 1080),
                People = new(plan.Document.Source, (1920, 1080), new Dictionary<(int, long), string?> { [(0, 0)] = Path.Combine(folder, "pessoa-0.nut"), [(0, 1)] = null })
            }
        };
    }
}
