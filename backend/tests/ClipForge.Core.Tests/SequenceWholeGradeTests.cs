using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>The colour of the whole sequence in the document: where it lives, what it refuses, and what it leaves as it was.</summary>
public sealed class SequenceWholeGradeTests
{
    private static readonly Guid First = Guid.NewGuid(), Second = Guid.NewGuid();
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static readonly GradeDocument Warm = Document(new GradeLayer("a", "adjust", Values: new Dictionary<string, double> { ["temperature"] = .2 }));

    [Fact]
    public void ItLivesInTheSequenceAndTakingItBackLeavesNoTrace()
    {
        var plain = Text(Edit());
        Assert.DoesNotContain("\"grade\"", plain);
        Assert.Equal(plain, Text(Edit(new SetSequenceGrade(Warm), new SetSequenceGrade(null))));

        var document = Edit(new SetSequenceGrade(Warm));
        var read = JsonSerializer.Deserialize<SequenceDocument>(JsonSerializer.Serialize(document, Json), Json)!.Assembly!;
        Assert.Equal(Grading.Write(Warm), Grading.Write(read.Grade!));
        Assert.All(read.Segments, segment => Assert.Null(segment.VideoFinish));
        var operation = JsonSerializer.Deserialize<AssemblyOperation>($$"""{"op":"grade-sequence","settings":{{Grading.Write(Warm)}}}""", Json);
        Assert.Equal(Grading.Write(Warm), Grading.Write(Assert.IsType<SetSequenceGrade>(operation).Settings!));
        Assert.ThrowsAny<JsonException>(() => JsonSerializer.Deserialize<AssemblyOperation>("""{"op":"grade-sequence"}""", Json));
    }

    [Fact]
    public void TheClockIsTheOneOfTheSequenceAndCuttingDoesNotMoveIt()
    {
        var moving = Document(new GradeLayer("a", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(119, 1)] }));
        var cut = Edit(new SetSequenceGrade(moving), new DeleteSegment(First, "close"));
        Assert.Equal(Grading.Write(moving), Grading.Write(cut.Assembly!.Grade!));
        // Kept as it is after a cut, and refused when it is written anew beyond the end.
        Assert.Contains("vai até o quadro 119, e a sequência tem 60 quadros", Refused(new DeleteSegment(First, "close"), new SetSequenceGrade(moving)));
    }

    [Theory]
    [InlineData("hdr", "transfer", "hlg")]
    [InlineData("log", "profile", "s-log3")]
    public void AConversionBelongsToTheRecordingAndStandsStill(string type, string option, string value)
    {
        var layer = new GradeLayer("a", type, Options: new Dictionary<string, string> { [option] = value });
        Assert.Contains("trecho", Refused(new SetSequenceGrade(Document(layer))));
        var moving = layer with { Values = null, Keys = new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(10, 1)] } };
        Assert.Contains("não pode ser animada", Refused(new SetVideoFinish(First, new(Grade: Document(moving)))));
    }

    [Fact]
    public void ATechnicalTableBelongsToTheRecordingAndACreativeOneMayServeAll()
    {
        GradeDocument Table(string role) => Document(new GradeLayer("a", "lut", Options: new Dictionary<string, string> { ["table"] = new string('a', 64), ["role"] = role }));
        Assert.Contains("trecho", Refused(new SetSequenceGrade(Table("technical"))));
        Assert.NotNull(Edit(new SetSequenceGrade(Table("creative"))).Assembly!.Grade);
    }

    private static GradeDocument Document(params GradeLayer[] layers) => new(Grading.Version, Grading.MathVersion, layers);
    private static string Text(SequenceDocument document) => JsonSerializer.Serialize(document.Assembly, Json);
    private static string Refused(params AssemblyOperation[] operations) => Assert.Throws<AssemblyOperationException>(() => Edit(operations)).Message;

    private static SequenceDocument Edit(params AssemblyOperation[] operations)
    {
        var source = new SequenceSource(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0, 4_000_000, [new(0, "video", new(1, 30), 0, 120, null)]);
        SequenceSegmentInput[] inputs = [new(First, null, null, "Um", 0, 2, null, []), new(Second, null, null, "Dois", 2, 4, null, [])];
        var assembly = new SequenceAssembly(120, SequenceAssembler.DefaultTracks,
            [SequenceAssembler.FromCut(inputs[0], 0, false, false), SequenceAssembler.FromCut(inputs[1], 60, false, false)]);
        return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Original", source, inputs), "Teste", SequenceAssembler.Apply(assembly, operations, false,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>()));
    }
}
