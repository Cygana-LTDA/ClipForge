using System.Globalization;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Core;
using ClipForge.Core.Animation;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// Local API of the animation engine (<c>/api/animation</c>). The first client is an agent, so every error has a
/// stable <c>code</c>, a Portuguese <c>error</c>, a <c>hint</c> when there is something to run, and, for documents, the
/// Core <c>issues</c> unchanged. Reference for agents: <c>skills/clipforge-animation-engine/references/api.md</c>.
/// </summary>
public static class AnimationEndpoints
{
    public static IServiceCollection AddAnimation(this IServiceCollection services) =>
        services.AddSingleton(provider => AnimationTools.From(provider.GetRequiredService<IWebHostEnvironment>(),
                provider.GetRequiredService<IConfiguration>(), provider.GetRequiredService<IExternalProcessRunner>()))
            .AddSingleton<IAnimationNarrationSource, AnimationNarrationSource>()
            // audio.music tracks come from the vertical-ad track catalog store (registered by AddVerticalAds).
            .AddSingleton<IAnimationTrackSource, AnimationTrackCatalogSource>()
            // Project assets (F5): the context builder, the renderer and the Player's frame cache read the same store.
            .AddSingleton<AnimationAssetStore>()
            .AddSingleton<AnimationVideoFrameCache>()
            .AddSingleton<AnimationContextBuilder>()
            .AddSingleton<AnimationStore>()
            // GPT/Claude exchange (F6): clipforge.animation-package export and clipforge.animation-import.
            .AddSingleton<AnimationExchange>()
            .AddSingleton<IAnimationRendererProcess, AnimationRendererProcess>()
            .AddSingleton<AnimationRendering>()
            .AddSingleton(provider => AnimationJobs.Render(provider.GetRequiredService<AnimationRendering>()))
            .AddSingleton(provider => AnimationJobs.Lint(provider.GetRequiredService<AnimationRendering>()));

