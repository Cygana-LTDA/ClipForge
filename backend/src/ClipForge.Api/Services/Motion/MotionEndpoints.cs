using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Models;
using ClipForge.Core;

namespace ClipForge.Api.Services.Motion;

public static class MotionEndpoints
{
    public static IServiceCollection AddMotion(this IServiceCollection services) =>
        services.AddSingleton<MotionStore>().AddSingleton<MotionRendering>();

    public static void MapMotion(this WebApplication app)
    {
        var routes = app.MapGroup("/api/motion");
        routes.MapGet("/projects", async (MotionStore store, CancellationToken ct) => Results.Ok(await store.ListAsync(ct)));
        routes.MapPost("/projects", (HttpRequest request, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = await Read<MotionCreate>(request, ct);
                var project = await store.CreateAsync(input.Name, input.Document, ct);
                return Results.Created($"/api/motion/projects/{project.Project.Id}", project);
            }));
        routes.MapGet("/projects/{project:guid}", (Guid project, MotionStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.GetAsync(project, ct))));
        routes.MapPut("/projects/{project:guid}", (Guid project, HttpRequest request, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = await Read<MotionSave>(request, ct);
                return Results.Ok(await store.SaveAsync(project, input.ExpectedRevisionId, input.Document, ct));
            }));
        routes.MapPost("/projects/{project:guid}/assets", (Guid project, HttpRequest request, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                if (!request.HasFormContentType) throw new ArgumentException("Envie um arquivo local.");
                var form = await request.ReadFormAsync(ct);
                var file = form.Files.GetFile("file") ?? throw new ArgumentException("Envie um arquivo local.");
                return Results.Ok(await store.ImportAsync(project, file, ct));
            }));
        routes.MapGet("/projects/{project:guid}/assets/{id:guid}", (Guid project, Guid id, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                var asset = (await store.AssetsAsync(project, ct)).FirstOrDefault(item => item.Id == id);
                if (asset is null) return Results.NotFound();
                var file = store.AssetFile(project, asset);
                return File.Exists(file) ? Results.File(file, asset.ContentType, enableRangeProcessing: true) : Results.NotFound();
            }));
        routes.MapPost("/projects/{project:guid}/revisions/{revision:guid}/render",
            (Guid project, Guid revision, MotionRendering renderer, JobQueue queue, CancellationToken ct) => Handle(async () =>
            {
                var job = await renderer.CreateAsync(project, revision, ct);
                if (job.Status == JobStatus.Queued) queue.Enqueue(job.Id);
                return job.Status == JobStatus.Completed ? Results.Ok(JobDto.From(job)) :
                    Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
            }));
        routes.MapGet("/renders/{id:guid}", async (Guid id, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetOutputAsync(id, ct) is { } output
                ? Results.File(output, "video/mp4", "composicao.mp4", enableRangeProcessing: true) : Results.NotFound());
    }

    private static async Task<T> Read<T>(HttpRequest request, CancellationToken ct) =>
        await request.ReadFromJsonAsync<T>(MotionStore.Json, ct) ?? throw new ArgumentException("Documento de composição ausente.");

    private static async Task<IResult> Handle(Func<Task<IResult>> action)
    {
        try { return await action(); }
        catch (JsonException) { return Results.BadRequest(new { error = "Documento de composição inválido." }); }
        catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
        catch (InvalidDataException ex) { return Results.BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return Results.NotFound(new { error = ex.Message }); }
        catch (MotionConflictException ex) { return Results.Conflict(new { error = ex.Message }); }
    }

    private sealed record MotionCreate([property: JsonRequired] string Name, [property: JsonRequired] MotionDocument Document);
    private sealed record MotionSave([property: JsonRequired] Guid ExpectedRevisionId, [property: JsonRequired] MotionDocument Document);
}
