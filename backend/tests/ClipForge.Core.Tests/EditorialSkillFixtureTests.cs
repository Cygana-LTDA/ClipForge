using System.Text.Json;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class EditorialSkillFixtureTests
{
    [Theory]
    [InlineData("informative")]
    [InlineData("storytelling")]
    public void Expected_import_is_accepted_by_the_product_contract(string fixtureName)
    {
        using var packageDocument = ReadJson($"{fixtureName}.analysis-package.json");
        var package = packageDocument.RootElement;
        Assert.Equal(AnalysisExchangeContract.PackageContract, package.GetProperty("contract").GetString());
        Assert.Equal(AnalysisExchangeContract.PackageSchemaVersion, package.GetProperty("schemaVersion").GetInt32());

        var transcript = package.GetProperty("transcriptRevision");
        var packageWords = package.GetProperty("words").EnumerateArray().ToArray();
        Assert.Equal(transcript.GetProperty("wordCount").GetInt32(), packageWords.Length);
        Assert.Equal(Enumerable.Range(0, packageWords.Length),
            packageWords.Select(word => word.GetProperty("index").GetInt32()));

        var words = packageWords.Select(word => new TranscriptWordSnapshot(
            word.GetProperty("index").GetInt32(),
            word.GetProperty("startSeconds").GetDouble(),
            word.GetProperty("endSeconds").GetDouble(),
            word.GetProperty("text").GetString()!,
            word.GetProperty("probability").GetDouble())).ToArray();
        var snapshot = new TranscriptSnapshot(
            transcript.GetProperty("schemaVersion").GetInt32(),
            transcript.GetProperty("language").GetString(),
            transcript.GetProperty("durationSeconds").GetDouble(),
            [],
            words,
            transcript.GetProperty("contentHash").GetString()!,
            true,
            null);
        var chunk = new TranscriptChunk(
            0, 0, words.Length - 1, words[0].StartSeconds, words[^1].EndSeconds, 0, words);

        var importJson = File.ReadAllText(Fixture($"{fixtureName}.expected-candidate-import.json"));
        var envelope = CandidateImportEnvelopeParser.Parse(importJson);
        Assert.True(envelope.IsValid, Describe(envelope.Errors));
        Assert.Equal(package.GetProperty("project").GetProperty("id").GetGuid(), envelope.Reference!.ProjectId);
        Assert.Equal(transcript.GetProperty("id").GetGuid(), envelope.Reference.TranscriptRevisionId);
        Assert.Equal(transcript.GetProperty("contentHash").GetString(), envelope.Reference.TranscriptContentHash);
        Assert.Equal(AnalysisExchangeContract.CurrentEditorialSkillVersion,
            package.GetProperty("expectedImportIdentity").GetProperty("producer").GetProperty("skillVersion").GetString());
        Assert.Equal(AnalysisExchangeContract.CurrentEditorialSkillVersion, envelope.Reference.Producer!.SkillVersion);

        var limits = package.GetProperty("candidateLimits");
        var options = new CandidateValidationOptions(
            limits.GetProperty("minimumDurationSeconds").GetDouble(),
            limits.GetProperty("maximumDurationSeconds").GetDouble(),
            limits.GetProperty("minimumSpokenWordCount").GetInt32(),
            limits.GetProperty("minimumSpeechCoverageRatio").GetDouble(),
            MaximumCandidates: limits.GetProperty("maximumCandidates").GetInt32());
        var validation = new CandidateParserValidator().ParseAndValidate(
            envelope.Reference.CandidateDocumentJson, snapshot, chunk, options);

        Assert.True(validation.IsValid, Describe(validation.Errors));
        Assert.NotEmpty(validation.Candidates);
        Assert.All(validation.Candidates, candidate =>
        {
            Assert.NotEmpty(candidate.Evidence);
            Assert.All(candidate.Evidence, evidence => Assert.False(string.IsNullOrWhiteSpace(evidence.Text)));
        });
    }

    [Fact]
    public void Long_practice_package_has_a_usable_transcript_and_no_answer_beside_it()
    {
        using var document = ReadJson("open-kiln.analysis-package.json");
        var transcript = document.RootElement.GetProperty("transcriptRevision");
        var words = document.RootElement.GetProperty("words").EnumerateArray().ToArray();
        Assert.Equal(transcript.GetProperty("wordCount").GetInt32(), words.Length);
        var end = 0d;
        for (var index = 0; index < words.Length; index++)
        {
            Assert.Equal(index, words[index].GetProperty("index").GetInt32());
            Assert.True(words[index].GetProperty("startSeconds").GetDouble() >= end);
            end = words[index].GetProperty("endSeconds").GetDouble();
        }
        Assert.InRange(end, 240, transcript.GetProperty("durationSeconds").GetDouble());
        // Whoever practises on it must choose alone: an expected import here would give the answer away.
        Assert.False(File.Exists(Fixture("open-kiln.expected-candidate-import.json")));
    }

    [Fact]
    public void Editorial_catalog_covers_required_positive_and_negative_decisions()
    {
        using var catalogDocument = ReadJson("editorial-cases.json");
        var cases = catalogDocument.RootElement.GetProperty("cases").EnumerateArray().ToArray();
        Assert.Equal(1, catalogDocument.RootElement.GetProperty("fixtureVersion").GetInt32());

        var requiredNegatives = new[] { "incomplete", "redundant", "invented", "missing_context" };
        var negativeCases = cases.Where(item => !item.GetProperty("select").GetBoolean()).ToArray();
        Assert.Equal(requiredNegatives.Order(),
            negativeCases.Select(item => item.GetProperty("classification").GetString()!).Order());
        Assert.All(cases.Where(item => item.GetProperty("classification").GetString() == "positive"),
            item => Assert.True(item.GetProperty("select").GetBoolean()));

        var byId = cases.ToDictionary(item => item.GetProperty("id").GetString()!);
        foreach (var item in cases)
        {
            var packageName = item.GetProperty("package").GetString()!;
            using var packageDocument = ReadJson(packageName);
            var wordCount = packageDocument.RootElement.GetProperty("words").GetArrayLength();
            Assert.InRange(item.GetProperty("startWordIndex").GetInt32(), 0, wordCount - 1);
            Assert.InRange(item.GetProperty("endWordIndex").GetInt32(), 0, wordCount - 1);
            Assert.True(item.GetProperty("startWordIndex").GetInt32() <= item.GetProperty("endWordIndex").GetInt32());

            if (item.TryGetProperty("duplicates", out var duplicateId))
                Assert.True(byId[duplicateId.GetString()!].GetProperty("select").GetBoolean());

            if (!item.TryGetProperty("proposedHook", out var proposedHook)) continue;
            var transcript = string.Join(' ', packageDocument.RootElement.GetProperty("words")
                .EnumerateArray().Select(word => word.GetProperty("text").GetString()));
            Assert.DoesNotContain(proposedHook.GetString()!, transcript, StringComparison.OrdinalIgnoreCase);
        }
    }

    private static JsonDocument ReadJson(string name) =>
        JsonDocument.Parse(File.ReadAllText(Fixture(name)));

    private static string Fixture(string name) =>
        Path.Combine(AppContext.BaseDirectory, "Fixtures", "EditorialSkill", name);

    private static string Describe(IEnumerable<CandidateValidationError> errors) =>
        string.Join(Environment.NewLine, errors.Select(error => $"{error.Code} {error.Path}: {error.Message}"));
}
