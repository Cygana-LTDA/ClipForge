using ClipForge.Api.Data;
using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services;

/// <summary>The clips of a project: their cut and its revisions, the render and the finished file.</summary>
public static class ClipEndpoints
{
    public static IEndpointRouteBuilder MapClipEndpoints(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/clips/{id:guid}/edit", async (Guid id, EditRevisionService edits, CancellationToken ct) =>
        {
            try { return Results.Ok(await edits.GetCurrentAsync(id, ct)); }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
            catch (InvalidOperationException ex) { return ApiError.Invalid(ex.Message, "invalid_edit_document"); }
        })
            .WithSummary("Lê a edição atual de um corte. Sem nenhuma salva, devolve a edição de partida.");

        endpoints.MapGet("/api/clips/{id:guid}/edit-revisions", async (Guid id, EditRevisionService edits, CancellationToken ct) =>
        {
            try { return Results.Ok(await edits.GetHistoryAsync(id, ct)); }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
        })
            .WithSummary("Lista todas as edições salvas de um corte e diz qual é a atual.");

        endpoints.MapPost("/api/clips/{id:guid}/edit-revisions", async (
            Guid id,
            CreateEditRevisionRequest input,
            HttpRequest request,
            EditRevisionService edits,
            ClipProductionService production,
            CancellationToken ct) =>
        {
            try
            {
                var revision = await edits.CreateAsync(id, input, ct, RequestClient.ClientOf(request));
                await production.ScheduleRenderAsync(id, ct);
                return Results.Created($"/api/clips/{id}/edit-revisions/{revision.Id}", revision);
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
            {
                return ApiError.Invalid(ex.Message, ex is ArgumentException ? "invalid_request" : "edit_revision_conflict");
            }
        })
            .WithSummary("Salva uma edição nova do corte, que passa a ser a atual, e já pede o render.");

        endpoints.MapPut("/api/clips/{id:guid}/edit", async (
            Guid id,
            SelectEditRevisionRequest input,
            EditRevisionService edits,
            ClipProductionService production,
            CancellationToken ct) =>
        {
            try
            {
                var revision = await edits.SelectAsync(id, input, ct);
                await production.ScheduleRenderAsync(id, ct);
                return Results.Ok(revision);
            }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "edit_revision_not_found"); }
            catch (InvalidOperationException ex) { return ApiError.Conflict("edit_revision_conflict", ex.Message); }
        })
            .WithSummary("Troca a edição atual por outra já salva, para desfazer ou refazer, e pede o render. Não recebe edição nova.");

        endpoints.MapPost("/api/projects/{id:guid}/clips", async (Guid id, CreateClipRequest input, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var result = (await production.CreateAsync(id, [input], ct))[0];
                return Results.Created($"/api/clips/{result.Clip.Id}", ClipDto.From(result.Clip));
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
        })
            .WithSummary("Cria um corte com início e fim escolhidos e já pede o render.");

        endpoints.MapPost("/api/projects/{id:guid}/clips/batch", async (Guid id, CreateClipBatchRequest input, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                // The JSON may leave the list out: then it is a batch of none, which the service refuses with its sentence.
                var result = await production.CreatePipelineAsync(id, input.Clips ?? [], input.RequestId, stopOnFailure: false, ct);
                return Results.Accepted($"/api/projects/{id}/clips", new
                {
                    clips = result.Created.Select(item => ClipDto.From(item.Clip)),
                    jobs = result.Created.Select(item => JobDto.From(item.Job)),
                    failures = result.Failures
                });
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
            catch (ArgumentException ex) { return ApiError.Invalid(ex.Message); }
        })
            .WithSummary("Cria de 1 a 100 cortes e pede os renders. Os que falham vêm em failures e não impedem os outros.");

        endpoints.MapGet("/api/projects/{id:guid}/clips", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            return Results.Ok((await db.Clips.AsNoTracking().Where(c => c.ProjectId == id).ToListAsync(ct)).OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
        })
            .WithSummary("Lista os cortes do projeto, do mais novo para o mais antigo. Projeto inexistente devolve lista vazia.");

        endpoints.MapPost("/api/clips/{id:guid}/render", async (Guid id, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var job = await production.ScheduleRenderAsync(id, ct);
                return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
            }
            catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "clip_not_found"); }
        })
            .WithSummary("Pede o render da edição atual de um corte. Se já há um em andamento, devolve esse.");

        endpoints.MapGet("/api/clips/{id:guid}/download", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var clip = await db.Clips.AsNoTracking().FirstOrDefaultAsync(c => c.Id == id, ct);
            if (clip is null) return ClipNotFound();
            return clip.OutputPath is null || !File.Exists(clip.OutputPath) ? NoVideoYet() : Results.File(clip.OutputPath, "video/mp4", $"{SanitizeFileName(clip.Title)}.mp4", enableRangeProcessing: true);
        })
            .WithSummary("Baixa o MP4 pronto de um corte, com o título como nome do arquivo.");

        endpoints.MapGet("/api/clips/{id:guid}/preview", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var clip = await db.Clips.Where(c => c.Id == id).Select(c => new { c.OutputPath }).FirstOrDefaultAsync(ct);
            if (clip is null) return ClipNotFound();
            return clip.OutputPath is null || !File.Exists(clip.OutputPath) ? NoVideoYet() : Results.File(clip.OutputPath, "video/mp4", enableRangeProcessing: true);
        })
            .WithSummary("Toca o MP4 pronto de um corte na tela. Não desenha prévia de um corte sem render.");

        return endpoints;
    }

    private static IResult ClipNotFound() => ApiError.NotFound("clip_not_found", NotFoundSentences.NoClip);
    private static IResult NoVideoYet() => ApiError.NotFound("clip_video_not_found", "Este corte não tem um vídeo pronto. Renderize o corte e espere o trabalho terminar.");

    private static string SanitizeFileName(string value) => string.Concat(value.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c));
}
