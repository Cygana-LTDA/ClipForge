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

    /// <summary>400: the request was read and does not serve. The sentence says why.</summary>
    internal static IResult Invalid(string error, string code = "invalid_request", object? more = null) => Result(StatusCodes.Status400BadRequest, code, error, more: more);

    internal static IResult Conflict(string code, string error, object? more = null) => Result(StatusCodes.Status409Conflict, code, error, more: more);

    internal static IResult NotFound(string code, string error) => Result(StatusCodes.Status404NotFound, code, error);

    internal static IResult ProjectNotFound() => NotFound(Missing[NoProject], NoProject);

    /// <summary>
    /// The services say what is missing only in the sentence. What many routes look for is told by it, so one address may say that the project is
    /// missing or that the revision is; the rest has the code of the route that asks.
    /// </summary>
    internal static IResult NotFound(KeyNotFoundException error, string code, object? more = null) =>
        Result(StatusCodes.Status404NotFound, Missing.GetValueOrDefault(error.Message, code), error.Message, more: more);

    private const string NoProject = "Projeto não encontrado.";

    private static readonly Dictionary<string, string> Missing = new()
    {
        [NoProject] = "project_not_found",
        ["Corte não encontrado."] = "clip_not_found",
        ["Candidato não encontrado."] = "candidate_not_found",
        ["Composição não encontrada."] = "composition_not_found",
        ["Versão da sequência não encontrada neste projeto."] = "sequence_revision_not_found",
        ["Pedido de revisão de mídia não encontrado."] = "sequence_review_not_found",
    };

    /// <summary>Without a Content-Type, <c>ReadFromJsonAsync</c> fails as a defect of the API would. This is the answer of any route that gets the wrong one.</summary>
    internal static HttpRequest RequireJson(HttpRequest request) => request.HasJsonContentType() ? request
        : throw new BadHttpRequestException("Envie um objeto application/json.", StatusCodes.Status415UnsupportedMediaType);
}
