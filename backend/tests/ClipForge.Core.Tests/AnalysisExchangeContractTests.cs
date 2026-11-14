using System.Text.Json;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class AnalysisExchangeContractTests
{
    [Fact]
    public void Legacy_v1_remains_supported_without_claiming_unknown_provenance()
    {
        var result = CandidateImportEnvelopeParser.Parse(Envelope(1, null));

        Assert.True(result.IsValid, Describe(result.Errors));
        Assert.Equal(AnalysisExchangeContract.LegacyCandidateImportSchemaVersion, result.Reference!.ImportSchemaVersion);
        Assert.Null(result.Reference.Producer);
    }

    [Fact]
    public void V2_requires_closed_versioned_skill_provenance()
    {
        var producer = new
        {
            skillName = AnalysisExchangeContract.EditorialSkillName,
            skillVersion = "1.1.0",
            rubricVersion = "1.0.0"
        };
        var valid = CandidateImportEnvelopeParser.Parse(Envelope(2, producer));
        var invalid = CandidateImportEnvelopeParser.Parse(Envelope(2, new
        {
            skillName = AnalysisExchangeContract.EditorialSkillName,
            skillVersion = "latest",
            rubricVersion = "1.0.0"
        }));

        Assert.True(valid.IsValid, Describe(valid.Errors));
        Assert.Equal("1.1.0", valid.Reference!.Producer!.SkillVersion);
        Assert.Contains(invalid.Errors, error => error.Code == "invalid_version" && error.Path == "$.producer.skillVersion");
    }

    private static string Envelope(int schemaVersion, object? producer)
    {
        var values = new Dictionary<string, object?>
        {
            ["contract"] = AnalysisExchangeContract.CandidateImportContract,
            ["schemaVersion"] = schemaVersion,
            ["projectId"] = Guid.NewGuid(),
            ["transcriptRevisionId"] = Guid.NewGuid(),
            ["transcriptContentHash"] = new string('a', 64),
            ["candidateDocument"] = new { schemaVersion = CandidateJsonContract.SchemaVersion, candidates = Array.Empty<object>() }
        };
        if (producer is not null) values["producer"] = producer;
        return JsonSerializer.Serialize(values);
    }

    private static string Describe(IEnumerable<CandidateValidationError> errors) =>
        string.Join(Environment.NewLine, errors.Select(error => $"{error.Code} {error.Path}: {error.Message}"));
}
