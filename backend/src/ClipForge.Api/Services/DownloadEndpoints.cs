using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>One link at a time, and the programs the downloads need. Several links together are in <see cref="DownloadBatchEndpoints"/>.</summary>
public static class DownloadEndpoints
{
    public static IEndpointRouteBuilder MapDownloadEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/downloads/dependencies", async (YoutubeDownloadService youtube, CancellationToken ct) =>
            Results.Ok(await youtube.CheckDependenciesAsync(ct)))
            .WithSummary("Diz se os programas usados para baixar e converter estão instalados e em dia, e como está o YouTube.");

        endpoints.MapPost("/api/downloads/metadata", async (YoutubeMetadataRequest input, YoutubeDownloadService youtube, CancellationToken ct) =>
        {
            try { return Results.Ok(await youtube.GetMetadataAsync(input.Url, ct)); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException) { return Refused(ex); }
        })
            .WithSummary("Consulta título, duração e qualidades de um link. Não baixa nada.");

        endpoints.MapPost("/api/downloads", async (YoutubeDownloadRequest input, DownloadImportCoordinator imports, CancellationToken ct) =>
        {
            if (!input.AuthorizationConfirmed) return ApiError.Invalid("Confirme que possui autorização para usar o conteúdo.", "authorization_required");
            try
            {
                if (input.Format == DownloadFormats.Audio)
                {
                    if (input.StartSeconds is not null || input.EndSeconds is not null)
                        return ApiError.Invalid("O intervalo só vale para vídeo. Para o áudio, baixe o arquivo inteiro.");
                    var audioJob = await imports.CreateAudioAsync(input.Url, input.AuthorizationType, input.AuthorizationNotes, ct);
                    return audioJob.Status == JobStatus.Completed ? Results.Ok(JobDto.From(audioJob)) :
                        Results.Accepted($"/api/jobs/{audioJob.Id}", JobDto.From(audioJob));
                }
                if (input.Format != DownloadFormats.Video) return ApiError.Invalid("Formato de download inválido.");
                var result = await imports.CreateAsync(input.Url, input.Quality ?? "", input.AuthorizationType, input.AuthorizationNotes, ct,
                    input.StartSeconds, input.EndSeconds);
                return result.AlreadyImported
                    ? ApiError.Conflict("already_imported", "Este vídeo já foi importado.", new { result.Job.ProjectId })
                    : Results.Accepted($"/api/jobs/{result.Job.Id}", JobDto.From(result.Job));
            }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException) { return Refused(ex); }
        })
            .WithSummary("Baixa um link autorizado como vídeo ou MP3. O vídeo vira um projeto. Devolve o trabalho para acompanhar.");

        endpoints.MapGet("/api/downloads/{id:guid}/audio", async (Guid id, IDbContextFactory<AppDbContext> factory, AppPaths paths, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var completed = await db.Jobs.AnyAsync(job => job.Id == id && job.Kind == JobKinds.DownloadAudio &&
                job.Status == JobStatus.Completed, ct);
            if (!completed) return ApiError.NotFound("audio_download_not_found", "Este download de áudio não existe ou ainda não terminou.");

            var source = AudioDownloadPayload.OutputPath(paths, id);
            var payload = await AudioDownloadPayload.ReadAsync(paths, id, ct);
            if (payload is null || !File.Exists(source)) return ApiError.NotFound("audio_file_not_found", "O MP3 deste download não está mais no lugar.");
            return Results.File(source, "audio/mpeg", AppPaths.SanitizeDirectoryName(payload.Title) + ".mp3", enableRangeProcessing: true);
        })
            .WithSummary("Devolve o MP3 de um download de áudio que terminou.");

        return endpoints;
    }

    /// <summary>What the person can change, or only wait for: each has its sentence (<see cref="YtDlpFailures"/>). Anything else is a failure of the API.</summary>
    private static IResult Refused(Exception error) => ApiError.Invalid(error.Message, error is ArgumentException ? "invalid_request" : "download_unavailable");
}
