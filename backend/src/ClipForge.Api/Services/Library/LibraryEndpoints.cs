namespace ClipForge.Api.Services.Library;

/// <summary>Read-only routes of the library screen (<c>/api/library</c>).</summary>
public static class LibraryEndpoints
{
    private const int MaximumSearch = 200;

    public static IServiceCollection AddLibrary(this IServiceCollection services) => services.AddSingleton<LibraryCatalog>();

    public static void MapLibrary(this WebApplication app)
    {
        var routes = app.MapGroup("/api/library");
        routes.MapGet("", (LibraryCatalog library, CancellationToken ct) => Handle(async () => Results.Ok(await library.LoadAsync(ct))))
            .WithSummary("Lista o acervo para reuso: personagens, lugares, peças, trilhas, vozes e marcas, com os avisos do que falta.");
        routes.MapGet("/search", (string? text, LibraryCatalog library, CancellationToken ct) => Handle(async () =>
        {
            var asked = text?.Trim() ?? "";
            return asked.Length is 0 or > MaximumSearch
                ? ApiError.Invalid($"Escreva o que procurar, em até {MaximumSearch} caracteres.", "invalid_search")
                : Results.Ok(await library.SearchAsync(asked, ct));
        }))
            .WithSummary("Procura no acervo e devolve só os ids, do melhor para o pior.");
        // The id has slashes and an @, so it travels in the query.
        routes.MapGet("/picture", (string? id, LibraryCatalog library, HttpResponse response, CancellationToken ct) => Handle(async () =>
        {
            if (string.IsNullOrEmpty(id) || await library.PictureAsync(id, ct) is not { } picture)
                return ApiError.NotFound("picture_not_found", "Este item não tem imagem.");
            // A logo may be an SVG: opened alone in a tab it must stay a drawing, without script and without any request.
            response.Headers.ContentSecurityPolicy = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox";
            response.Headers.XContentTypeOptions = "nosniff";
            response.Headers.CacheControl = "no-cache";         // the address stays and the picture changes; revalidation is one 304
            return Results.File(picture.Path, picture.ContentType, lastModified: File.GetLastWriteTimeUtc(picture.Path), enableRangeProcessing: false);
        }))
            .WithSummary("Devolve a imagem de um item do acervo.");
    }

    private static async Task<IResult> Handle(Func<Task<IResult>> action)
    {
        try { return await action(); }
        catch (LibraryUnavailableException error) { return ApiError.Result(StatusCodes.Status503ServiceUnavailable, "library_unavailable", error.Message); }
    }
}
