using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Core.Tests;

/// <summary>
/// One file says what <c>edit.json</c> accepts (<c>cases-edit.json</c>), and adlib and the Core both read it: a field or a refusal
/// known by one side only fails here or in <c>verticalad/tests/comum/test_edit_shared_cases.py</c>.
/// </summary>
public sealed class VerticalAdEditSharedCasesTests
{
    private const string Nobody = "nobodyUses";
    private static readonly JsonNode Shared = JsonNode.Parse(VerticalAdEditContractTests.Read("cases-edit.json"))!;

    // Whatever the reader looks up in a document is written as a text in its source; the texts with _ are codes of errors.
    private static readonly string[] Names = [.. new[] { "VerticalAdEditContract.cs", "VerticalAdContractSupport.cs" }
        .SelectMany(file => Regex.Matches(File.ReadAllText(Path.Combine(VerticalAdEditContractTests.FindRepositoryRoot()!,
            "backend", "src", "ClipForge.Core", "VerticalAds", file)), "\"([A-Za-z][A-Za-z0-9]*)\"")).Select(match => match.Groups[1].Value).Distinct()];

    [Fact]
    public void Every_example_is_in_the_file() => Assert.Equal(
        Directory.EnumerateFiles(Path.Combine(AppContext.BaseDirectory, "Fixtures", "vertical-ad"), "edit-*.json").Select(Path.GetFileName).Order(StringComparer.Ordinal),
        Shared["examples"]!.AsObject().Select(example => example.Key).Order(StringComparer.Ordinal));

    [Fact]
    public void The_examples_and_the_cases_are_worth_the_same_here()
    {
        var all = Shared["examples"]!.AsObject().Select(example => (Name: example.Key, Text: VerticalAdEditContractTests.Read(example.Key), Case: example.Value!))
            .Concat(Shared["cases"]!.AsArray().Select(item => (Name: item!["name"]!.GetValue<string>(), Text: Changed(item).ToJsonString(), Case: item)));
        Assert.All(all, item =>
        {
            var result = VerticalAdEditContract.Parse(item.Text);
            Assert.True(result.IsValid == (item.Case["valid"]!.GetValue<bool>() || item.Case["coreAccepts"] is not null), $"{item.Name}: {string.Join("; ", result.Errors)}");
        });
    }

    public static IEnumerable<object[]> Places => Shared["objects"]!.AsArray().Select((place, index) => new object[] { index, place!["at"]!.GetValue<string>() });

    [Theory]
    [MemberData(nameof(Places))]
    public void Each_object_takes_the_fields_of_the_file(int index, string at)
    {
        var place = Shared["objects"]![index]!;
        var edit = Changed(place);
        var target = At(edit, at).AsObject();
        Assert.Empty(VerticalAdEditContract.Parse(edit.ToJsonString()).Errors);
        var known = new HashSet<string>(StringComparer.Ordinal);
        foreach (var value in new[] { """[{"?": 0}]""", "1" })
        {
            var stranger = Answer([Nobody], value);
            // A field is known when the answer about it is not the one about a name nobody uses. Most are not: they are asked together first.
            foreach (var some in Names.Where(name => !known.Contains(name) && !target.ContainsKey(name)).Chunk(16).Where(some => !Strangers(some)))
                known.UnionWith(some.Where(name => !Strangers([name])));
            known.UnionWith(Names.Where(name => !known.Contains(name) && target.ContainsKey(name) && !Strangers([name])));

            bool Strangers(string[] some) => Answer(some, value).SetEquals(some.SelectMany(name => stranger.Select(said => said.Replace(Nobody, name, StringComparison.Ordinal))));
        }
        var expected = place["fields"]!.AsArray().Concat(place["later"]?.AsArray() ?? []).Select(name => name!.GetValue<string>());
        Assert.Equal(expected.Order(StringComparer.Ordinal), known.Order(StringComparer.Ordinal));

        HashSet<string> Answer(string[] some, string value)
        {
            var before = some.Select(name => target[name]).ToArray();
            foreach (var name in some) target[name] = JsonNode.Parse(value);
            HashSet<string> answer = [.. VerticalAdEditContract.Parse(edit.ToJsonString()).Errors.Select(error => error.ToString())];
            foreach (var (name, old) in some.Zip(before))
            {
                if (old is null) target.Remove(name);
                else target[name] = old;
            }
            return answer;
        }
    }

    /// <summary>The document of the file without the paths of <c>remove</c> and with <c>set</c> ({path: value}) put in it.</summary>
    private static JsonNode Changed(JsonNode change)
    {
        var edit = Shared["edit"]!.DeepClone();
        foreach (var path in change["remove"]?.AsArray() ?? [])
        {
            var (parent, name) = Split(path!.GetValue<string>());
            At(edit, parent).AsObject().Remove(name);
        }
        foreach (var (path, value) in change["set"]!.AsObject())
        {
            var (parent, name) = Split(path);
            At(edit, parent)[name] = value?.DeepClone();
        }
        return edit;

        static (string Parent, string Name) Split(string path)
        {
            var dot = path.LastIndexOf('.');
            return (path[..Math.Max(dot, 0)], path[(dot + 1)..]);
        }
    }

    private static JsonNode At(JsonNode node, string path) => path.Split('.', StringSplitOptions.RemoveEmptyEntries)
        .Aggregate(node, (at, step) => at is JsonArray list ? list[int.Parse(step)]! : at[step]!);
}
