using System.Text.Json;
using ClipForge.Api.Services.Editing;

namespace ClipForge.Api.Tests;

/// <summary>A refusal says what to do, to the person who reads it on the screen and to whoever wrote the request.</summary>
public sealed class SequenceMessagesTests
{
    [Theory]
    [InlineData("""{"contract":"clipforge.sequence-operations","schema":"x"}""", "schema: campo desconhecido", "version: use 1", "operations: informe uma lista")]
    [InlineData("""{"contract":"a","contract":"clipforge.sequence-operations"}""", "contract: campo repetido")]
    [InlineData("""{"contract":"outro","version":"1","requestId":7,"expectedCurrentRevisionId":"00000000-0000-0000-0000-000000000000","name":" ","operations":[]}""",
        "contract: use «clipforge.sequence-operations»", "version: use 1", "requestId: informe", "expectedCurrentRevisionId: informe", "name: informe", "operations: informe")]
    [InlineData("[]", "Envie um objeto JSON.")]
    public void ARequestOfOperationsSaysWhichFieldIsWrong(string payload, params string[] expected)
    {
        using var json = JsonDocument.Parse(payload);
        var message = Assert.Throws<ArgumentException>(() => SequenceAssemblyContract.Parse(json.RootElement)).Message;
        Assert.All(expected, text => Assert.Contains(text, message));
    }

    [Theory]
    [InlineData("""{"schema":"clipforge.sequence-review","version":1,"requestId":"11111111-1111-1111-1111-111111111111","mode":"frame","region":{}}""", "«region»")]
    [InlineData("""{"schema":"clipforge.sequence-review","version":1,"requestId":"11111111-1111-1111-1111-111111111111","mode":"reframing","personFraming":{"size":"0.5"}}""", "«personFraming.size»")]
    public void ARequestOfReviewSaysWhichFieldIsWrong(string payload, string field)
    {
        using var json = JsonDocument.Parse(payload);
        Assert.Contains(field, Assert.Throws<ArgumentException>(() => SequenceReviewRequest.Parse(json.RootElement)).Message);
    }
}
