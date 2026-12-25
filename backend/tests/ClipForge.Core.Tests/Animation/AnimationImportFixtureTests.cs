using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Tests.Animation;

/// <summary>
/// <c>clipforge.animation-import</c> v1 fixtures (<c>animation/fixtures/imports/</c>): the envelope, the basis checks
/// against the project's state (<c>expectation*.json</c>, a harness format) and the document validated with the shared
/// default context, exactly as the API runs them before writing anything. Issues are compared as a set of
/// (severity, code, path), with document paths prefixed by <c>/document</c>.
/// </summary>
public sealed class AnimationImportFixtureTests
{
    public static TheoryData<string> ImportFixtures() => new(AnimationFixtures.ExpectedFiles("imports"));

    [Theory]
    [MemberData(nameof(ImportFixtures))]
    public void Import_fixture_produces_exactly_the_expected_issues(string expectedFile)
    {
        var expectedPath = AnimationFixtures.FullPath(expectedFile);
        using var expected = JsonDocument.Parse(File.ReadAllBytes(expectedPath));
        var root = expected.RootElement;
        var directory = Path.GetDirectoryName(expectedPath)!;
        var bytes = File.ReadAllBytes(Path.Combine(directory, root.GetProperty("import").GetString()!));
        var expectation = LoadExpectation(Path.Combine(directory, root.GetProperty("expectation").GetString()!));
        var context = AnimationFixtures.LoadContext(Path.GetFullPath(Path.Combine(directory, root.GetProperty("context").GetString()!)));

        var parsed = AnimationImport.Parse(bytes);
        IReadOnlyList<AnimationIssue> issues = parsed.Issues;
        var valid = parsed.Valid;
        AnimationImportResult? result = null;
        if (parsed.Envelope is { } envelope)
        {
            result = AnimationImport.Validate(envelope, expectation, context);
            issues = result.Issues;
            valid = result.Valid;
            Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(bytes)), envelope.ImportSha256);
            Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(envelope.Document)), envelope.DocumentSha256);
        }

        var actual = issues.Select(issue => (issue.Severity, issue.Code, issue.Path)).OrderBy(item => item).ToArray();
        var wanted = root.GetProperty("issues").EnumerateArray()
            .Select(item => (item.GetProperty("severity").GetString()!, item.GetProperty("code").GetString()!, item.GetProperty("path").GetString()!))
            .OrderBy(item => item).ToArray();
        Assert.True(wanted.SequenceEqual(actual), $"{expectedFile}: esperado [{string.Join("; ", wanted)}], obtido [{string.Join("; ", actual)}]");
        Assert.Equal(root.GetProperty("valid").GetBoolean(), valid);
        Assert.All(issues, issue => Assert.False(string.IsNullOrWhiteSpace(issue.Message)));
        if (valid)
        {
            Assert.NotNull(result!.Composition);
            // The revision is the document member as written: validating those bytes alone gives the same composition hash.
            var alone = AnimationDocumentValidator.Validate(parsed.Envelope!.Document, context);
            Assert.True(alone.Valid);
            Assert.Equal(alone.Composition!.DocumentSha256, result.Composition!.DocumentSha256);
        }
    }

    [Fact]
    public void Expectation_files_name_the_sha256_of_the_shared_test_manifest()
    {
        var manifest = AnimationFixtures.LoadManifest(AnimationFixtures.FullPath("manifest", "animation.manifest.json"));
        foreach (var name in new[] { "expectation.json", "expectation-empty.json", "expectation-horizontal.json" })
            Assert.Equal(manifest.Sha256, LoadExpectation(AnimationFixtures.FullPath("imports", name)).ManifestSha256);
    }

    [Fact]
    public void The_document_bytes_are_the_member_text_as_written()
    {
        var path = AnimationFixtures.FullPath("imports", "valid", "narrated.import.json");
        var text = File.ReadAllText(path);
        var envelope = AnimationImport.Parse(File.ReadAllBytes(path)).Envelope!;
        var document = Encoding.UTF8.GetString(envelope.Document);
        Assert.StartsWith("{", document);
        Assert.Contains(document, text, StringComparison.Ordinal); // a substring of the file: nothing reformatted
        Assert.Equal("pixel", envelope.Basis.Brand);
        Assert.Equal(Guid.Parse("d1000000-0000-4000-8000-000000000001"), envelope.Basis.Narration!.TranscriptRevisionId);
    }

    [Fact]
    public void Stale_is_reported_only_for_a_moved_revision_or_manifest()
    {
        var context = AnimationFixtures.DefaultContext;
        var envelope = AnimationImport.Parse(File.ReadAllBytes(AnimationFixtures.FullPath("imports", "invalid", "basis-stale.import.json"))).Envelope!;
        var expectation = LoadExpectation(AnimationFixtures.FullPath("imports", "expectation.json"));
        Assert.True(AnimationImport.Validate(envelope, expectation, context).Stale);
        // Right project and revision, same manifest: only the project mismatch would remain, which is not "stale" (422).
        var otherProject = expectation with { ProjectId = Guid.NewGuid(), CurrentRevisionId = envelope.Basis.ExpectedCurrentRevisionId,
            ManifestSha256 = envelope.Basis.ManifestSha256 };
        var result = AnimationImport.Validate(envelope, otherProject, context);
        Assert.False(result.Valid);
        Assert.False(result.Stale);
        Assert.Equal([AnimationImportCodes.ProjectMismatch], result.Issues.Select(issue => issue.Code));
    }

    [Fact]
    public void An_import_larger_than_the_envelope_limit_is_json_invalid()
    {
        var padding = new string(' ', AnimationExchangeContracts.MaxImportBytes);
        var result = AnimationImport.Parse(Encoding.UTF8.GetBytes("{" + padding + "}"));
        Assert.False(result.Valid);
        Assert.Equal(AnimationIssueCodes.JsonInvalid, Assert.Single(result.Issues).Code);
    }

    private static AnimationImportExpectation LoadExpectation(string path)
    {
        var node = JsonNode.Parse(File.ReadAllBytes(path))!;
        var current = node["currentRevisionId"];
        return new(Guid.Parse(node["projectId"]!.GetValue<string>()), current is null ? null : Guid.Parse(current.GetValue<string>()),
            node["manifestSha256"]!.GetValue<string>(), node["format"] is { } format ? FrameFormat.Get(format.GetValue<string>()) : null);
    }
}
