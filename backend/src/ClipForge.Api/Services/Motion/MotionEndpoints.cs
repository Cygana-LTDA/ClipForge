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
                {
                    Demand = new(JobWeight.Slot, "api-ffmpeg-render", "motion"),
                    ProjectsAsync = JobProjects.InFiles((id, ct) => provider.GetRequiredService<MotionRendering>().ProjectOfAsync(id, ct)),
                });

    public static void MapMotion(this WebApplication app)
    {
        var routes = app.MapGroup("/api/motion");
        routes.MapGet("/projects", async (MotionStore store, CancellationToken ct) => Results.Ok(await store.ListAsync(ct)))
            .WithSummary("Lista os carrosséis em vídeo. Não inclui animações nem outros vídeos.");
        routes.MapPost("/projects", (HttpRequest request, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = await Read<MotionCreate>(request, ct);
                var project = await store.CreateAsync(input.Name, input.Document, ct);
                return Results.Created($"/api/motion/projects/{project.Project.Id}", project);
            }))
            .WithSummary("Cria um carrossel em vídeo com nome e documento. Os arquivos entram depois.");
        routes.MapGet("/projects/{project:guid}", (Guid project, MotionStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.GetAsync(project, ct))))
            .WithSummary("Abre um carrossel: documento atual, arquivos e o render dessa versão, se houver.");
        routes.MapPut("/projects/{project:guid}", (Guid project, HttpRequest request, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = await Read<MotionSave>(request, ct);
                return Results.Ok(await store.SaveAsync(project, input.ExpectedRevisionId, input.Document, ct));
            }))
            .WithSummary("Salva o documento do carrossel como revisão nova e atual. As anteriores continuam guardadas.");
        routes.MapPost("/projects/{project:guid}/assets", (Guid project, HttpRequest request, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                if (!request.HasFormContentType) throw new ArgumentException("Envie um arquivo local.");
                var form = await request.ReadFormAsync(ct);
                var file = form.Files.GetFile("file") ?? throw new ArgumentException("Envie um arquivo local.");
                return Results.Ok(await store.ImportAsync(project, file, ct));
            }))
            .WithSummary("Importa uma imagem, vídeo ou áudio local para o carrossel. Um SVG é guardado como PNG.");
        routes.MapGet("/projects/{project:guid}/assets/{id:guid}", (Guid project, Guid id, MotionStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                var asset = (await store.AssetsAsync(project, ct)).FirstOrDefault(item => item.Id == id);
                if (asset is null) return ApiError.NotFound("motion_asset_not_found", "Arquivo não encontrado nesta composição.");
                var file = store.AssetFile(project, asset);
                return File.Exists(file) ? Results.File(file, asset.ContentType, enableRangeProcessing: true)
                    : ApiError.NotFound("motion_asset_not_found", "O arquivo desta composição não está mais no lugar.");
            }))
            .WithSummary("Devolve um arquivo importado para o carrossel.");
        routes.MapPost("/projects/{project:guid}/revisions/{revision:guid}/render",
            (Guid project, Guid revision, MotionRendering renderer, JobQueue queue, CancellationToken ct) => Handle(async () =>
            {
                var job = await renderer.CreateAsync(project, revision, ct);
                if (job.Status == JobStatus.Queued) queue.Enqueue(job.Id);
                return job.Status == JobStatus.Completed ? Results.Ok(JobDto.From(job)) :
                    Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
            }))
            .WithSummary("Pede o vídeo de uma revisão do carrossel. Se já existe ou está em andamento, devolve o mesmo trabalho.");
        routes.MapGet("/renders/{id:guid}", async (Guid id, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetOutputAsync(id, ct) is { } output
                ? Results.File(output, "video/mp4", "composicao.mp4", enableRangeProcessing: true)
                : ApiError.NotFound("motion_render_not_found", "Este trabalho não existe ou não tem um vídeo pronto."))
            .WithSummary("Baixa o MP4 pronto do carrossel. O estado do trabalho está em /api/jobs/{id}.");
        // Cards exist for v2 exports: one silent MP4 per scene plus the PNG of its last frame.
        routes.MapGet("/renders/{id:guid}/cards", async (Guid id, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetCardsAsync(id, ct) is { } cards
                ? Results.Ok(cards.Select(card => new
                {
                    card.Index, card.SceneId, card.Name, card.DurationFrames,
                    video = $"/api/motion/renders/{id}/cards/{card.Index}",
                    poster = $"/api/motion/renders/{id}/cards/{card.Index}/poster",
                }))
                : ApiError.NotFound("motion_cards_not_found", "Este trabalho não existe, não terminou ou é de uma versão sem cards separados."))
            .WithSummary("Lista os cards de um render do carrossel, com o endereço do vídeo e da capa de cada um.");
        routes.MapGet("/renders/{id:guid}/cards/{index:int}", async (Guid id, int index, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetCardFileAsync(id, index, false, ct) is { } file
                ? Results.File(file, "video/mp4", MotionRendering.CardName(index) + ".mp4", enableRangeProcessing: true) : CardNotFound())
            .WithSummary("Baixa o MP4 mudo de um card do carrossel.");
        routes.MapGet("/renders/{id:guid}/cards/{index:int}/poster", async (Guid id, int index, MotionRendering renderer, CancellationToken ct) =>
            await renderer.GetCardFileAsync(id, index, true, ct) is { } file
                ? Results.File(file, "image/png", MotionRendering.CardName(index) + ".png") : CardNotFound())
            .WithSummary("Baixa a capa de um card do carrossel: o último quadro, em PNG.");
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/frames/{frame:int}",
            (Guid project, Guid revision, int frame, MotionRendering renderer, CancellationToken ct) => Handle(async () =>
                Results.File(await renderer.RenderFrameAsync(project, revision, frame, ct), "image/png")))
            .WithSummary("Desenha um quadro do carrossel em PNG, sem renderizar o vídeo.");
        // Brand-kit fonts for the browser preview; the export reads the same files from disk.
        routes.MapGet("/fonts/{family}", (string family, MotionTools tools) =>
            tools.FontFile(family) is { } file ? Results.File(file, "font/ttf") : ApiError.NotFound("font_not_found", "Esta fonte não está nos kits de marca."))
            .WithSummary("Devolve o arquivo de uma fonte dos kits de marca, para a prévia do carrossel.");
    }

    private static IResult CardNotFound() => ApiError.NotFound("motion_card_not_found", "Este trabalho não tem um card pronto com este número.");

    private static async Task<T> Read<T>(HttpRequest request, CancellationToken ct) =>
        await ApiError.RequireJson(request).ReadFromJsonAsync<T>(MotionStore.Json, ct) ?? throw new ArgumentException("Documento de composição ausente.");

    private static async Task<IResult> Handle(Func<Task<IResult>> action)
    {
        try { return await action(); }
        catch (JsonException) { return ApiError.Invalid("Documento de composição inválido.", "invalid_json"); }
        catch (Exception ex) when (ex is ArgumentException or InvalidDataException) { return ApiError.Invalid(ex.Message); }
        catch (KeyNotFoundException ex) { return ApiError.NotFound(ex, "composition_revision_not_found"); }
        catch (MotionConflictException ex) { return ApiError.Conflict("composition_conflict", ex.Message); }
        catch (MotionNotInstalledException ex) { return ApiError.Result(StatusCodes.Status500InternalServerError, "motion_not_installed", ex.Message); }
    }

    private sealed record MotionCreate([property: JsonRequired] string Name, [property: JsonRequired] MotionDocument Document);
    private sealed record MotionSave([property: JsonRequired] Guid ExpectedRevisionId, [property: JsonRequired] MotionDocument Document);
}
