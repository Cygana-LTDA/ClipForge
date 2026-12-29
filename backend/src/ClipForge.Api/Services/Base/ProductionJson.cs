using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.Base;

internal static class ProductionJson
{
    internal static JsonSerializerOptions Options { get; } = new(JsonSerializerDefaults.Web)
    {
        AllowDuplicateProperties = false,
        NumberHandling = JsonNumberHandling.Strict,
        PropertyNameCaseInsensitive = false,
    };
}
