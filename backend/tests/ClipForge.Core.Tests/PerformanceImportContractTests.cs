using System.Text.Json;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Tests;

public sealed class PerformanceImportContractTests
{
    [Fact]
    public void Parser_accepts_closed_non_negative_manual_metrics_contract()
    {
        var result = PerformanceImportParser.Parse(ValidJson());

        Assert.True(result.IsValid, string.Join("; ", result.Errors.Select(error => error.Message)));
        Assert.Equal("manual-csv", result.Document!.Source.Provider);
        Assert.Equal(100, result.Document.Observations[0].Metrics.Views);
    }

    [Fact]
    public void Parser_rejects_unknown_fields_duplicates_and_negative_metrics()
    {
        var unknown = PerformanceImportParser.Parse(ValidJson().Replace("\"views\":100", "\"views\":100,\"reach\":90"));
        var duplicate = PerformanceImportParser.Parse(ValidJson().Replace("\"views\":100", "\"views\":100,\"views\":101"));
        var negative = PerformanceImportParser.Parse(ValidJson().Replace("\"views\":100", "\"views\":-1"));
        var missing = PerformanceImportParser.Parse(ValidJson().Replace("\"views\":100,", ""));

        Assert.Contains(unknown.Errors, error => error.Code == "invalid_contract");
        Assert.Contains(duplicate.Errors, error => error.Code == "duplicate_property");
        Assert.Contains(negative.Errors, error => error.Code == "negative_metric");
        Assert.Contains(missing.Errors, error => error.Code == "invalid_contract");
    }

    private static string ValidJson() => JsonSerializer.Serialize(new
    {
        contract = PerformanceImportContract.Contract,
        schemaVersion = PerformanceImportContract.SchemaVersion,
        source = new { provider = "manual-csv", accountReference = "account-a", authorizationReference = "user-approved-export" },
        observations = new[]
        {
            new
            {
                clipId = Guid.NewGuid(), campaignId = "campaign-a", assetId = "asset-a",
                observedAt = DateTimeOffset.Parse("2026-11-13T12:00:00Z"),
                metrics = new { views = 100, impressions = 200, clicks = 10, likes = 8, comments = 2, shares = 1, watchTimeSeconds = 900d, spend = 12.5m, currency = "BRL" }
            }
        }
    });
}