    public static void MapAnimation(this WebApplication app)
    {
        var routes = app.MapGroup("/api/animation");

        routes.MapGet("/environment", async (AnimationTools tools, CancellationToken ct) => Results.Ok(await tools.ReportAsync(ct)))
            .WithSummary("Diz se esta máquina está pronta para renderizar animações e, quando não está, o que falta.");
        // The manifest is served byte for byte: it is the catalog of brands, templates, elements and prop schemas.
        routes.MapGet("/manifest", (AnimationTools tools, HttpResponse response) => Handle(() =>
        {
            var manifest = tools.GetManifest();
            response.Headers.ETag = $"\"{manifest.Sha256}\"";
            // The body is the file byte for byte, so the warning goes beside it.
            if (tools.StaleBuild().Count > 0) response.Headers["X-ClipForge-Build"] = "stale";
            return Task.FromResult(Results.Bytes(manifest.Bytes, "application/json"));
        }))
            .WithSummary("Lê o catálogo do motor de animação: marcas, modelos de cena, elementos e os campos que cada um aceita.");

        // Tracks audio.music.trackId may name. Always 200: without the catalog the list is empty and `notice` says where it was looked for.
        routes.MapGet("/tracks", (IAnimationTrackSource tracks, CancellationToken ct) => Handle(async () =>
        {
            var listing = await tracks.ListAsync(ct);
            return Results.Ok(new { Tracks = listing.Tracks.Select(item => item.Track), listing.Searched, listing.Notice });
        }))
            .WithSummary("Lista as trilhas que a animação pode usar em audio.music.trackId.");

        // Brand and motion guide of a kit (clipforge.animation-brand-guide v1), checked against the current manifest.
        routes.MapGet("/brands/{brand}/guide", (string brand, AnimationTools tools, HttpResponse response) => Handle(() =>
        {
            var guides = tools.GetBrandGuides();
            if (!guides.Guides.TryGetValue(brand, out var guide)) return Task.FromResult(NotFound($"A marca \"{brand}\" não tem guia."));
            response.Headers.ETag = $"\"{guides.Sha256}\"";
            return Task.FromResult(Results.Json(guide));
        }))
            .WithSummary("Lê o guia de uma marca para as animações: cores, fontes e regras de movimento.");

        // projectId (optional): asset props are checked against that project's assets, as saving does.
        routes.MapPost("/validate", (HttpRequest request, bool? includeComposition, Guid? projectId, AnimationStore store, AnimationTools tools, CancellationToken ct) => Handle(async () =>
        {
            var document = await ReadDocumentAsync(request, ct);
            var (result, built) = await store.ValidateAsync(document, projectId, ct);
            return Results.Ok(new
            {
                result.Valid,
                built.DocumentSha256,
                ManifestSha256 = built.Manifest.Sha256,
                result.Issues,
                // Null when dist/ is up to date: an "unknown" in the issues may be a build that is behind the code.
                BuildNotice = tools.BuildNotice(),
                Summary = result.Composition is { } composition ? Summary(composition) : null,
                Composition = includeComposition == true && result.Composition is { } full
                    ? JsonNode.Parse(AnimationCanonicalJson.Serialize(full)) : null,
            });
        }))
            .WithSummary("Confere um documento de animação e lista os problemas. Não grava nada.");

        routes.MapGet("/projects", async (AnimationStore store, CancellationToken ct) => Results.Ok(await store.ListAsync(ct)))
            .WithSummary("Lista os projetos de animação. Não inclui vídeos, carrosséis nem produções narrativas.");
        routes.MapPost("/projects", (HttpRequest request, AnimationStore store, CancellationToken ct) => Handle(async () =>
        {
            var input = await ReadJsonAsync<CreateProject>(request, ct);
            var project = await store.CreateAsync(input.Name, ct);
            return Results.Created($"/api/animation/projects/{project.Id}", project);
        }))
            .WithSummary("Cria um projeto de animação só com o nome. O documento entra depois, como revisão.");
        routes.MapGet("/projects/{project:guid}", (Guid project, AnimationStore store, CancellationToken ct) =>
            Handle(async () => Results.Ok(await store.GetAsync(project, ct))))
            .WithSummary("Lê um projeto de animação: nome, formato, revisão atual e histórico.");
        routes.MapGet("/projects/{project:guid}/revisions", (Guid project, AnimationStore store, CancellationToken ct) => Handle(async () =>
        {
            await store.RequireProjectAsync(project, ct);
            return Results.Ok(await store.RevisionsAsync(project, ct));
        }))
            .WithSummary("Lista as revisões de um projeto de animação, sem os documentos.");

        MapAssets(routes);
        MapExchange(routes);

        // The body is the document itself: its bytes are stored as received and hashed as received.
        routes.MapPost("/projects/{project:guid}/revisions", (Guid project, HttpRequest request, string? expectedCurrentRevisionId,
            AnimationStore store, CancellationToken ct) => Handle(async () =>
        {
            var (expect, expected) = ParseExpected(expectedCurrentRevisionId);
            var document = await ReadDocumentAsync(request, ct);
            var saved = await store.SaveRevisionAsync(project, document, expect, expected, ct);
            var body = new { saved.Project, saved.Revision, saved.Created, Summary = Summary(saved.Composition), Links = Links(project, saved.Revision.Id) };
            return saved.Created
                ? Results.Created($"/api/animation/projects/{project}/revisions/{saved.Revision.Id}", body)
                : Results.Ok(body);
        }))
            .WithSummary("Valida o documento enviado no corpo e grava como revisão nova e atual. Documento inválido não é gravado.");
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}", (Guid project, Guid revision, AnimationStore store,
            AnimationRendering renderer, CancellationToken ct) => Handle(async () =>
        {
            var metadata = await store.RequireRevisionAsync(project, revision, ct);
            var current = (await store.RequireProjectAsync(project, ct)).CurrentRevisionId == revision;
            return Results.Ok(new { Revision = metadata, Current = current, Renders = await renderer.RevisionJobsAsync(project, revision, ct),
                Links = Links(project, revision) });
        }))
            .WithSummary("Lê os dados de uma revisão e os renders dela. O documento está em /document.");
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/document", (Guid project, Guid revision, AnimationStore store,
            CancellationToken ct) => Handle(async () => Results.Bytes(await store.ReadDocumentAsync(project, revision, ct), "application/json")))
            .WithSummary("Devolve o documento da revisão, exatamente como foi enviado.");
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/composition", (Guid project, Guid revision, AnimationStore store,
            CancellationToken ct) => Handle(async () =>
        {
            var validated = await store.LoadValidatedAsync(project, revision, ct);
            return Results.Text(AnimationCanonicalJson.Serialize(validated.Composition), "application/json");
        }))
            .WithSummary("Lê a composição que o motor calcula do documento, com os tempos de cada cena em quadros.");
        // The pitch of every frame that has a DataSound tone, to check the sound without rendering or hearing it.
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/tone", (Guid project, Guid revision, AnimationStore store,
            CancellationToken ct) => Handle(async () =>
        {
            var validated = await store.LoadValidatedAsync(project, revision, ct);
            if (validated.Composition.Sonify is null) throw new ArgumentException("Esta revisão não tem audio.sonify ligado: não há tom para exportar.");
            return Results.Text(ToneCsv(validated.Composition), "text/csv; charset=utf-8");
        }))
            .WithSummary("Exporta em CSV a altura do som dos dados em cada quadro. Só serve para revisão com audio.sonify.");
        routes.MapPut("/projects/{project:guid}/current", (Guid project, HttpRequest request, AnimationStore store, CancellationToken ct) =>
            Handle(async () =>
            {
                using var body = await ReadJsonDocumentAsync(request, ct);
                var root = body.RootElement;
                if (root.ValueKind != JsonValueKind.Object || root.EnumerateObject().Any(p => p.Name is not ("revisionId" or "expectedCurrentRevisionId")) ||
                    !root.TryGetProperty("revisionId", out var id) || id.ValueKind != JsonValueKind.String || !id.TryGetGuid(out var revisionId))
                    throw new ArgumentException("Envie { \"revisionId\": \"…\", \"expectedCurrentRevisionId\": \"…\" | null }.");
                var expect = root.TryGetProperty("expectedCurrentRevisionId", out var expectedValue);
                Guid? expected = null;
                if (expect && expectedValue.ValueKind != JsonValueKind.Null)
                    expected = expectedValue.ValueKind == JsonValueKind.String && expectedValue.TryGetGuid(out var parsed)
                        ? parsed : throw new ArgumentException("expectedCurrentRevisionId precisa ser UUID ou null.");
                return Results.Ok(await store.SetCurrentAsync(project, revisionId, expect, expected, ct));
            }))
            .WithSummary("Torna atual uma revisão que já existe, para voltar a uma versão anterior. Não cria revisão.");

        routes.MapPost("/projects/{project:guid}/revisions/{revision:guid}/renders", (Guid project, Guid revision, HttpRequest request,
            AnimationRendering renderer, JobQueue queue, DownloadProgressStore progress, CancellationToken ct) => Handle(async () =>
        {
            var input = await ReadJsonAsync<RenderRequest>(request, ct);
            // overlay (F5): a frame range rendered with alpha for a sequence; the other profiles take no range.
            if ((input.Profile == AnimationRenderProfiles.Overlay) != (input.StartFrame is not null || input.EndFrame is not null))
                throw new ArgumentException("startFrame e endFrame existem só no perfil overlay, e o overlay exige os dois.");
            var job = input.Profile == AnimationRenderProfiles.Overlay
                ? await renderer.CreateOverlayAsync(project, revision,
                    input.StartFrame ?? throw new ArgumentException("Informe startFrame do overlay."),
                    input.EndFrame ?? throw new ArgumentException("Informe endFrame do overlay."), ct)
                : await renderer.CreateAsync(project, revision, input.Profile, ct);
            // The job row is committed by CreateAsync before it is dispatched.
            if (job.Status == JobStatus.Queued) queue.Enqueue(job.Id);
            var status = await renderer.GetStatusAsync(job.Id, ct) ?? throw new KeyNotFoundException("Job de render não encontrado.");
            // Nobody waits for a lint here: the cached one (if any) comes along so its warnings are visible.
            var lint = await renderer.CachedLintAsync(project, revision, ct);
            return job.Status == JobStatus.Completed
                ? Results.Ok(StatusBody(status, progress, lint))
                : Results.Accepted($"/api/animation/renders/{job.Id}", StatusBody(status, progress, lint));
        }))
            .WithSummary("Pede o vídeo da revisão: rascunho, entrega ou um trecho transparente para a Edição. Devolve o trabalho já existente, se houver.");
        // Layout lint (docs/index.html#animacao-lint): 200 with the result when it is known; otherwise 202 with the job that
        // makes it, followed and cancelled like a render. Asking again after the job ends reads the result.
        routes.MapPost("/projects/{project:guid}/revisions/{revision:guid}/lint", (Guid project, Guid revision, AnimationRendering renderer,
            JobQueue queue, DownloadProgressStore progress, CancellationToken ct) => Handle(async () =>
        {
            var (report, job) = await renderer.RequestLintAsync(project, revision, ct);
            if (report is not null) return Results.Ok(LintBody(report));
            // The job row is committed by RequestLintAsync before it is dispatched.
            if (job!.Status == JobStatus.Queued) queue.Enqueue(job.Id);
            var status = await renderer.GetStatusAsync(job.Id, ct) ?? throw new KeyNotFoundException("Job de lint não encontrado.");
            return Results.Accepted($"/api/animation/renders/{job.Id}", StatusBody(status, progress));
        }))
            .WithSummary("Confere o layout e o movimento da revisão. Devolve o resultado, ou o trabalho que vai produzir esse resultado.");
        // Both reads say why a queued job waits (job.waitReason), as GET /api/jobs/{id} does.
        routes.MapGet("/renders/{job:guid}", (Guid job, AnimationRendering renderer, DownloadProgressStore progress,
            IDbContextFactory<AppDbContext> databases, [FromServices] MachineScheduler? machine, CancellationToken ct) =>
            Handle(async () => await renderer.GetStatusAsync(job, ct) is { } status
                ? Results.Ok(StatusBody(status, progress, waitReason: await WaitReasonAsync(status.Job, databases, machine, ct)))
                : NotFound("Job de render de animação não encontrado.")))
            .WithSummary("Lê o estado de um render ou de uma conferência de layout, com o resultado ou a falha e o que fazer em seguida.");
        // Long poll for agents: returns when the status changes or reaches a final state, or when the timeout ends.
        routes.MapGet("/renders/{job:guid}/wait", (Guid job, int? timeoutSeconds, AnimationRendering renderer, DownloadProgressStore progress,
            IDbContextFactory<AppDbContext> databases, [FromServices] MachineScheduler? machine, CancellationToken ct) => Handle(async () =>
        {
            var timeout = TimeSpan.FromSeconds(Math.Clamp(timeoutSeconds ?? 20, 1, 30));
            var first = await renderer.GetStatusAsync(job, ct);
            if (first is null) return NotFound("Job de render de animação não encontrado.");
            var started = DateTimeOffset.UtcNow;
            var status = first;
            while (!IsTerminal(status.Job.Status) && DateTimeOffset.UtcNow - started < timeout)
            {
                await Task.Delay(500, ct);
                status = await renderer.GetStatusAsync(job, ct) ?? status;
                if (status.Job.Status != first.Job.Status) break;
            }
            return Results.Ok(StatusBody(status, progress, waitReason: await WaitReasonAsync(status.Job, databases, machine, ct)));
        }))
            .WithSummary("Espera até 30 s o estado do render mudar e devolve o estado. Serve para acompanhar sem perguntar toda hora.");
        routes.MapPost("/renders/{job:guid}/cancel", (Guid job, AnimationRendering renderer, JobQueue queue, DownloadProgressStore progress,
            CancellationToken ct) => Handle(async () =>
        {
            if (await renderer.GetStatusAsync(job, ct) is null) return NotFound("Job de render de animação não encontrado.");
            await queue.CancelAsync(job, ct);
            var status = await renderer.GetStatusAsync(job, ct);
            return Results.Accepted($"/api/animation/renders/{job}", StatusBody(status!, progress));
        }))
            .WithSummary("Cancela um render ou uma conferência de layout de animação.");
        routes.MapGet("/renders/{job:guid}/video", async (Guid job, AnimationRendering renderer, CancellationToken ct) =>
            await renderer.GetOutputAsync(job, ct) is { } file
                ? file.EndsWith(".mov", StringComparison.OrdinalIgnoreCase)
                    ? Results.File(file, "video/quicktime", $"overlay-{job:N}.mov", enableRangeProcessing: true)
                    : Results.File(file, "video/mp4", $"animacao-{job:N}.mp4", enableRangeProcessing: true)
                : NotFound("O job não tem vídeo concluído."))
            .WithSummary("Devolve o vídeo pronto do render: MP4, ou MOV quando é um trecho transparente.");
        routes.MapGet("/renders/{job:guid}/frame-hashes", async (Guid job, AnimationRendering renderer, CancellationToken ct) =>
            await renderer.GetFrameHashesAsync(job, ct) is { } file ? Results.File(file, "application/json") : NotFound("O job não tem frame-hashes.json."))
            .WithSummary("Devolve o hash de cada quadro do render, para provar que dois renders são iguais.");

        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/frames/{frame:int}", (Guid project, Guid revision, int frame,
            AnimationRendering renderer, CancellationToken ct) => Handle(async () =>
        {
            var file = (await renderer.RenderFramesAsync(project, revision, [frame], ct))[0];
            return Results.File(file.Path, "image/png", entityTag: new Microsoft.Net.Http.Headers.EntityTagHeaderValue($"\"{file.Sha256}\""));
        }))
            .WithSummary("Desenha um quadro da revisão em PNG, no tamanho final, sem renderizar o vídeo.");
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/frames", (Guid project, Guid revision, string? at,
            AnimationRendering renderer, CancellationToken ct) => Handle(async () =>
        {
            var frames = ParseFrames(at);
            var files = await renderer.RenderFramesAsync(project, revision, frames, ct);
            return Results.Ok(new
            {
                Frames = files.Select(file => new
                {
                    file.Frame, file.Sha256, Url = $"/api/animation/projects/{project}/revisions/{revision}/frames/{file.Frame}",
                }),
            });
        }))
            .WithSummary("Desenha os quadros pedidos em at e devolve o endereço de cada PNG. Não devolve as imagens.");
        routes.MapGet("/projects/{project:guid}/revisions/{revision:guid}/contact-sheet", (Guid project, Guid revision, int? samples,
            AnimationRendering renderer, HttpResponse response, CancellationToken ct) => Handle(async () =>
        {
            var (file, tiles) = await renderer.ContactSheetAsync(project, revision, samples ?? 6, ct);
            response.Headers["X-Animation-Frames"] = string.Join(',', tiles.Select(tile => tile.Frame.ToString(CultureInfo.InvariantCulture)));
            return Results.File(file, "image/png");
        }))
            .WithSummary("Desenha uma folha com o meio de cada cena e outros quadros, para conferir a revisão de uma vez só.");
    }

    /// <summary>
    /// Project assets (F5): raw-body import, list, metadata, content and the Studio Player's video frames. Reference for
    /// agents: <c>references/api.md</c> of the animation Skill; storage and atomicity: <see cref="AnimationAssetStore"/>.
    /// </summary>
    private static void MapAssets(RouteGroupBuilder routes)
    {
        // The body is the file itself; the kind comes from the extension of fileName (whitelist) and the content is checked.
        routes.MapPost("/projects/{project:guid}/assets", (Guid project, string? fileName, HttpRequest request, AnimationStore store,
            AnimationAssetStore assets, CancellationToken ct) => Handle(async () =>
        {
            await store.RequireProjectAsync(project, ct);
            if (request.HttpContext.Features.Get<Microsoft.AspNetCore.Http.Features.IHttpMaxRequestBodySizeFeature>() is { IsReadOnly: false } limit)
                limit.MaxRequestBodySize = AnimationAssetStore.MaxAssetBytes;
            var imported = await assets.ImportAsync(project, fileName, request.Body, request.ContentLength, ct);
            var body = new { Asset = AssetBody(imported.Asset), imported.Created };
            return imported.Created
                ? Results.Created($"/api/animation/projects/{project}/assets/{imported.Asset.AssetId}", body)
                : Results.Ok(body);
        }))
            .WithSummary("Importa uma imagem, vídeo, áudio ou Lottie para o projeto de animação. O corpo é o próprio arquivo, com o nome em fileName.");
        routes.MapGet("/projects/{project:guid}/assets", (Guid project, AnimationStore store, AnimationAssetStore assets, CancellationToken ct) =>
            Handle(async () =>
            {
                await store.RequireProjectAsync(project, ct);
                return Results.Ok((await assets.ListAsync(project, ct)).Select(AssetBody));
            }))
            .WithSummary("Lista os arquivos importados para um projeto de animação.");
        routes.MapGet("/projects/{project:guid}/assets/{asset:guid}", (Guid project, Guid asset, AnimationAssetStore assets, CancellationToken ct) =>
            Handle(async () => Results.Ok(AssetBody(await assets.RequireAsync(project, asset, ct)))))
            .WithSummary("Lê os dados de um arquivo do projeto de animação. Não devolve o arquivo.");
        // Assets are immutable: the content and its frames can be cached by the browser.
        routes.MapGet("/projects/{project:guid}/assets/{asset:guid}/content", (Guid project, Guid asset, AnimationAssetStore assets,
            HttpResponse response, CancellationToken ct) => Handle(async () =>
        {
            var found = await assets.RequireAsync(project, asset, ct);
            response.Headers.CacheControl = "private, max-age=31536000, immutable";
            return Results.File(assets.ContentPath(found), found.MediaType, enableRangeProcessing: true);
        }))
            .WithSummary("Devolve o arquivo importado para o projeto de animação.");
        routes.MapGet("/projects/{project:guid}/assets/{asset:guid}/frames/{name}", (Guid project, Guid asset, string name, string? format,
            AnimationAssetStore assets, AnimationVideoFrameCache frames, HttpResponse response, CancellationToken ct) => Handle(async () =>
        {
            await assets.RequireAsync(project, asset, ct);
            if (frames.FramePath(project, asset, name, FrameFormat.Get(format)) is not { } file)
                return NotFound("Quadro não extraído: peça os assets do Player (POST …/player-assets) com o documento antes.");
            response.Headers.CacheControl = "private, max-age=31536000, immutable";
            return Results.File(file, "image/jpeg");
        }))
            .WithSummary("Devolve um quadro JPEG, já extraído, de um vídeo do projeto de animação. Quem extrai é player-assets.");
        // The Player's boot assets for a document of the project (saved or not): validated with the project's context;
        // the video frames it shows are extracted on demand into the asset's cache, with the renderer's rule and arguments.
        routes.MapPost("/projects/{project:guid}/player-assets", (Guid project, HttpRequest request, AnimationStore store,
            AnimationVideoFrameCache frames, CancellationToken ct) => Handle(async () =>
        {
            var document = await ReadDocumentAsync(request, ct);
            var (result, built) = await store.ValidateAsync(document, project, ct);
            if (!result.Valid || result.Composition is null)
                throw new AnimationValidationFailedException("O documento não passou na validação; corrija antes de pedir os assets do Player.", result.Issues);
            var (assets, extracted) = await frames.PlayerAssetsAsync(project, result.Composition, built.ProjectAssets, ct);
            return Results.Ok(new { Assets = assets, ExtractedFrames = extracted });
        }))
            .WithSummary("Prepara os arquivos e os quadros de vídeo que a prévia da tela usa para mostrar um documento, salvo ou não.");
    }

    /// <summary>
    /// GPT/Claude exchange (F6, <c>docs/index.html#animacao-intercambio</c>): export the package, preview and apply an
    /// import. The import body is the file as written by the author; its SHA-256 makes the apply idempotent.
    /// </summary>
    private static void MapExchange(RouteGroupBuilder routes)
    {
        routes.MapPost("/projects/{project:guid}/package", (Guid project, HttpRequest request, AnimationExchange exchange, CancellationToken ct) =>
            Handle(async () =>
            {
                var input = await ReadJsonAsync<AnimationPackageRequest>(request, ct);
                var bytes = await exchange.ExportPackageAsync(project, input, ct);
                return Results.File(bytes, "application/json", $"animation-package-{project:N}.json");
            }))
            .WithSummary("Exporta o pacote com tudo o que um GPT ou Claude precisa para escrever a animação. Não muda o projeto.");
        routes.MapPost("/projects/{project:guid}/imports/preview", (Guid project, HttpRequest request, AnimationExchange exchange,
            CancellationToken ct) => Handle(async () =>
        {
            var preview = await exchange.PreviewAsync(project, await ReadDocumentAsync(request, ct), ct);
            return Results.Ok(new
            {
                preview.Valid, preview.Stale, preview.AlreadyApplied, preview.ImportSha256, preview.DocumentSha256, preview.ManifestSha256,
                preview.CurrentRevisionId, preview.NextRevisionNumber, preview.Issues,
                Summary = preview.Composition is { } composition ? Summary(composition) : null,
            });
        }))
            .WithSummary("Confere um documento escrito por um GPT ou Claude antes de importar. Não grava nada.");
        routes.MapPost("/projects/{project:guid}/imports/apply", (Guid project, HttpRequest request, AnimationExchange exchange,
            CancellationToken ct) => Handle(async () =>
        {
            var saved = await exchange.ApplyAsync(project, await ReadDocumentAsync(request, ct), ct);
            var body = new
            {
                saved.Project, saved.Revision, saved.Created, saved.Replayed,
                Summary = saved.Composition is { } composition ? Summary(composition) : null, Links = Links(project, saved.Revision.Id),
            };
            return saved.Created
                ? Results.Created($"/api/animation/projects/{project}/revisions/{saved.Revision.Id}", body)
                : Results.Ok(body);
        }))
            .WithSummary("Grava o documento escrito por um GPT ou Claude como revisão nova e atual. Repetir o mesmo arquivo devolve a mesma revisão.");
    }

    private static object AssetBody(AnimationAsset asset) => new
    {
        asset.AssetId, asset.ProjectId, asset.Kind, asset.FileName, asset.MediaType, asset.Bytes, asset.Sha256, asset.CreatedAt, asset.Video, asset.Lottie,
        Url = $"/api/animation/projects/{asset.ProjectId}/assets/{asset.AssetId}/content",
    };

    /// <summary>API code of a range-rule failure (<see cref="AnimationVideoFramesException.Code"/>).</summary>
    internal static string VideoFramesCode(string code) => code switch
    {
        AnimationVideoFramesException.FramesLimit => "animation.video_frames_limit",
        AnimationVideoFramesException.StartAfterEnd => "animation.video_start_after_end",
        _ => "animation.video_frames_failed",
    };

    internal static string ToneCsv(AnimationComposition composition)
    {
        var csv = new System.Text.StringBuilder("frame,seconds,scene,metric,series,value,level,hz,volume\n");
        foreach (var tone in AnimationSonify.Tone(composition))
            csv.Append(System.Globalization.CultureInfo.InvariantCulture,
                $"{tone.Frame},{tone.Frame / (double)composition.Fps:0.###},{tone.SceneId},{tone.MetricIndex},{tone.DataRef},{tone.Value:R},{tone.Level:0.####},{tone.Hz:0.##},{tone.Volume:0.###}\n");
        return csv.ToString();
    }

    private static object Summary(AnimationComposition composition) => new
    {
        composition.DurationFrames,
        DurationSeconds = composition.DurationFrames / (double)composition.Fps,
        composition.Fps,
        composition.Brand,
        DocumentVersion = composition.Version,
        Narration = composition.Narration is not null,
        MusicTrackId = composition.Music?.TrackId,
        Sonify = composition.Sonify is not null,
        Scenes = composition.Scenes.Select((scene, index) => new
        {
            Index = index, scene.Id, scene.Name, scene.Kind, scene.Template, scene.StartFrame, scene.EndFrame, scene.DurationFrames,
            MiddleFrame = scene.StartFrame + (scene.DurationFrames - 1) / 2, Layers = scene.Layers?.Count,
        }),
    };

    private static object Links(Guid project, Guid revision)
    {
        var root = $"/api/animation/projects/{project}/revisions/{revision}";
        return new
        {
            Document = root + "/document", Composition = root + "/composition", Frame = root + "/frames/{frame}",
            Frames = root + "/frames?at=0,15,30", ContactSheet = root + "/contact-sheet?samples=6", Renders = root + "/renders", Lint = root + "/lint",
        };
    }

    /// <summary>The lint of a revision as agents read it; <c>blocking</c> means a delivery render would get 422.</summary>
    private static object LintBody(AnimationLintReport report) => new
    {
        report.ProjectId, report.RevisionId, report.DocumentSha256, report.Blocking, report.Errors, report.Warnings, report.LayoutFrames,
        report.MotionFrames, report.CaptureMethod, report.LintedAt, Cached = true, report.Issues,
        Next = report.Blocking
            ? "Corrija os erros (path aponta o campo; frame, o quadro: GET …/frames/{frame}) e salve uma revisão nova. O rascunho continua permitido."
            : "Sem erros de lint: o render de entrega está liberado. Avisos não bloqueiam.",
    };

    private static async Task<string?> WaitReasonAsync(Job job, IDbContextFactory<AppDbContext> databases, MachineScheduler? machine, CancellationToken ct)
    {
        if (job.Status != JobStatus.Queued) return null;
        await using var db = await databases.CreateDbContextAsync(ct);
        return await JobWaitReasons.ForAsync(db, job, machine, ct);
    }

    private static object StatusBody(AnimationRenderStatus status, DownloadProgressStore progress, AnimationLintReport? lint = null,
        string? waitReason = null)
    {
        var id = status.Job.Id;
        return new
        {
            Job = JobDto.From(status.Job, progress.Get(id)) with { WaitReason = waitReason },
            status.ProjectId,
            status.RevisionId,
            status.Profile,
            status.Overlay,
            Output = status.Output is { } output ? new
            {
                Video = $"/api/animation/renders/{id}/video",
                FrameHashes = $"/api/animation/renders/{id}/frame-hashes",
                output.Sha256, output.Bytes, output.Probe, output.Encoder, output.CaptureMethod, output.ElapsedMs, output.Warnings,
                output.Audio, output.Environment, output.CompletedAt, output.ResumedFrames,
            } : null,
            status.Failure,
            Lint = (lint ?? status.Lint) is { } known ? new { known.Blocking, known.Errors, known.Warnings, known.Issues } : null,
            Next = Next(status),
        };
    }

    /// <summary>What an agent should do next, by status and failure code family.</summary>
    private static string Next(AnimationRenderStatus status) => status.Job.Status switch
    {
        JobStatus.Queued or JobStatus.Running => $"Aguarde com GET /api/animation/renders/{status.Job.Id}/wait." +
            (status.LintPending ? " O lint roda primeiro, e a entrega só segue sem erros." : ""),
        JobStatus.Completed when status.Profile == AnimationRenderProfiles.Lint => "Lint pronto: peça POST …/lint de novo para ler o resultado.",
        JobStatus.Completed when status.Overlay is not null =>
            "Overlay pronto: insira-o numa sequência com a operação put-graphics (mesma revisão e mesmo trecho).",
        JobStatus.Completed => "Baixe o MP4 em output.video. Aprovar ou publicar continua sendo decisão humana.",
        JobStatus.Cancelled => "Cancelado; os parciais foram apagados. Peça o render de novo quando quiser.",
        _ => status.Failure?.Code switch
        {
            AnimationLintBlockedException.Code =>
                "Corrija os erros de lint.issues (path aponta o campo; frame, o quadro) e salve uma revisão nova. O rascunho continua permitido.",
            "animation.document_invalid" => "A revisão não valida mais: rode POST /api/animation/validate, corrija e salve uma revisão nova.",
            { } code when code.StartsWith("environment.", StringComparison.Ordinal) || code is "render.browser_missing" or "render.browser_mismatch"
                or "render.gpu_unexpected" or "render.ffmpeg_missing" or "render.encoder_unavailable" or "render.bundle_mismatch" =>
                "Problema na máquina: confira GET /api/animation/environment e rode scripts/setup-animation.ps1.",
            "render.runtime_not_ready" or "render.runtime_error" or "render.seek_timeout" or "render.request_blocked" =>
                "O template falhou no navegador: peça um PNG do quadro indicado em failure para isolar a cena.",
            "render.video_frames_limit" or "render.video_start_after_end" or "animation.video_frames_limit" or "animation.video_start_after_end" =>
                "Ajuste os vídeos do documento (startSeconds dentro do vídeo; menos quadros de vídeo ao mesmo tempo) e salve uma revisão nova.",
            _ => "Veja failure.code e failure.message; repita o pedido para criar um job novo.",
        },
    };

    private static bool IsTerminal(string status) => status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled;

    private static (bool Expect, Guid? Expected) ParseExpected(string? value) => value switch
    {
        null => (false, null),
        "none" or "null" => (true, null),
        _ when Guid.TryParse(value, out var id) => (true, id),
        _ => throw new ArgumentException("expectedCurrentRevisionId precisa ser um UUID ou none (projeto sem revisão)."),
    };

    private static int[] ParseFrames(string? at)
    {
        var parts = (at ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (parts.Length is 0 or > AnimationRendering.MaxFramesPerRequest)
            throw new ArgumentException($"Informe de 1 a {AnimationRendering.MaxFramesPerRequest} quadros em at, separados por vírgula (ex.: at=0,15,30).");
        return parts.Select(part => int.TryParse(part, NumberStyles.None, CultureInfo.InvariantCulture, out var frame)
            ? frame : throw new ArgumentException($"Quadro inválido: {part}.")).ToArray();
    }

    /// <summary>Reads the raw document. Larger bodies are refused before parsing; the 2 MiB contract limit is the Core's.</summary>
    private static async Task<byte[]> ReadDocumentAsync(HttpRequest request, CancellationToken ct)
    {
        using var buffer = new MemoryStream();
        var chunk = new byte[81920];
        int read;
        while ((read = await request.Body.ReadAsync(chunk, ct)) > 0)
        {
            buffer.Write(chunk, 0, read);
            if (buffer.Length > AnimationStore.MaxRequestBytes) throw new DocumentTooLargeException();
        }
        return buffer.ToArray();
    }

    private static async Task<T> ReadJsonAsync<T>(HttpRequest request, CancellationToken ct) =>
        await ApiError.RequireJson(request).ReadFromJsonAsync<T>(RequestJson, ct) ?? throw new ArgumentException("Corpo JSON ausente.");

    private static async Task<JsonDocument> ReadJsonDocumentAsync(HttpRequest request, CancellationToken ct) =>
        await JsonDocument.ParseAsync(request.Body, cancellationToken: ct);

    private static readonly JsonSerializerOptions RequestJson = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = System.Text.Json.Serialization.JsonUnmappedMemberHandling.Disallow,
        RespectNullableAnnotations = true,
    };

    private static IResult NotFound(string message) => ApiError.Result(StatusCodes.Status404NotFound, "animation.not_found", message);

    /// <summary>Maps the animation exceptions to status codes and the { code, error, hint?, issues? } body agents read.</summary>
    internal static async Task<IResult> Handle(Func<Task<IResult>> action)
    {
        try { return await action(); }
        catch (AnimationLintBlockedException error)
        {
            var report = error.Report;
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, AnimationLintBlockedException.Code, error.Message,
                "Rode POST …/lint para ver as issues, corrija cada path e salve uma revisão nova; o perfil draft continua permitido.",
                report.Issues, new { report.Errors, report.Warnings });
        }
        catch (AnimationOverlayRefusedException error)
        {
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, "animation.overlay_invalid", error.Message, issues: error.Issues);
        }
        catch (AnimationImportRefusedException error)
        {
            return error.Stale
                ? ApiError.Result(StatusCodes.Status409Conflict, "animation.import_stale", error.Message,
                    "Exporte um pacote novo (POST …/package) e refaça o documento a partir dele.", error.Issues)
                : ApiError.Result(StatusCodes.Status422UnprocessableEntity, "animation.import_invalid", error.Message, issues: error.Issues);
        }
        catch (AnimationFormatFixedException error)
        {
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, "animation.format_fixed", error.Message, issues: error.Issues,
                more: new { Expected = error.Expected.Name, Actual = error.Actual.Name });
        }
        catch (AnimationPackageRefusedException error)
        {
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, error.Code, error.Message);
        }
        catch (AnimationValidationFailedException error)
        {
            return ApiError.Result(StatusCodes.Status422UnprocessableEntity, "animation.document_invalid", error.Message, issues: error.Issues);
        }
        catch (AnimationAssetRefusedException error) { return ApiError.Result(error.Status, error.Code, error.Message, issues: error.Issues); }
        catch (AnimationVideoFramesException error)
        {
            // Limit and start-after-end are properties of the document (422); missing frames after a clean FFmpeg exit are not.
            return ApiError.Result(error.Code == AnimationVideoFramesException.FramesMissing
                ? StatusCodes.Status500InternalServerError : StatusCodes.Status422UnprocessableEntity, VideoFramesCode(error.Code), error.Message, more: new { error.AssetId });
        }
        catch (AnimationEnvironmentException error)
        {
            return ApiError.Result(StatusCodes.Status503ServiceUnavailable, error.Code, error.Message, error.Hint, error.Issues);
        }
        catch (AnimationConflictException error)
        {
            return ApiError.Result(StatusCodes.Status409Conflict, "animation.revision_conflict", error.Message, more: new { error.Expected, error.Actual });
        }
        catch (AnimationRenderFailedException error)
        {
            return ApiError.Result(StatusCodes.Status500InternalServerError, error.Failure.Code, error.Failure.Message, more: new { error.Failure });
        }
        catch (DocumentTooLargeException)
        {
            return ApiError.Result(StatusCodes.Status413PayloadTooLarge, "animation.document_too_large", "O corpo passou de 4 MiB; o documento tem até 2 MiB.");
        }
        catch (JsonException error) { return ApiError.InvalidJson(error, "Envie um corpo JSON válido: ele veio vazio ou com erro.", "animation.invalid_request"); }
        catch (ArgumentException error) { return ApiError.Result(StatusCodes.Status400BadRequest, "animation.invalid_request", error.Message); }
        catch (KeyNotFoundException error) { return NotFound(error.Message); }
        catch (InvalidDataException error) { return ApiError.Result(StatusCodes.Status500InternalServerError, "animation.storage_corrupted", error.Message); }
        catch (ProcessFailedException error)
        {
            return ApiError.Result(StatusCodes.Status500InternalServerError, "animation.process_failed", AnimationRendererProtocol.Bounded(error.Message, 1000));
        }
    }

    private sealed class DocumentTooLargeException : Exception;
    private sealed record CreateProject([property: System.Text.Json.Serialization.JsonRequired] string Name);
    private sealed record RenderRequest([property: System.Text.Json.Serialization.JsonRequired] string Profile,
        int? StartFrame = null, int? EndFrame = null);
}
