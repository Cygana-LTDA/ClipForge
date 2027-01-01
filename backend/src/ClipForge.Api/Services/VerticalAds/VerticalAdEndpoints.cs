using System.Text.Json;
using ClipForge.Api.Models;
using Microsoft.AspNetCore.Http.Features;
using Microsoft.Net.Http.Headers;

namespace ClipForge.Api.Services.VerticalAds;

public static class VerticalAdModule
{
    public static IServiceCollection AddVerticalAds(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<VerticalAdOptions>(configuration.GetSection("VerticalAds"));
        services.AddSingleton<RepositoryPathGuard>();
        services.AddSingleton<VerticalAdWorkspaceStore>();
        services.AddSingleton<VerticalAdTrackCatalogStore>();
        services.AddSingleton<VerticalAdQueryService>();
        services.AddSingleton<VerticalAdListeningService>();
        services.AddSingleton<IVerticalAdMusicRunner, VerticalAdMusicProcessRunner>();
        services.AddSingleton<VerticalAdMusicService>();
        // Lighter than a render (two loudnorm passes and an AAC mux), but still FFmpeg work on the CPU, so it takes a render slot: it never runs
        // beside two renders and still yields to a waiting transcription.
        services.AddSingleton(sp => new JobDefinition(JobKinds.VerticalAdMusic, new JobLane("vertical-ad-music"),
            (_, job, ct) => sp.GetRequiredService<VerticalAdMusicService>().ProcessJobAsync(job.Id, ct))
            {
                Demand = new(JobWeight.Slot, "api-ffmpeg-render", "ad-music"),
                ProjectsAsync = (db, jobs, ct) => sp.GetRequiredService<VerticalAdMusicService>().ProjectsAsync(db, jobs, ct),
            });
        return services;
    }

    /// <summary>
    /// Routes of the vertical-ad workspaces (<c>/api/vertical-ads</c>). The literal <c>/tracks</c> route wins over
    /// <c>/{slug}</c>, so a workspace folder named "tracks" is not addressable.
    /// </summary>
    public static IEndpointRouteBuilder MapVerticalAdEndpoints(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/vertical-ads");
        group.MapGet("", (VerticalAdQueryService query, CancellationToken ct) => HandleAsync(() => query.ListAsync(ct)))
            .WithSummary("Lista os anúncios verticais que têm pasta de trabalho, com o que cada um já tem pronto.");
        group.MapGet("/tracks", (VerticalAdQueryService query, CancellationToken ct) => HandleAsync(() => query.GetTracksAsync(ct)))
            .WithSummary("Lista as trilhas do catálogo de música, com licença. Não muda o catálogo.");
        group.MapGet("/{slug}", (string slug, VerticalAdQueryService query, CancellationToken ct) => HandleAsync(() => query.GetAsync(slug, ct)))
            .WithSummary("Lê um anúncio vertical: fontes, trechos, trilha, tempos e fila de escuta.");
        group.MapGet("/{slug}/speakers", (string slug, string? map, VerticalAdQueryService query, CancellationToken ct) =>
            HandleAsync(() => query.GetSpeakersAsync(slug, map, ct)))
            .WithSummary("Lê o mapa de quem fala em cada momento do anúncio.");
        // Gaze strips are served only from the folder of a discovered speaker map, by a relative .png path.
        group.MapGet("/{slug}/speakers/gaze", (string slug, string? map, string? path, VerticalAdQueryService query) =>
            HandleAsync(() => Task.FromResult(query.GetGazeStrip(slug, map, path)), file => PhysicalFile(file, "image/png", ranges: false)))
            .WithSummary("Devolve uma tira de imagens que mostra para onde a pessoa olha.");
        // Only the edit's delivered MP4 or a registered music output can be served; there is no path parameter.
        group.MapGet("/{slug}/video", (string slug, Guid? output, VerticalAdQueryService query, VerticalAdMusicService music, CancellationToken ct) =>
            HandleAsync(() => output is { } jobId ? music.ResolveOutputAsync(slug, jobId, ct) : query.GetOutputVideoAsync(slug, ct),
                path => PhysicalFile(path, "video/mp4", ranges: true)))
            .WithSummary("Devolve o MP4 entregue do anúncio ou, com output, o de uma troca de trilha.");
        group.MapGet("/{slug}/preview", (string slug, VerticalAdQueryService query) =>
            HandleAsync(() => Task.FromResult(query.GetPreview(slug)), path => PhysicalFile(path, "image/png", ranges: false)))
            .WithSummary("Devolve a prancha de prévia do anúncio, em PNG, se já foi gerada.");
        group.MapPost("/{slug}/listening/{itemId}/decision", (string slug, string itemId, HttpRequest request,
            VerticalAdListeningService listening, CancellationToken ct) =>
            WithKeyAndBodyAsync<VerticalAdDecisionRequest, VerticalAdDecisionDto>(request, (input, key) => listening.DecideAsync(slug, itemId, input, key, ct), ct))
            .WithSummary("Grava o que a pessoa decidiu ao ouvir um ponto do anúncio. Não muda o vídeo.")
            .Accepts<VerticalAdDecisionRequest>("application/json");
        group.MapGet("/{slug}/music-jobs", (string slug, VerticalAdMusicService music, CancellationToken ct) =>
            HandleAsync(() => music.ListAsync(slug, ct)))
            .WithSummary("Lista as trocas de trilha pedidas para um anúncio, com o estado de cada uma.");
        group.MapPost("/{slug}/music-jobs", (string slug, bool? dryRun, HttpRequest request, VerticalAdMusicService music, JobQueue queue,
            CancellationToken ct) => dryRun == true
                ? WithBodyAsync<VerticalAdMusicJobRequest, VerticalAdMusicJobPreview>(request, input => music.PreviewAsync(slug, input, ct), ct)
                : WithKeyAndBodyAsync<VerticalAdMusicJobRequest, VerticalAdMusicJobDto>(request, async (input, key) =>
                {
                    var job = await music.EnqueueAsync(slug, input, key, ct);
                    // The job row committed before dispatch; a replay of a queued job safely re-enqueues the same id.
                    if (job.Status == Models.JobStatus.Queued) queue.Enqueue(job.JobId);
                    return job;
                }, ct))
            .WithSummary("Troca a trilha de um anúncio pronto, num arquivo novo, sem redesenhar o vídeo. Com dryRun, só confere.")
            .Accepts<VerticalAdMusicJobRequest>("application/json");
        return endpoints;
    }

