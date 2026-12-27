using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Editing;

/// <summary>
/// One case or more for each code of <see cref="EditRefusal"/>, with the data that go to the screen (docs/index.html#cor-recusas). The tests of the server ask it to
/// produce them and the ones of the screen make the sentence of each (frontend/tests/sequenceColorWords.test.ts): a value whose name one side changed fails on one of them.
/// </summary>
internal static class RefusalCases
{
    /// <summary>What the cases that only the API makes are <c>on</c>; the others are refused by Core.</summary>
    public const string Request = "request";

    public static JsonNode[] All { get; } = [.. JsonNode.Parse(File.ReadAllText(RepositoryRoot.PathOf("backend", "tests", "Shared", "edit-refusals.json")))!["cases"]!.AsArray().Select(one => one!)];

    /// <summary>What a test is called by: the code, and the name when a code has more cases.</summary>
    public static string NameOf(JsonNode one) => $"{one["refusal"]!["code"]}: {one["name"]}";

    /// <param name="error">Null when nothing was refused.</param>
    public static void Same(JsonNode one, Exception? error) => Same(one, JsonSerializer.SerializeToNode(EditRefusal.Find(error), JsonSerializerOptions.Web));

    /// <param name="refusal">As an answer of the API carries it.</param>
    public static void Same(JsonNode one, JsonNode? refusal) =>
        Assert.True(JsonNode.DeepEquals(one["refusal"], refusal), $"{NameOf(one)}\nno arquivo: {one["refusal"]!.ToJsonString()}\nno servidor: {refusal?.ToJsonString() ?? "nada"}");
}
