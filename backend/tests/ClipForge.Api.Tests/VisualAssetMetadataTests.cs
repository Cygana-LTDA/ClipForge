using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.VisualAssets;

namespace ClipForge.Api.Tests;

public sealed class VisualAssetMetadataTests
{
    [Theory]
    [InlineData("""{"accessedAt":"ontem"}""", "accessedAt", "AAAA-MM-DD")]
    [InlineData("""{"accessedAt":"2026-13-40"}""", "accessedAt", "AAAA-MM-DD")]
    [InlineData("""{"authorized":"sim"}""", "authorized", "true ou false")]
    [InlineData("""{"actor":{"requestId":5}}""", "actor.requestId", "um objeto com")]
    [InlineData("""{"autor":"x"}""", "autor", "não existe")]
    [InlineData("""{"title":"a",}""", "linha 1", "JSON válido")]
    [InlineData("""[1]""", "objeto JSON", "objeto JSON")]
    public void Refused_metadata_names_the_field_and_the_reason_without_server_details(string json, string field, string reason)
    {
        var error = Assert.Throws<ProductionRequestException>(() => VisualAssetEndpoints.ParseMetadata(json));

        Assert.Equal("invalid_asset_metadata", error.Code);
        Assert.Contains(field, error.Message);
        Assert.Contains(reason, error.Message);
        Assert.DoesNotContain("System.", error.Message);
        Assert.DoesNotContain("ClipForge", error.Message);
    }
}
