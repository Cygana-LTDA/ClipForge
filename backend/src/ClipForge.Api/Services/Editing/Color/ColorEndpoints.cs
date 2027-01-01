using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Color;
using Microsoft.AspNetCore.Mvc;
using static ClipForge.Api.Services.Editing.SequenceEndpoints;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>The colour of a sequence and what the computer keeps for every project: imported tables and saved styles (docs/index.html#api-cor).</summary>
internal static class ColorEndpoints
{
    private const int GradeBytes = 196_608;

    /// <param name="sequence">The group of a project. Its own limit of size is added after these routes, and theirs is what counts.</param>
    internal static void Map(WebApplication app, RouteGroupBuilder sequence)
    {
        sequence.MapGet("/revisions/{revisionId:guid}/segments/{segmentId:guid}/color/frame",
            (Guid projectId, Guid revisionId, Guid segmentId, long frame, bool? final, SequenceService service, SequenceColorService colors, CancellationToken ct) => RunResultAsync(async () =>
            {
                var document = (await service.GetRevisionAsync(projectId, revisionId, ct)).Document;
                return Results.File(final == true ? await colors.FinalColorFrameAsync(document, segmentId, frame, null, ct)
                    : await colors.ColorFrameAsync(document, segmentId, frame, null, null, ct), "image/png");
            }))
            .WithSummary("Devolve um quadro do original de um trecho sem o ajuste de cor. Com final=true, o quadro como fica no vídeo pronto.");
        sequence.MapPost("/revisions/{revisionId:guid}/segments/{segmentId:guid}/color/frame", (Guid projectId, Guid revisionId, Guid segmentId, long frame, long? clock,
            bool? final, JsonElement grade, SequenceService service, SequenceColorService colors, CancellationToken ct) => RunResultAsync(async () =>
            {
                if (final == true && clock is not null) throw new ArgumentException("clock: com final=true, o relógio é o do trecho naquele quadro. Tire clock.");
                var document = (await service.GetRevisionAsync(projectId, revisionId, ct)).Document;
                var chosen = SequenceColorPreview.ReadBoth(grade);
                return Results.File(final == true ? await colors.FinalColorFrameAsync(document, segmentId, frame, chosen, ct)
                    : await colors.ColorFrameAsync(document, segmentId, frame, chosen.Segment, clock, ct, chosen.Sequence), "image/png");
            }))
            .WithSummary("Desenha um quadro de um trecho com um ajuste de cor ainda não gravado.")
            // Two grades, each as large as one may be.
            .WithMetadata(new RequestSizeLimitAttribute(2 * GradeBytes));
        sequence.MapPost("/revisions/{revisionId:guid}/segments/{segmentId:guid}/color/mask", (Guid projectId, Guid revisionId, Guid segmentId, long frame, string layer, long? clock,
            JsonElement grade, SequenceService service, SequenceColorService colors, CancellationToken ct) => RunResultAsync(async () =>
                Results.File(await colors.MaskFrameAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, segmentId, frame,
                    SequenceColorPreview.Read(grade), layer, clock, ct), "image/png")))
            .WithSummary("Desenha em preto e branco onde uma camada de cor age num quadro. Não grava.")
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        MapSequenceColor(sequence);
        MapColorProposals(sequence);
        app.MapColorLibrary();
        sequence.MapPost("/color/white", (Guid projectId, JsonElement input, SequenceColorService colors, CancellationToken ct) => RunAsync(() => colors.ColorWhiteAsync(projectId, input, ct)))
            .WithSummary("Calcula temperatura e matiz que deixam cinza um ponto da imagem, para o conta-gotas do branco. Não grava.")
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
    }

    private static void MapSequenceColor(RouteGroupBuilder sequence)
    {
        var color = sequence.MapGroup("/color");
        color.MapGet("/source", (Guid projectId, SequenceColorService service, CancellationToken ct) => RunAsync(() => service.ColorSourceAsync(projectId, ct)))
            .WithSummary("Diz o que o arquivo original informa da cor e sugere a conversão quando parece HDR ou Log.");
        color.MapPost("/notices", (Guid projectId, JsonElement grade, int? size, SequenceColorService service, CancellationToken ct) =>
            RunAsync(() => service.ColorNoticesAsync(projectId, SequenceColorPreview.Read(grade), size, ct)))
            .WithSummary("Diz o que um ajuste de cor perde ao virar .cube, se a conversão combina com a gravação e o que ele custa no vídeo.").WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/table", (Guid projectId, JsonElement grade, long? frame, bool? draft, HttpResponse response, SequenceColorService service, CancellationToken ct) => RunResultAsync(async () =>
            {
                var read = SequenceColorPreview.Read(grade);
                var (sizes, values) = await service.ColorTablesAsync(projectId, read, frame ?? 0, ct, draft == true);
                if (SequenceEffects.Missing(read) is { Length: > 0 } missing) response.Headers[SequenceEffects.MissingHeader] = missing;
                response.Headers[SequenceColorPreview.TableSizeHeader] = string.Join(',', sizes.Select(size => size.ToString(CultureInfo.InvariantCulture)));
                if (await service.ColorStepsAsync(read, ct) is { } steps) response.Headers[ColorSteps.Header] = JsonSerializer.Serialize(steps, SequenceReviewJson.Options);
                return Results.Bytes(values, "application/octet-stream");
            }))
            .WithSummary("Calcula as tabelas de cor que a tela usa para mostrar um ajuste ao vivo. Devolve bytes, não um .cube.").WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/range", (Guid projectId, JsonElement input, SequenceColorService service, CancellationToken ct) => RunAsync(() => service.ColorRangeAsync(projectId, input, ct)))
            .WithSummary("Calcula a faixa de cor de um ponto da imagem, para o conta-gotas da máscara. Não grava.")
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/skin-mask", (SkinMaskRequest skin) => RunAsync(() => Task.FromResult(skin.Mask())))
            .WithSummary("Monta a máscara de pele a partir do tom medido. Não grava.").WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/cube", (JsonElement grade, long? frame, int? size, bool? licenseConfirmed, SequenceColorService service, CancellationToken ct) =>
            RunResultAsync(async () => Results.File(await service.ColorCubeAsync(SequenceColorPreview.Read(grade), frame ?? 0, size, licenseConfirmed == true, ct),
                "application/octet-stream", "cor.cube")))
            .WithSummary("Exporta um ajuste de cor como arquivo .cube, para outros programas.").WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
    }

    private static void MapColorLibrary(this WebApplication app)
    {
        var luts = app.MapGroup("/api/color/luts");
        luts.MapGet("", (bool? retired, ColorLuts service, CancellationToken ct) => RunAsync(() => service.ListAsync(retired == true, ct)))
            .WithSummary("Lista as tabelas de cor (LUT) importadas neste computador, para qualquer projeto.");
        luts.MapPost("", (HttpRequest request, ColorLuts service, CancellationToken ct) => RunAsync(() => service.ImportAsync(request, ct)))
            .WithSummary("Importa uma tabela de cor .cube, com licença e autorização. O mesmo arquivo de novo só corrige os dados.")
            .WithMetadata(new RequestSizeLimitAttribute(CubeLut.MaxBytes + 64 * 1024));
        luts.MapGet("/{sha256}", (string sha256, ColorLuts service, CancellationToken ct) => RunAsync(() => service.GetAsync(sha256, ct)))
            .WithSummary("Lê os dados de uma tabela de cor: origem, licença, tamanho e avisos. Não devolve o arquivo.");
        luts.MapDelete("/{sha256}", (string sha256, ColorLuts service, CancellationToken ct) => RunAsync(() => service.RetireAsync(sha256, ct)))
            .WithSummary("Tira uma tabela de cor da lista. O arquivo continua, porque um vídeo salvo pode usar.");
        var styles = app.MapGroup("/api/color/styles");
        styles.MapGet("", (bool? retired, ColorStyles service, CancellationToken ct) => RunAsync(() => service.ListAsync(retired == true, ct)))
            .WithSummary("Lista os estilos de cor salvos neste computador, para qualquer projeto.");
        styles.MapGet("/{id:guid}", (Guid id, ColorStyles service, CancellationToken ct) => RunAsync(() => service.GetAsync(id, ct)))
            .WithSummary("Lê um estilo de cor salvo, com as camadas dele.");
        styles.MapPut("/{id:guid}", (Guid id, JsonElement body, ColorStyles service, CancellationToken ct) => RunAsync(() => service.PutAsync(id, body, ct)))
            .WithSummary("Cria um estilo de cor com o id escolhido por quem pede, ou muda o nome e as camadas de um que existe.")
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        styles.MapDelete("/{id:guid}", (Guid id, ColorStyles service, CancellationToken ct) => RunAsync(() => service.RetireAsync(id, ct)))
            .WithSummary("Tira um estilo de cor da lista. Salvar de novo com o mesmo id traz de volta.");
    }

    /// <summary>A list may bring the unsaved grade of several segments.</summary>
    internal const int ProposalBytes = 1 << 20;

    /// <summary>Automatic colour (docs/index.html#cor-automatico): the routes measure and propose. Nothing is saved.</summary>
    private static void MapColorProposals(RouteGroupBuilder sequence)
    {
        var color = sequence.MapGroup("/revisions/{revisionId:guid}/color").WithMetadata(new RequestSizeLimitAttribute(ProposalBytes));
        color.MapPost("/auto", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceColorMeasure measure, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, await measure.ColorAutoAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorAutoRequest>(input), ct))))
            .WithSummary("Mede trechos e propõe uma correção de cor para cada um. Não grava.");
        color.MapPost("/match", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceColorMeasure measure, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, await measure.ColorMatchAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorMatchRequest>(input), ct))))
            .WithSummary("Propõe a cor que iguala trechos a um de referência, deste ou de outro projeto. Não grava.");
        color.MapPost("/skin", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceColorMeasure measure, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, [await measure.ColorSkinAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorSkinRequest>(input), ct)])))
            .WithSummary("Propõe a correção do tom de pele de um trecho. Não grava.");
    }
}
