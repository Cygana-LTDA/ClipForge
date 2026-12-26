using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (InvalidOperationException ex) { return Results.BadRequest(new { error = ex.Message }); }
        });

        endpoints.MapGet("/api/clips/{id:guid}/edit-revisions", async (Guid id, EditRevisionService edits, CancellationToken ct) =>
        {
            try { return Results.Ok(await edits.GetHistoryAsync(id, ct)); }
            catch (KeyNotFoundException) { return Results.NotFound(); }
        });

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
                var revision = await edits.CreateAsync(id, input, ct, EditorActivityService.ClientOf(request));
                await production.ScheduleRenderAsync(id, ct);
                return Results.Created($"/api/clips/{id}/edit-revisions/{revision.Id}", revision);
            }
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
            {
                return Results.BadRequest(new { error = ex.Message });
            }
        });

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
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (InvalidOperationException ex) { return Results.Conflict(new { error = ex.Message }); }
        });

        endpoints.MapPost("/api/projects/{id:guid}/clips", async (Guid id, CreateClipRequest input, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var result = (await production.CreateAsync(id, [input], ct))[0];
                return Results.Created($"/api/clips/{result.Clip.Id}", ClipDto.From(result.Clip));
            }
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
        });

        endpoints.MapPost("/api/projects/{id:guid}/clips/batch", async (Guid id, CreateClipBatchRequest input, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var result = await production.CreatePipelineAsync(id, input.Clips, input.RequestId, stopOnFailure: false, ct);
                return Results.Accepted($"/api/projects/{id}/clips", new
                {
                    clips = result.Created.Select(item => ClipDto.From(item.Clip)),
                    jobs = result.Created.Select(item => JobDto.From(item.Job)),
                    failures = result.Failures
                });
            }
            catch (KeyNotFoundException) { return Results.NotFound(); }
            catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
        });

        endpoints.MapGet("/api/projects/{id:guid}/clips", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            return Results.Ok((await db.Clips.AsNoTracking().Where(c => c.ProjectId == id).ToListAsync(ct)).OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
        });

        endpoints.MapPost("/api/clips/{id:guid}/render", async (Guid id, ClipProductionService production, CancellationToken ct) =>
        {
            try
            {
                var job = await production.ScheduleRenderAsync(id, ct);
                return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
            }
            catch (KeyNotFoundException) { return Results.NotFound(); }
        });

        endpoints.MapGet("/api/clips/{id:guid}/download", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var clip = await db.Clips.AsNoTracking().FirstOrDefaultAsync(c => c.Id == id, ct);
            return clip?.OutputPath is null || !File.Exists(clip.OutputPath) ? Results.NotFound() : Results.File(clip.OutputPath, "video/mp4", $"{SanitizeFileName(clip.Title)}.mp4", enableRangeProcessing: true);
        });

        endpoints.MapGet("/api/clips/{id:guid}/preview", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
        {
            await using var db = await factory.CreateDbContextAsync(ct);
            var path = await db.Clips.Where(c => c.Id == id).Select(c => c.OutputPath).FirstOrDefaultAsync(ct);
            return path is null || !File.Exists(path) ? Results.NotFound() : Results.File(path, "video/mp4", enableRangeProcessing: true);
        });

        return endpoints;
    }

    private static string SanitizeFileName(string value) => string.Concat(value.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c));
}
