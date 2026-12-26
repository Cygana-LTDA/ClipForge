using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Color;
using Microsoft.AspNetCore.Mvc;

namespace ClipForge.Api.Services.Editing;

/// <summary>The colour of a sequence and what the computer keeps for every project: imported tables and saved styles (docs/index.html#api-cor).</summary>
public static partial class SequenceEndpoints
{
    private const int GradeBytes = 196_608;

    private static void MapSequenceColor(RouteGroupBuilder sequence)
    {
        var color = sequence.MapGroup("/color");
        color.MapGet("/source", (Guid projectId, SequenceColorService service, CancellationToken ct) => RunAsync(() => service.ColorSourceAsync(projectId, ct)));
        color.MapPost("/notices", (Guid projectId, JsonElement grade, int? size, SequenceColorService service, CancellationToken ct) =>
            RunAsync(() => service.ColorNoticesAsync(projectId, SequenceColorPreview.Read(grade), size, ct))).WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/table", (Guid projectId, JsonElement grade, long? frame, bool? draft, HttpResponse response, SequenceColorService service, CancellationToken ct) => RunResultAsync(async () =>
            {
                var read = SequenceColorPreview.Read(grade);
                var (sizes, values) = await service.ColorTablesAsync(projectId, read, frame ?? 0, ct, draft == true);
                if (SequenceEffects.Missing(read) is { Length: > 0 } missing) response.Headers[SequenceEffects.MissingHeader] = missing;
                response.Headers[SequenceColorPreview.TableSizeHeader] = string.Join(',', sizes.Select(size => size.ToString(CultureInfo.InvariantCulture)));
                if (await service.ColorStepsAsync(read, ct) is { } steps) response.Headers[ColorSteps.Header] = JsonSerializer.Serialize(steps, SequenceReviewJson.Options);
                return Results.Bytes(values, "application/octet-stream");
            })).WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/range", (Guid projectId, JsonElement input, SequenceColorService service, CancellationToken ct) => RunAsync(() => service.ColorRangeAsync(projectId, input, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/skin-mask", (SkinMaskRequest skin) => RunAsync(() => Task.FromResult(skin.Mask()))).WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        color.MapPost("/cube", (JsonElement grade, long? frame, int? size, bool? licenseConfirmed, SequenceColorService service, CancellationToken ct) =>
            RunResultAsync(async () => Results.File(await service.ColorCubeAsync(SequenceColorPreview.Read(grade), frame ?? 0, size, licenseConfirmed == true, ct),
                "application/octet-stream", "cor.cube"))).WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
    }

    private static void MapColorLibrary(this WebApplication app)
    {
        var luts = app.MapGroup("/api/color/luts");
        luts.MapGet("", (bool? retired, ColorLuts service, CancellationToken ct) => RunAsync(() => service.ListAsync(retired == true, ct)));
        luts.MapPost("", (HttpRequest request, ColorLuts service, CancellationToken ct) => RunAsync(() => service.ImportAsync(request, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(CubeLut.MaxBytes + 64 * 1024));
        luts.MapGet("/{sha256}", (string sha256, ColorLuts service, CancellationToken ct) => RunAsync(() => service.GetAsync(sha256, ct)));
        luts.MapDelete("/{sha256}", (string sha256, ColorLuts service, CancellationToken ct) => RunAsync(() => service.RetireAsync(sha256, ct)));
        var styles = app.MapGroup("/api/color/styles");
        styles.MapGet("", (bool? retired, ColorStyles service, CancellationToken ct) => RunAsync(() => service.ListAsync(retired == true, ct)));
        styles.MapGet("/{id:guid}", (Guid id, ColorStyles service, CancellationToken ct) => RunAsync(() => service.GetAsync(id, ct)));
        styles.MapPut("/{id:guid}", (Guid id, JsonElement body, ColorStyles service, CancellationToken ct) => RunAsync(() => service.PutAsync(id, body, ct)))
            .WithMetadata(new RequestSizeLimitAttribute(GradeBytes));
        styles.MapDelete("/{id:guid}", (Guid id, ColorStyles service, CancellationToken ct) => RunAsync(() => service.RetireAsync(id, ct)));
    }

    /// <summary>A list may bring the unsaved grade of several segments.</summary>
    internal const int ProposalBytes = 1 << 20;

    /// <summary>Automatic colour (docs/index.html#cor-automatico): the routes measure and propose. Nothing is saved.</summary>
    private static void MapColorProposals(RouteGroupBuilder sequence)
    {
        var color = sequence.MapGroup("/revisions/{revisionId:guid}/color").WithMetadata(new RequestSizeLimitAttribute(ProposalBytes));
        color.MapPost("/auto", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceColorMeasure measure, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, await measure.ColorAutoAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorAutoRequest>(input), ct))));
        color.MapPost("/match", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceColorMeasure measure, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, await measure.ColorMatchAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorMatchRequest>(input), ct))));
        color.MapPost("/skin", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceColorMeasure measure, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, [await measure.ColorSkinAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorSkinRequest>(input), ct)])));
    }
}
