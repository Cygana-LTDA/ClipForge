using System.Reflection;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests.Color;

/// <summary>What a screen reads of a refusal instead of its message (docs/index.html#cor-recusas).</summary>
public sealed class EditRefusalTests
{
    public static TheoryData<string> Cases => [.. RefusalCases.All.Where(one => (string)one["on"]! != RefusalCases.Request).Select(RefusalCases.NameOf)];

    [Theory]
    [MemberData(nameof(Cases))]
    public void ARefusalOfTheCoreHasTheDataOfTheFile(string name)
    {
        var one = RefusalCases.All.Single(entry => RefusalCases.NameOf(entry) == name);
        var grade = Grading.Read(one["grade"]!.ToJsonString());
        var length = (long?)one["length"] ?? 90;
        var error = Record.Exception(() =>
        {
            switch ((string)one["on"]!)
            {
                case "segment":
                    SequenceFinishing.Validate(new VideoFinish(Grade: grade, Keys: one["keys"].Deserialize<Dictionary<string, FinishKey[]>>(JsonSerializerOptions.Web)), length);
                    break;
                case "sequence": SequenceFinishing.ValidateSequence(grade, length); break;
                case "picture": Grading.Compile(grade); break;
                case "dropper": GradeWhitePicker.Pick([new(.5, .5, .5)], grade, (string)one["layer"]!, 0); break;
            }
        });
        RefusalCases.Same(one, error);
    }

    [Fact]
    public void EveryCodeHasACase() => Assert.Equal(
        typeof(EditRefusal).GetFields(BindingFlags.Public | BindingFlags.Static).Where(field => field.IsLiteral).Select(field => (string)field.GetRawConstantValue()!).Order(StringComparer.Ordinal),
        RefusalCases.All.Select(one => (string)one["refusal"]!["code"]!).Distinct().Order(StringComparer.Ordinal));

    [Fact]
    public void WhoeverRepeatsARefusalKeepsItsPlaceAndWhatHasOnlyAMessageHasNoData()
    {
        var first = EditRefusal.OfLayer(EditRefusal.LutMissing, "a", "a LUT não está neste computador.");
        Assert.Equal("Cor, camada a: a LUT não está neste computador.", first.Message);
        var away = EditRefusal.Carry(new InvalidOperationException("No outro projeto."), first, layer: "b", away: true);
        Assert.Equal(new EditRefusal("lut-missing", "a", Away: true), EditRefusal.Find(new AssemblyOperationException(2, "Lote.", away)));
        Assert.Null(EditRefusal.Find(EditRefusal.Carry(new ArgumentException("Outra."), new ArgumentException("Só o texto."))));
        Assert.Equal("frame: escolha um quadro.", EditRefusal.Field("frame", "Escolha um quadro.").Message);
    }
}
