using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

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

internal static partial class ApiError
{
    /// <summary>The whole sentence of a 415 that <see cref="RequireJson"/> makes: also what who sends no body at all reads.</summary>
    internal const string NeedsJson = "Este endereço precisa de um objeto JSON, com Content-Type application/json.";

    /// <param name="more">An anonymous object with the fields that only this answer has.</param>
    internal static IResult Result(int status, string code, string error, string? hint = null, object? issues = null, object? more = null) =>
        Results.Json(new ApiErrorBody(code, ParameterName().Replace(error, ""), hint, issues)
        {
            More = more is null ? null : JsonSerializer.SerializeToElement(more, JsonSerializerOptions.Web).EnumerateObject().ToDictionary(field => field.Name, field => field.Value),
        }, statusCode: status);

    /// <summary>400: the request was read and does not serve. The sentence says why.</summary>
    internal static IResult Invalid(string error, string code = "invalid_request", object? more = null) => Result(StatusCodes.Status400BadRequest, code, error, more: more);

    internal static IResult Conflict(string code, string error, object? more = null) => Result(StatusCodes.Status409Conflict, code, error, more: more);

    internal static IResult NotFound(string code, string error) => Result(StatusCodes.Status404NotFound, code, error);

    internal static IResult ProjectNotFound() => NotFound(Missing[NotFoundSentences.NoProject], NotFoundSentences.NoProject);

    /// <summary>
    /// The services say what is missing only in the sentence. What many routes look for is told by it, so one address may say that the project is
    /// missing or that the revision is; the rest has the code of the route that asks.
    /// </summary>
    internal static IResult NotFound(KeyNotFoundException error, string code, object? more = null) =>
        Result(StatusCodes.Status404NotFound, Missing.GetValueOrDefault(error.Message, code), error.Message, more: more);

    private static readonly Dictionary<string, string> Missing = new()
    {
        [NotFoundSentences.NoProject] = "project_not_found",
        [NotFoundSentences.NoClip] = "clip_not_found",
        [NotFoundSentences.NoCandidate] = "candidate_not_found",
        [NotFoundSentences.NoComposition] = "composition_not_found",
        [NotFoundSentences.NoSequenceRevision] = "sequence_revision_not_found",
        [NotFoundSentences.NoSequenceReview] = "sequence_review_not_found",
    };

    /// <summary>Without a Content-Type, <c>ReadFromJsonAsync</c> fails as a defect of the API would. This is the answer of any route that gets the wrong one.</summary>
    internal static HttpRequest RequireJson(HttpRequest request) => request.HasJsonContentType() ? request
        : throw new BadHttpRequestException(NeedsJson, StatusCodes.Status415UnsupportedMediaType);

    /// <summary>400 for a JSON that could not be read into what the route takes: the fields that are missing or the value that does not serve, when that is the problem.</summary>
    /// <param name="otherwise">The sentence of the area, for when the text is not even a JSON.</param>
    internal static IResult InvalidJson(JsonException? error, string otherwise, string code = "invalid_json") => Invalid(WhatIsWrong(error) ?? otherwise, code);

    /// <summary>The message of the reader is in English and names C# types: only the names of the fields are taken from it. Null when it names none.</summary>
    internal static string? WhatIsWrong(JsonException? error)
    {
        if (error?.Message.Split("required properties including:") is [_, var names] && Quoted().Matches(names) is { Count: > 0 } missing)
            return $"Faltam campos no JSON enviado{(error.Path is null or "$" ? "" : $", em {error.Path}")}: {string.Join(", ", missing.Select(name => name.Groups[1].Value))}.";
        return error?.Path is null or "$" or "" ? null : $"O JSON enviado tem um valor que não serve em {error.Path}.";
    }

    [GeneratedRegex(@"'([^']+)'")]
    private static partial Regex Quoted();

    /// <summary>What .NET adds, in English, to the message of an <see cref="ArgumentException"/> that names its parameter.</summary>
    [GeneratedRegex(@" \(Parameter '\w+'\)$")]
    private static partial Regex ParameterName();
}
