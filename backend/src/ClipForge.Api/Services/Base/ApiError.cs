using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Api.Services.Base;

/// <summary>The body of every error of the API (docs/index.html#api-erros).</summary>
/// <param name="Code">Stable, for programs to read: never changes with the sentence.</param>
/// <param name="Error">One sentence in Portuguese, for the screen to show. Always text.</param>
/// <param name="Hint">What to do next, when there is something to run or to change.</param>
/// <param name="Issues">The problems one by one, when the request had many.</param>
internal sealed record ApiErrorBody(string Code, string Error,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Hint = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] object? Issues = null)
{
    /// <summary>The fields that only one area has, beside the others and not inside one of their own: who reads them already finds them there.</summary>
    [JsonExtensionData] public Dictionary<string, JsonElement>? More { get; init; }
}

internal static class ApiError
{
    /// <param name="more">An anonymous object with the fields that only this answer has.</param>
    internal static IResult Result(int status, string code, string error, string? hint = null, object? issues = null, object? more = null) =>
        Results.Json(new ApiErrorBody(code, error, hint, issues)
        {
            More = more is null ? null : JsonSerializer.SerializeToElement(more, JsonSerializerOptions.Web).EnumerateObject().ToDictionary(field => field.Name, field => field.Value),
        }, statusCode: status);
}
