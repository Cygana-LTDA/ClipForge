using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Services.Base;

/// <summary>What happens to every request before and after its route: who may write, and the answers that no route gives by itself.</summary>
internal static partial class ApiPipeline
{
    /// <summary>
    /// A page of this machine, at any port: the screen. It is the one rule for CORS, which only hides the answer from another site, and for
    /// <see cref="UseLocalWritesOnly"/>, which does not let its request in.
    /// </summary>
    internal static bool IsLocalOrigin(string? origin) =>
        Uri.TryCreate(origin, UriKind.Absolute, out var uri) && uri.Scheme is "http" or "https" && uri.Host is "localhost" or "127.0.0.1" or "[::1]";

    /// <summary>A request that a route could not read is an answer like the others, in every environment, and not a failure of the program.</summary>
    internal static void AddApiErrors(this IServiceCollection services) => services.Configure<RouteHandlerOptions>(options => options.ThrowOnBadRequest = true);

    /// <summary>
    /// Gives <c>code</c> and <c>error</c> to what no route answers: a failure, a request that cannot be read, a method or an address that does
    /// not exist. A route that answers 404 with no body stays as it is: the address exists, and what is missing is its own to say.
    /// </summary>
    internal static void UseApiErrors(this IApplicationBuilder app)
    {
        // The middleware writes the whole exception in the log. The answer says nothing of it: it may have paths and data of the user.
        app.UseExceptionHandler(new ExceptionHandlerOptions
        {
            ExceptionHandler = context => ApiError.Result(StatusCodes.Status500InternalServerError, "internal_error",
                "A API falhou ao atender este pedido. O detalhe está no registro da API.").ExecuteAsync(context),
        });
        app.UseStatusCodePages(async pages =>
        {
            var context = pages.HttpContext;
            var status = context.Response.StatusCode;
            if (status == StatusCodes.Status404NotFound && context.GetEndpoint() is not null) return;
            if (WithoutBody(status) is { } answer) await answer.ExecuteAsync(context);
        });
        app.Use(async (context, next) =>
        {
            try { await next(context); }
            catch (BadHttpRequestException error) when (!context.Response.HasStarted) { await Unreadable(error).ExecuteAsync(context); }
        });
    }

    /// <summary>
    /// A form of another site reaches the API without asking: CORS only keeps the answer from it. So a write that says it comes from another
    /// origin stops here, before its body is read. Who sends no <c>Origin</c> is not a page: agents, scripts and programs.
    /// </summary>
    internal static void UseLocalWritesOnly(this IApplicationBuilder app) => app.Use(async (context, next) =>
    {
        var method = context.Request.Method;
        var reads = HttpMethods.IsGet(method) || HttpMethods.IsHead(method) || HttpMethods.IsOptions(method);
        if (reads || context.Request.Headers.Origin.All(IsLocalOrigin)) await next(context);
        else
            await ApiError.Result(StatusCodes.Status403Forbidden, "foreign_origin",
                "Este pedido veio de uma página de fora desta máquina. Só a tela do ClipForge e os programas locais podem mudar dados.").ExecuteAsync(context);
    });

    private static IResult? WithoutBody(int status) => status switch
    {
        StatusCodes.Status404NotFound => ApiError.Result(status, "route_not_found", "Este endereço não existe na API."),
        StatusCodes.Status405MethodNotAllowed => ApiError.Result(status, "method_not_allowed", "Este endereço existe, mas não aceita este método."),
        StatusCodes.Status413PayloadTooLarge => ApiError.Result(status, "request_too_large", "O conteúdo enviado passa do limite da API."),
        StatusCodes.Status415UnsupportedMediaType => ApiError.Result(status, "invalid_content_type", "Este endereço não aceita este tipo de conteúdo (Content-Type)."),
        _ => null,
    };

    /// <summary>The message of ASP.NET is in English and names C# types: only the name of what is wrong is taken from it.</summary>
    private static IResult Unreadable(BadHttpRequestException error)
    {
        if (WithoutBody(error.StatusCode) is { } known) return known;
        if (error.InnerException is JsonException json)
        {
            var missing = json.Message.Split("required properties including:") is [_, var names] ? Quoted().Matches(names).Select(name => name.Groups[1].Value).ToArray() : [];
            return ApiError.Result(error.StatusCode, "invalid_json", missing.Length > 0 ? $"Faltam campos no JSON enviado: {string.Join(", ", missing)}."
                : json.Path is null or "$" ? "O corpo enviado não é um JSON válido para este endereço." : $"O JSON enviado tem um valor que não serve em {json.Path}.");
        }
        if (MissingBody().IsMatch(error.Message)) return ApiError.Result(error.StatusCode, "invalid_json", "Este endereço precisa de um corpo JSON, e o pedido veio sem ele.");
        return ApiError.Result(error.StatusCode, "invalid_request", Parameter().Match(error.Message) is { Success: true } parameter
            ? $"O parâmetro {parameter.Groups[1].Value} falta ou tem um valor que não serve." : "O pedido não pôde ser lido.");
    }

    [GeneratedRegex(@"'([^']+)'")]
    private static partial Regex Quoted();

    [GeneratedRegex(@"no body was provided|was not provided from body")]
    private static partial Regex MissingBody();

    [GeneratedRegex(@"parameter ""(?:[^""]* )?(\w+)""")]
    private static partial Regex Parameter();
}