    private static async Task<IResult> HandleAsync<T>(Func<Task<T>> operation, Func<T, IResult>? render = null)
    {
        try
        {
            var value = await operation();
            return render is null ? Results.Ok(value) : render(value);
        }
        catch (VerticalAdRequestException error) { return Error(error); }
    }

    private static Task<IResult> WithKeyAndBodyAsync<T, TResult>(HttpRequest request, Func<T, string, Task<TResult>> operate, CancellationToken ct)
        where T : class
    {
        if (!request.Headers.TryGetValue("Idempotency-Key", out var keys) || keys.Count != 1 || !RequestIdentifier.IsIdentifier(keys[0]))
            return Task.FromResult(Error(new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_idempotency_key",
                "Informe um único Idempotency-Key válido de até 128 caracteres.")));
        return WithBodyAsync<T, TResult>(request, input => operate(input, keys[0]!), ct);
    }

    private static async Task<IResult> WithBodyAsync<T, TResult>(HttpRequest request, Func<T, Task<TResult>> operate, CancellationToken ct)
        where T : class
    {
        const int maximumBodyBytes = 64 * 1024;
        if (!request.HasJsonContentType())
            return Error(new(StatusCodes.Status415UnsupportedMediaType, "invalid_content_type", "Envie um objeto application/json."));
        if (request.ContentLength > maximumBodyBytes)
            return Error(new(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O corpo da requisição excede 64 KiB."));
        if (request.HttpContext.Features.Get<IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
            limit.MaxRequestBodySize = maximumBodyBytes;
        T? input;
        // Unknown fields, duplicate keys and loosely typed numbers are rejected by ProductionJson.Options.
        try { input = await request.ReadFromJsonAsync<T>(ProductionJson.Options, ct); }
        catch (Exception error) when (error is JsonException or InvalidOperationException) { input = null; }
        catch (BadHttpRequestException error) when (error.StatusCode == StatusCodes.Status413PayloadTooLarge)
        {
            return Error(new(StatusCodes.Status413PayloadTooLarge, "request_too_large", "O corpo da requisição excede 64 KiB."));
        }
        if (input is null)
            return Error(new(StatusCodes.Status400BadRequest, "invalid_json", "Envie um objeto JSON válido, sem campos desconhecidos."));
        try { return Results.Ok(await operate(input)); }
        catch (VerticalAdRequestException error) { return Error(error); }
    }

    private static IResult PhysicalFile(string path, string contentType, bool ranges)
    {
        var file = new FileInfo(path);
        var tag = new EntityTagHeaderValue($"\"{file.Length:x}-{file.LastWriteTimeUtc.Ticks:x}\"");
        return Results.File(file.FullName, contentType, lastModified: file.LastWriteTimeUtc, entityTag: tag, enableRangeProcessing: ranges);
    }

    private static IResult Error(VerticalAdRequestException error) =>
        ApiError.Result(error.StatusCode, error.Code, error.Message, more: new { error.Errors });
}
