using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Models;
using ClipForge.Core;

namespace ClipForge.Api.Services.Motion;

public static class MotionEndpoints
{
    public static IServiceCollection AddMotion(this IServiceCollection services) =>
        services.AddSingleton(provider => MotionTools.From(provider.GetRequiredService<IWebHostEnvironment>()))
            .AddSingleton<MotionStore>().AddSingleton<MotionRendering>()
            .AddSingleton(provider => new JobDefinition(JobKinds.MotionRender, JobLane.NarrativeRenders,
                (_, job, ct) => provider.GetRequiredService<MotionRendering>().ProcessAsync(job.Id, ct))
                { Demand = new(JobWeight.Slot, "api-ffmpeg-render", "motion") });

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
        // Cards exist for v2 exports: one silent MP4 per scene plus the PNG of its last frame.
        routes.MapGet("/renders/{id:guid}/cards", async (Guid id, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetCardsAsync(id, ct) is { } cards
                ? Results.Ok(cards.Select(card => new
                {
                    card.Index, card.SceneId, card.Name, card.DurationFrames,
                    video = $"/api/motion/renders/{id}/cards/{card.Index}",
                    poster = $"/api/motion/renders/{id}/cards/{card.Index}/poster",
                }))
                : Results.NotFound());
        routes.MapGet("/renders/{id:guid}/cards/{index:int}", async (Guid id, int index, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetCardFileAsync(id, index, false, ct) is { } file
                ? Results.File(file, "video/mp4", MotionRendering.CardName(index) + ".mp4", enableRangeProcessing: true) : Results.NotFound());
        routes.MapGet("/renders/{id:guid}/cards/{index:int}/poster", async (Guid id, int index, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetCardFileAsync(id, index, true, ct) is { } file
                ? Results.File(file, "image/png", MotionRendering.CardName(index) + ".png") : Results.NotFound());
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/frames/{frame:int}",
            (Guid project, Guid revision, int frame, MotionRendering renderer, CancellationToken ct) => Handle(async () =>
                Results.File(await renderer.RenderFrameAsync(project, revision, frame, ct), "image/png")));
        // Brand-kit fonts for the browser preview; the export reads the same files from disk.
        routes.MapGet("/fonts/{family}", (string family, MotionTools tools) =>
            tools.FontFile(family) is { } file ? Results.File(file, "font/ttf") : Results.NotFound());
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
        catch (Exception ex) when (ex is ProcessFailedException or MotionNotInstalledException) { return Results.Problem(ex.Message, statusCode: StatusCodes.Status500InternalServerError); }
    }

    private sealed record MotionCreate([property: JsonRequired] string Name, [property: JsonRequired] MotionDocument Document);
    private sealed record MotionSave([property: JsonRequired] Guid ExpectedRevisionId, [property: JsonRequired] MotionDocument Document);
}
