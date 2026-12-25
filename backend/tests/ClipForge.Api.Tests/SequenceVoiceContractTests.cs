using System.Text.Json;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed class SequenceVoiceContractTests
{
    [Fact]
    public void TheApiAnnouncesTheVoiceWithTheNumbersOfTheCore()
    {
        var voice = JsonSerializer.SerializeToElement(SequenceAssemblyContract.Capabilities(), SequenceAssemblyContract.Json)
            .GetProperty("finishing").GetProperty("voice");
        Assert.Equal(["lowCut", "noise", "body", "clarity", "deEss", "compress", "clean"], voice.GetProperty("parts").EnumerateArray().Select(part => part.GetString()!));
        Assert.Equal((SequenceVoice.MinStrength, SequenceVoice.MaxStrength), (voice.GetProperty("minStrength").GetInt32(), voice.GetProperty("maxStrength").GetInt32()));
        Assert.Equal("""{"part":"clean","replaces":"noise","installed":false}""", voice.GetProperty("cleaner").GetRawText());
        Assert.Equal(["street", "wind", "crowd"], voice.GetProperty("presets").EnumerateObject().Select(preset => preset.Name));
        // What is announced goes back as it is: a preset is a valid setting.
        foreach (var preset in voice.GetProperty("presets").EnumerateObject())
            Assert.Equal(SequenceVoice.Presets[preset.Name], preset.Value.Deserialize<VoiceFinish>(SequenceAssemblyContract.Json));
    }

    [Fact]
    public void TheMontageReadsTheVoiceAndNamesAnUnknownPart()
    {
        ClipMontage Parse(string voice)
        {
            using var json = JsonDocument.Parse($$$"""{"expectedCurrentRevisionId":null,"voice":{{{voice}}},"segments":[{"voice":{}}]}""");
            return SequenceMontageContract.Parse(json.RootElement);
        }
        var montage = Parse("""{"noise":40}""");
        Assert.Equal(new VoiceFinish(Noise: 40), montage.Voice);
        Assert.Equal(new VoiceFinish(), montage.Segments![0]!.Voice);
        Assert.Equal(new VoiceFinish(Clean: 70, Clarity: 20), Parse("""{"clean":70,"clarity":20}""").Voice);
        Assert.Equal("voice.eco", Assert.Throws<MontageException>(() => Parse("""{"eco":40}""")).Problems[0].Field);
    }
}
