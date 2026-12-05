using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Opportunities;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Publication;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Api.Services.Motion;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Transcripts;
using Microsoft.AspNetCore.Http.Features;
using Microsoft.EntityFrameworkCore;
using System.Text;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.UseUrls(builder.Configuration["Urls"] ?? "http://127.0.0.1:5187");
var maxUploadBytes = builder.Configuration.GetValue<long?>("Storage:MaxUploadBytes") ?? 10L * 1024 * 1024 * 1024;
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = maxUploadBytes);
builder.Services.Configure<FormOptions>(options => options.MultipartBodyLengthLimit = maxUploadBytes);
var dataRoot = Path.GetFullPath(Path.Combine(builder.Environment.ContentRootPath, builder.Configuration["Storage:DataRoot"] ?? "../../../data"));
Directory.CreateDirectory(dataRoot);

builder.Services.Configure<StorageOptions>(builder.Configuration.GetSection("Storage"));
builder.Services.Configure<DiscoveryOptions>(builder.Configuration.GetSection("Discovery"));
builder.Services.AddSingleton(new AppPaths(dataRoot));
builder.Services.AddDbContextFactory<AppDbContext>(o => o.UseSqlite($"Data Source={Path.Combine(dataRoot, "database", "clipforge.db")}"));
builder.Services.AddSingleton<ProcessRunner>();
builder.Services.AddSingleton<IExternalProcessRunner>(sp => sp.GetRequiredService<ProcessRunner>());
builder.Services.AddSingleton<MediaService>();
builder.Services.AddSingleton<TranscriptionAudioCache>();
builder.Services.AddSingleton<RenderValidationService>();
builder.Services.AddSingleton<TranscriptService>();
builder.Services.AddSingleton<TranscriptRevisionService>();
builder.Services.AddSingleton<YoutubeDownloadService>();
builder.Services.AddSingleton<DownloadedVideoStorage>();
builder.Services.AddSingleton<DownloadProgressStore>();
builder.Services.AddSingleton<DownloadCoordinator>();
builder.Services.AddSingleton<DownloadImportCoordinator>();
builder.Services.AddHttpClient("youtube-feed", client => client.Timeout = TimeSpan.FromSeconds(30));
builder.Services.AddSingleton<ITranscriptSnapshotReader, TranscriptSnapshotReader>();
builder.Services.AddSingleton<ICandidateParserValidator, CandidateParserValidator>();
builder.Services.AddSingleton<IBoundaryRefiner, BoundaryRefiner>();
builder.Services.AddSingleton<ICandidateDeduplicator, CandidateDeduplicator>();
builder.Services.AddSingleton<AnalysisExchangeService>();
builder.Services.AddSingleton<CandidateReviewService>();
builder.Services.AddSingleton<EditorialQualityService>();
builder.Services.AddSingleton<EditRevisionService>();
builder.Services.AddSingleton<ClipProductionService>();
builder.Services.AddSingleton<WaveformService>();
builder.Services.AddSingleton<PerformanceImportService>();
builder.Services.AddSingleton<SandboxPerformanceProviderService>();
builder.Services.AddSingleton<EditorialPreparationService>();
builder.Services.AddSingleton<ProjectDeletionService>();
builder.Services.AddSingleton<ProductionArtifactStore>();
builder.Services.AddSingleton<ProductionProjectService>();
builder.Services.AddOpportunities(builder.Configuration);
builder.Services.AddSingleton<VideoPlanService>();
builder.Services.AddSingleton<ResearchDossierService>();
builder.Services.AddSingleton<EnglishScriptService>();
builder.Services.AddSingleton<INarrationWorker, NarrationWorker>();
builder.Services.AddSingleton<NarrationService>();
builder.Services.AddVisualAssets(builder.Configuration);
builder.Services.AddSingleton<INarrativeRenderer, NarrativeRenderer>();
builder.Services.AddSingleton<TimelineService>();
builder.Services.AddSingleton<IApprovedTimelineOutput>(services => services.GetRequiredService<TimelineService>());
builder.Services.AddProductionPublication();
builder.Services.AddVerticalAds(builder.Configuration);
builder.Services.AddMotion();
builder.Services.AddSingleton<IChannelDiscoverySource, YoutubeChannelDiscoveryService>();
builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddSingleton<ChannelDiscoveryManager>();
builder.Services.AddSingleton<JobQueue>();
builder.Services.AddHostedService(sp => sp.GetRequiredService<JobQueue>());
builder.Services.AddHostedService<ChannelMonitorService>();
builder.Services.AddProblemDetails();
builder.Services.AddOpenApi();
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p
    .SetIsOriginAllowed(origin => Uri.TryCreate(origin, UriKind.Absolute, out var uri) &&
        (uri.Host == "localhost" || uri.Host == "127.0.0.1"))
    .AllowAnyHeader().AllowAnyMethod()));

var app = builder.Build();
app.UseExceptionHandler();
app.UseCors();
if (app.Environment.IsDevelopment()) app.MapOpenApi();

await using (var scope = app.Services.CreateAsyncScope())
{
    var db = await scope.ServiceProvider.GetRequiredService<IDbContextFactory<AppDbContext>>().CreateDbContextAsync();
    Directory.CreateDirectory(Path.GetDirectoryName(db.Database.GetDbConnection().DataSource)!);
    await db.Database.MigrateAsync();
    await scope.ServiceProvider.GetRequiredService<TranscriptRevisionService>().BackfillExistingAsync(default);
}

app.MapGet("/api/health", () => Results.Ok(new { status = "ok" }));
app.MapProductionEndpoints();
app.MapOpportunityEndpoints();
app.MapVideoPlanEndpoints();
app.MapResearchDossierEndpoints();
app.MapEnglishScriptEndpoints();
app.MapNarrationEndpoints();
app.MapVisualAssetEndpoints();
app.MapTimelineEndpoints();
app.MapProductionPublication();
app.MapVerticalAdEndpoints();
app.MapMotion();

app.MapGet("/api/projects/{id:guid}/analysis-package", async (
    Guid id, AnalysisExchangeService exchange, CancellationToken ct) =>
{
    try
    {
        var package = await exchange.ExportPackageAsync(id, ct);
        return Results.File(package.Content, "application/json; charset=utf-8", package.FileName);
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (Exception ex) when (ex is InvalidOperationException or TranscriptValidationException)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/api/projects/{id:guid}/candidate-imports", async (
    Guid id, HttpRequest request, AnalysisExchangeService exchange, CancellationToken ct) =>
{
    if (request.ContentType is null || !request.ContentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase))
        return Results.BadRequest(new { error = "Envie o arquivo de candidatos como application/json." });
    if (request.ContentLength > AnalysisExchangeContract.MaximumImportCharacters * 4L)
        return Results.BadRequest(new { error = "O arquivo de candidatos excede o limite permitido." });

    using var reader = new StreamReader(request.Body, Encoding.UTF8, true, leaveOpen: true);
    var json = await reader.ReadToEndAsync(ct);
    try
    {
        var result = await exchange.ImportCandidatesAsync(id, json, ct);
        var body = new
        {
            analysis = AnalysisRunDto.From(result.Run),
            errors = result.Errors,
            alreadyImported = result.AlreadyImported
        };
        return result.AlreadyImported
            ? Results.Ok(body)
            : Results.Created($"/api/analyses/{result.Run.Id}", body);
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (CandidateImportRejectedException ex)
    {
        return Results.UnprocessableEntity(new { error = ex.Message, errors = ex.Errors });
    }
    catch (Exception ex) when (ex is InvalidOperationException or TranscriptValidationException)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapGet("/api/projects/{id:guid}/analyses", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var runs = await db.AnalysisRuns.AsNoTracking().AsSplitQuery().Where(run => run.ProjectId == id)
        .Include(run => run.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
        .Include(run => run.Candidates).ToListAsync(ct);
    return Results.Ok(runs.OrderByDescending(run => run.CreatedAt).Select(AnalysisRunDto.From));
});

app.MapGet("/api/analyses/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var run = await db.AnalysisRuns.AsNoTracking().AsSplitQuery()
        .Include(item => item.Chunks).ThenInclude(chunk => chunk.InferenceAttempts)
        .Include(item => item.Candidates)
        .FirstOrDefaultAsync(item => item.Id == id, ct);
    return run is null ? Results.NotFound() : Results.Ok(AnalysisRunDto.From(run));
});

app.MapGet("/api/analyses/{id:guid}/candidates", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var run = await db.AnalysisRuns.AsNoTracking().FirstOrDefaultAsync(item => item.Id == id, ct);
    if (run is null) return Results.NotFound();
    var currentRevisionId = await db.TranscriptRevisions.Where(item => item.ProjectId == run.ProjectId && item.IsCurrent)
        .Select(item => (Guid?)item.Id).FirstOrDefaultAsync(ct);
    var candidates = await db.ClipCandidates.AsNoTracking().Where(item => item.AnalysisRunId == id).ToListAsync(ct);
    return Results.Ok(candidates.OrderBy(item => item.RankingState switch
        {
            CandidateRankingStates.Selected => 0,
            CandidateRankingStates.NotSelected => 1,
            CandidateRankingStates.Rejected => 2,
            CandidateRankingStates.Suppressed => 3,
            _ => 4
        }).ThenBy(item => item.RankingPosition ?? int.MaxValue)
        .ThenByDescending(item => item.EditorialScore).ThenBy(item => item.StartSeconds)
        .Select(item => ClipCandidateDto.From(item, currentRevisionId)));
});

app.MapPut("/api/candidates/{id:guid}/review", async (Guid id, UpdateCandidateReviewRequest input,
    CandidateReviewService reviews, ClipProductionService production, CancellationToken ct) =>
{
    try
    {
        var result = await reviews.UpdateAsync(id, input, ct);
        if (result.Candidate.ReviewState == CandidateReviewStates.Approved)
        {
            var promotion = await reviews.PromoteAsync(id,
                new PromoteCandidateRequest(input.SubtitlesEnabled, input.CaptionStyle, input.CaptionStyleOptions), ct);
            await production.ScheduleRenderAsync(promotion.Clip.Id, ct);
            result.Candidate.PromotedClipId = promotion.Clip.Id;
        }
        return Results.Ok(ClipCandidateDto.From(result.Candidate, result.CurrentRevisionId));
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or TranscriptValidationException)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/api/candidates/{id:guid}/promote", async (Guid id, PromoteCandidateRequest input,
    CandidateReviewService reviews, ClipProductionService production, CancellationToken ct) =>
{
    try
    {
        var result = await reviews.PromoteAsync(id, input, ct);
        await production.ScheduleRenderAsync(result.Clip.Id, ct);
        return result.AlreadyPromoted
            ? Results.Ok(ClipDto.From(result.Clip))
            : Results.Created($"/api/clips/{result.Clip.Id}", ClipDto.From(result.Clip));
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPost("/api/candidates/{id:guid}/quality-evaluations", async (
    Guid id,
    SubmitEditorialQualityEvaluationRequest input,
    EditorialQualityService quality,
    CancellationToken ct) =>
{
    try
    {
        var evaluation = await quality.SubmitAsync(id, input, ct);
        return Results.Created($"/api/candidates/{id}/quality-evaluations/{evaluation.Id}",
            EditorialQualityEvaluationDto.From(evaluation));
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapGet("/api/candidates/{id:guid}/quality-evaluations", async (
    Guid id,
    EditorialQualityService quality,
    CancellationToken ct) =>
{
    try { return Results.Ok(await quality.GetCandidateHistoryAsync(id, ct)); }
    catch (KeyNotFoundException) { return Results.NotFound(); }
});

app.MapGet("/api/editorial-quality/cohorts", async (EditorialQualityService quality, CancellationToken ct) =>
    Results.Ok(await quality.ListCohortsAsync(ct)));

app.MapGet("/api/editorial-quality/cohorts/{cohort}", async (
    string cohort,
    EditorialQualityService quality,
    CancellationToken ct) =>
{
    try { return Results.Ok(await quality.BuildReportAsync(cohort, ct)); }
    catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapGet("/api/clips/{id:guid}/edit", async (Guid id, EditRevisionService edits, CancellationToken ct) =>
{
    try { return Results.Ok(await edits.GetCurrentAsync(id, ct)); }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (InvalidOperationException ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapGet("/api/clips/{id:guid}/edit-revisions", async (Guid id, EditRevisionService edits, CancellationToken ct) =>
{
    try { return Results.Ok(await edits.GetHistoryAsync(id, ct)); }
    catch (KeyNotFoundException) { return Results.NotFound(); }
});

app.MapPost("/api/clips/{id:guid}/edit-revisions", async (
    Guid id,
    CreateEditRevisionRequest input,
    EditRevisionService edits,
    ClipProductionService production,
    CancellationToken ct) =>
{
    try
    {
        var revision = await edits.CreateAsync(id, input, ct);
        await production.ScheduleRenderAsync(id, ct);
        return Results.Created($"/api/clips/{id}/edit-revisions/{revision.Id}", revision);
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapPut("/api/clips/{id:guid}/edit", async (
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

app.MapGet("/api/projects/{id:guid}/waveform", async (Guid id, WaveformService waveforms, CancellationToken ct) =>
{
    try { return Results.File(await waveforms.GetOrCreateAsync(id, ct), "image/png"); }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (InvalidOperationException ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/performance-imports", async (
    HttpRequest request,
    PerformanceImportService performance,
    CancellationToken ct) =>
{
    if (request.ContentType is null || !request.ContentType.StartsWith("application/json", StringComparison.OrdinalIgnoreCase))
        return Results.BadRequest(new { error = "Envie as métricas como application/json." });
    if (request.ContentLength > PerformanceImportContract.MaximumCharacters * 4L)
        return Results.BadRequest(new { error = "O arquivo de métricas excede o limite permitido." });
    using var reader = new StreamReader(request.Body, Encoding.UTF8, true, leaveOpen: true);
    var json = await reader.ReadToEndAsync(ct);
    try
    {
        var result = await performance.ImportAsync(json, ct);
        var body = new { batchId = result.Batch.Id, observationCount = result.Batch.Observations.Count, result.AlreadyImported };
        return result.AlreadyImported ? Results.Ok(body) : Results.Created($"/api/performance-imports/{result.Batch.Id}", body);
    }
    catch (PerformanceImportRejectedException ex)
    {
        return Results.UnprocessableEntity(new { error = ex.Message, errors = ex.Errors });
    }
});

app.MapGet("/api/clips/{id:guid}/performance", async (Guid id, PerformanceImportService performance, CancellationToken ct) =>
{
    try { return Results.Ok(await performance.GetClipHistoryAsync(id, ct)); }
    catch (KeyNotFoundException) { return Results.NotFound(); }
});

app.MapPost("/api/test-providers/sandbox/performance-imports", async (
    CreateSandboxPerformanceRequest input,
    SandboxPerformanceProviderService sandbox,
    CancellationToken ct) =>
{
    try
    {
        var result = await sandbox.GenerateAsync(input, ct);
        return result.AlreadyImported
            ? Results.Ok(result)
            : Results.Created($"/api/performance-imports/{result.BatchId}", result);
    }
    catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
    catch (PerformanceImportRejectedException ex)
    {
        return Results.UnprocessableEntity(new { error = ex.Message, errors = ex.Errors });
    }
});

app.MapGet("/api/editorial-preparation/proposals", async (EditorialPreparationService preparation, CancellationToken ct) =>
    Results.Ok(await preparation.ProposeAsync(ct)));

app.MapPost("/api/editorial-preparation/batches", async (
    PrepareEditorialBatchRequest input,
    EditorialPreparationService preparation,
    HttpResponse response,
    CancellationToken ct) =>
{
    try
    {
        var batch = await preparation.PrepareAsync(input, ct);
        response.Headers["X-ClipForge-Preparation-Milliseconds"] = batch.PreparationMilliseconds.ToString();
        return Results.File(batch.Content, "application/zip", batch.FileName);
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or TranscriptValidationException)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.MapGet("/api/downloads/dependencies", async (YoutubeDownloadService youtube, CancellationToken ct) =>
    Results.Ok(await youtube.CheckDependenciesAsync(ct)));

app.MapPost("/api/downloads/metadata", async (YoutubeMetadataRequest input, YoutubeDownloadService youtube, CancellationToken ct) =>
{
    try { return Results.Ok(await youtube.GetMetadataAsync(input.Url, ct)); }
    catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/downloads", async (YoutubeDownloadRequest input, DownloadImportCoordinator imports, CancellationToken ct) =>
{
    if (!input.AuthorizationConfirmed) return Results.BadRequest(new { error = "Confirme que possui autorização para usar o conteúdo." });
    try
    {
        var result = await imports.CreateAsync(input.Url, input.Quality, input.AuthorizationType, input.AuthorizationNotes, null, ct);
        return result.AlreadyImported
            ? Results.Conflict(new { error = "Este vídeo já foi importado.", projectId = result.Job.ProjectId })
            : Results.Accepted($"/api/jobs/{result.Job.Id}", JobDto.From(result.Job));
    }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/discovery/preview", async (ChannelPreviewRequest input, IChannelDiscoverySource discovery, CancellationToken ct) =>
{
    try { return Results.Ok(await discovery.PreviewAsync(input.Url, input.IncludeShorts, input.Limit, ct)); }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapGet("/api/monitoring/channels", async (IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    return Results.Ok((await db.MonitoredChannels.AsNoTracking().Include(c => c.Creator).OrderBy(c => c.Name).ToListAsync(ct)).Select(MonitoredChannelDto.From));
});

app.MapPost("/api/monitoring/channels", async (CreateMonitoredChannelRequest input, IChannelDiscoverySource discovery,
    IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    if (input.PollIntervalMinutes is < 30 or > 60) return Results.BadRequest(new { error = "O intervalo deve ficar entre 30 e 60 minutos." });
    if (input.MinimumDurationSeconds < 0) return Results.BadRequest(new { error = "A duração mínima não pode ser negativa." });
    try
    {
        var preview = await discovery.PreviewAsync(input.Url, input.IncludeShorts, 30, ct);
        await using var db = await factory.CreateDbContextAsync(ct);
        if (await db.MonitoredChannels.AnyAsync(c => c.Provider == preview.Provider && c.ExternalChannelId == preview.ExternalChannelId, ct))
            return Results.Conflict(new { error = "Este canal já está sendo monitorado." });
        var creatorName = string.IsNullOrWhiteSpace(input.CreatorName) ? preview.Name : input.CreatorName.Trim();
        var creator = await db.Creators.FirstOrDefaultAsync(c => c.Name == creatorName, ct) ?? new Creator { Id = Guid.NewGuid(), Name = creatorName };
        var channel = new MonitoredChannel
        {
            Id = Guid.NewGuid(),
            Creator = creator,
            Provider = preview.Provider,
            ExternalChannelId = preview.ExternalChannelId,
            CanonicalUrl = preview.CanonicalUrl,
            Name = preview.Name,
            IncludeShorts = input.IncludeShorts,
            PollIntervalMinutes = input.PollIntervalMinutes,
            MinimumDurationSeconds = input.MinimumDurationSeconds,
            NextPollAt = DateTimeOffset.UtcNow.AddMinutes(input.PollIntervalMinutes),
            LastAttemptAt = DateTimeOffset.UtcNow,
            LastSuccessAt = DateTimeOffset.UtcNow,
            LastReconciledAt = DateTimeOffset.UtcNow
        };
        db.MonitoredChannels.Add(channel);
        foreach (var candidate in preview.Items)
        {
            var media = new DiscoveredMedia { Id = Guid.NewGuid(), MonitoredChannel = channel, Provider = preview.Provider, ExternalMediaId = candidate.ExternalMediaId };
            ChannelDiscoveryManager.ApplyCandidate(media, candidate, channel, DateTimeOffset.UtcNow);
            db.DiscoveredMedia.Add(media);
        }
        db.DiscoveryPolls.Add(new DiscoveryPoll { Id = Guid.NewGuid(), MonitoredChannel = channel, Source = "yt-dlp", Status = "completed", ItemsFound = preview.Items.Count, ItemsAdded = preview.Items.Count, CompletedAt = DateTimeOffset.UtcNow });
        await db.SaveChangesAsync(ct);
        return Results.Created($"/api/monitoring/channels/{channel.Id}", MonitoredChannelDto.From(channel));
    }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPut("/api/monitoring/channels/{id:guid}", async (Guid id, UpdateMonitoredChannelRequest input, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    if (input.PollIntervalMinutes is < 30 or > 60) return Results.BadRequest(new { error = "O intervalo deve ficar entre 30 e 60 minutos." });
    if (input.MinimumDurationSeconds < 0) return Results.BadRequest(new { error = "A duração mínima não pode ser negativa." });
    await using var db = await factory.CreateDbContextAsync(ct);
    var channel = await db.MonitoredChannels.Include(c => c.Creator).FirstOrDefaultAsync(c => c.Id == id, ct);
    if (channel is null) return Results.NotFound();
    channel.IsActive = input.IsActive; channel.IncludeShorts = input.IncludeShorts; channel.PollIntervalMinutes = input.PollIntervalMinutes;
    channel.MinimumDurationSeconds = input.MinimumDurationSeconds;
    if (channel.IsActive && channel.NextPollAt < DateTimeOffset.UtcNow) channel.NextPollAt = DateTimeOffset.UtcNow;
    await db.SaveChangesAsync(ct);
    return Results.Ok(MonitoredChannelDto.From(channel));
});

app.MapPost("/api/monitoring/channels/{id:guid}/poll", async (Guid id, ChannelDiscoveryManager manager, CancellationToken ct) =>
{
    try { var poll = await manager.PollAsync(id, true, ct); return Results.Ok(new { poll.Id, poll.Status, poll.ItemsFound, poll.ItemsAdded, poll.ItemsUpdated, poll.CompletedAt }); }
    catch (InvalidOperationException ex) { return Results.Conflict(new { error = ex.Message }); }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapGet("/api/discoveries", async (string? state, string? type, Guid? channelId, double? minimumDuration,
    IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var query = db.DiscoveredMedia.AsNoTracking().Include(m => m.MonitoredChannel).Include(m => m.LastJob).AsQueryable();
    if (!string.IsNullOrWhiteSpace(state)) query = query.Where(m => m.EditorialState == state);
    if (!string.IsNullOrWhiteSpace(type)) query = query.Where(m => m.MediaType == type);
    if (channelId is not null) query = query.Where(m => m.MonitoredChannelId == channelId);
    if (minimumDuration is not null) query = query.Where(m => m.DurationSeconds == null || m.DurationSeconds >= minimumDuration);
    var media = await query.OrderByDescending(m => m.Priority).Take(500).ToListAsync(ct);
    return Results.Ok(DiscoveryOrdering.Order(media).Select(DiscoveredMediaDto.From));
});

app.MapPut("/api/discoveries/{id:guid}/decision", async (Guid id, DecideDiscoveryRequest input, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    if (input.State is not (DiscoveryStates.Discovered or DiscoveryStates.Ignored)) return Results.BadRequest(new { error = "Estado editorial inválido." });
    await using var db = await factory.CreateDbContextAsync(ct);
    var media = await db.DiscoveredMedia.Include(m => m.MonitoredChannel).Include(m => m.LastJob).FirstOrDefaultAsync(m => m.Id == id, ct);
    if (media is null) return Results.NotFound();
    media.EditorialState = input.State; media.DecidedAt = input.State == DiscoveryStates.Discovered ? null : DateTimeOffset.UtcNow;
    await db.SaveChangesAsync(ct);
    return Results.Ok(DiscoveredMediaDto.From(media));
});

app.MapPost("/api/discoveries/{id:guid}/approve", async (Guid id, ApproveDiscoveryRequest input, IDbContextFactory<AppDbContext> factory,
    DownloadImportCoordinator imports, CancellationToken ct) =>
{
    if (!input.AuthorizationConfirmed) return Results.BadRequest(new { error = "Confirme que possui autorização para baixar e usar este conteúdo." });
    await using var db = await factory.CreateDbContextAsync(ct);
    var media = await db.DiscoveredMedia.AsNoTracking().FirstOrDefaultAsync(m => m.Id == id, ct);
    if (media is null) return Results.NotFound();
    if (media.LiveStatus == "is_upcoming")
        return Results.BadRequest(new { error = "A live ainda não começou. Tente novamente quando ela estiver ao vivo." });
    try
    {
        var result = await imports.CreateAsync(media.Url, input.Quality, input.AuthorizationType, input.AuthorizationNotes, id, ct);
        return result.AlreadyImported ? Results.Ok(JobDto.From(result.Job))
            : Results.Accepted($"/api/jobs/{result.Job.Id}", JobDto.From(result.Job));
    }
    catch (Exception ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/projects", async (HttpRequest request, AppPaths paths, MediaService media,
    IDbContextFactory<AppDbContext> factory, IConfiguration config, CancellationToken ct) =>
{
    if (!request.HasFormContentType) return Results.BadRequest(new { error = "Envie o vídeo como multipart/form-data." });
    var form = await request.ReadFormAsync(ct);
    var file = form.Files.GetFile("file");
    if (file is null || file.Length == 0) return Results.BadRequest(new { error = "Selecione um vídeo." });
    if (!bool.TryParse(form["authorizationConfirmed"], out var authorized) || !authorized)
        return Results.BadRequest(new { error = "Confirme que possui autorização para usar o conteúdo." });

    var extension = Path.GetExtension(file.FileName).ToLowerInvariant();
    if (!ProjectValidation.AllowedExtensions.Contains(extension))
        return Results.BadRequest(new { error = "Formato inválido. Use MP4, MOV ou MKV." });
    var maxBytes = config.GetValue<long?>("Storage:MaxUploadBytes") ?? 10L * 1024 * 1024 * 1024;
    if (file.Length > maxBytes) return Results.BadRequest(new { error = "O arquivo excede o limite configurado." });

    var id = Guid.NewGuid();
    var folder = paths.Project(id);
    Directory.CreateDirectory(folder);
    var sourcePath = Path.Combine(folder, "source" + extension);
    try
    {
        await using (var stream = new FileStream(sourcePath, FileMode.CreateNew, FileAccess.Write, FileShare.None, 1024 * 1024, true))
            await file.CopyToAsync(stream, ct);
        var probe = await media.ProbeAsync(sourcePath, ct);
        if (!probe.HasVideo) throw new InvalidOperationException("O arquivo não contém uma trilha de vídeo válida.");

        var projectName = string.IsNullOrWhiteSpace(form["name"]) ? Path.GetFileNameWithoutExtension(file.FileName) : form["name"].ToString().Trim();
        if (AppPaths.IsReservedProjectClipsName(projectName))
            throw new InvalidOperationException("'Originais' é reservado para vídeos-fonte; escolha outro nome para o projeto.");
        var project = new Project
        {
            Id = id,
            Name = projectName,
            OriginalFileName = Path.GetFileName(file.FileName),
            SourcePath = sourcePath,
            DurationSeconds = probe.DurationSeconds,
            Width = probe.Width,
            Height = probe.Height,
            Fps = probe.Fps,
            VideoCodec = probe.VideoCodec,
            AudioCodec = probe.AudioCodec,
            HasAudio = probe.HasAudio,
            FileSizeBytes = file.Length,
            OriginalCreator = form["originalCreator"].ToString().Trim(),
            SourceReference = form["sourceReference"].ToString().Trim(),
            AuthorizationType = form["authorizationType"].ToString().Trim(),
            AuthorizationNotes = form["authorizationNotes"].ToString().Trim()
        };
        await using var db = await factory.CreateDbContextAsync(ct);
        db.Projects.Add(project); await db.SaveChangesAsync(ct);
        return Results.Created($"/api/projects/{id}", ProjectDto.From(project));
    }
    catch (Exception ex)
    {
        if (File.Exists(sourcePath)) File.Delete(sourcePath);
        return Results.BadRequest(new { error = ex.Message });
    }
}).DisableAntiforgery();

app.MapGet("/api/projects", async (IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var incompleteDownloads = db.Jobs.Where(j => j.Kind == JobKinds.Download && j.Status != JobStatus.Completed && j.ProjectId != null).Select(j => j.ProjectId!.Value);
    return Results.Ok((await db.Projects.AsNoTracking().Include(p => p.Clips).Where(p => !incompleteDownloads.Contains(p.Id)).ToListAsync(ct)).OrderByDescending(p => p.CreatedAt).Select(ProjectDto.From));
});

app.MapGet("/api/projects/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var project = await db.Projects.AsNoTracking().Include(p => p.Clips).FirstOrDefaultAsync(p => p.Id == id, ct);
    return project is null ? Results.NotFound() : Results.Ok(ProjectDetailsDto.From(project));
});

app.MapDelete("/api/projects/{id:guid}", async (Guid id, ProjectDeletionService projects, CancellationToken ct) =>
{
    try { return Results.Ok(await projects.DeleteAsync(id, ct)); }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (InvalidOperationException exception) { return Results.Conflict(new { error = exception.Message }); }
});

app.MapGet("/api/projects/{id:guid}/video", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var path = await db.Projects.Where(p => p.Id == id).Select(p => p.SourcePath).FirstOrDefaultAsync(ct);
    return path is null || !File.Exists(path) ? Results.NotFound() : Results.File(path, VideoContentType(path), enableRangeProcessing: true);
});

app.MapPost("/api/projects/{id:guid}/transcribe", async (Guid id, IDbContextFactory<AppDbContext> factory, JobQueue queue, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var project = await db.Projects.FindAsync([id], ct);
    if (project is null) return Results.NotFound();
    if (!project.HasAudio) return Results.BadRequest(new { error = "Este vídeo não possui áudio." });
    var active = await db.Jobs.FirstOrDefaultAsync(j => j.ProjectId == id && j.Kind == JobKinds.Transcribe && (j.Status == JobStatus.Queued || j.Status == JobStatus.Running), ct);
    if (active is not null) return Results.Accepted($"/api/jobs/{active.Id}", JobDto.From(active));
    var job = Job.Create(JobKinds.Transcribe, projectId: id); db.Jobs.Add(job); await db.SaveChangesAsync(ct); queue.Enqueue(job.Id);
    return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
});

app.MapGet("/api/projects/{id:guid}/transcript", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var project = await db.Projects.AsNoTracking().FirstOrDefaultAsync(p => p.Id == id, ct);
    if (project?.TranscriptJsonPath is null || !File.Exists(project.TranscriptJsonPath)) return Results.NotFound();
    return Results.File(project.TranscriptJsonPath, "application/json");
});

app.MapGet("/api/projects/{id:guid}/jobs/active", async (Guid id, IDbContextFactory<AppDbContext> factory,
    DownloadProgressStore progress, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var jobs = await db.Jobs.AsNoTracking()
        .Where(item => item.ProjectId == id && (item.Status == JobStatus.Queued || item.Status == JobStatus.Running))
        .ToListAsync(ct);
    var job = jobs.MaxBy(item => item.CreatedAt);
    JobDto? result = job is null ? null : JobDto.From(job, progress.Get(job.Id));
    return Results.Ok(new { job = result });
});

app.MapPost("/api/projects/{id:guid}/clips", async (Guid id, CreateClipRequest input, ClipProductionService production, CancellationToken ct) =>
{
    try
    {
        var result = (await production.CreateAsync(id, [input], ct))[0];
        return Results.Created($"/api/clips/{result.Clip.Id}", ClipDto.From(result.Clip));
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
    catch (ArgumentException ex) { return Results.BadRequest(new { error = ex.Message }); }
});

app.MapPost("/api/projects/{id:guid}/clips/batch", async (Guid id, CreateClipBatchRequest input, ClipProductionService production, CancellationToken ct) =>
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

app.MapGet("/api/projects/{id:guid}/clips", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    return Results.Ok((await db.Clips.AsNoTracking().Where(c => c.ProjectId == id).ToListAsync(ct)).OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
});

app.MapPost("/api/clips/{id:guid}/render", async (Guid id, ClipProductionService production, CancellationToken ct) =>
{
    try
    {
        var job = await production.ScheduleRenderAsync(id, ct);
        return Results.Accepted($"/api/jobs/{job.Id}", JobDto.From(job));
    }
    catch (KeyNotFoundException) { return Results.NotFound(); }
});

app.MapGet("/api/clips/{id:guid}/download", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var clip = await db.Clips.AsNoTracking().FirstOrDefaultAsync(c => c.Id == id, ct);
    return clip?.OutputPath is null || !File.Exists(clip.OutputPath) ? Results.NotFound() : Results.File(clip.OutputPath, "video/mp4", $"{SanitizeFileName(clip.Title)}.mp4", enableRangeProcessing: true);
});

app.MapGet("/api/clips/{id:guid}/preview", async (Guid id, IDbContextFactory<AppDbContext> factory, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct);
    var path = await db.Clips.Where(c => c.Id == id).Select(c => c.OutputPath).FirstOrDefaultAsync(ct);
    return path is null || !File.Exists(path) ? Results.NotFound() : Results.File(path, "video/mp4", enableRangeProcessing: true);
});

app.MapGet("/api/jobs/{id:guid}", async (Guid id, IDbContextFactory<AppDbContext> factory, DownloadProgressStore progress, CancellationToken ct) =>
{
    await using var db = await factory.CreateDbContextAsync(ct); var job = await db.Jobs.AsNoTracking().FirstOrDefaultAsync(j => j.Id == id, ct);
    return job is null ? Results.NotFound() : Results.Ok(JobDto.From(job, progress.Get(job.Id)));
});

app.MapPost("/api/jobs/{id:guid}/cancel", async (Guid id, JobQueue queue, DownloadProgressStore progress, CancellationToken ct) =>
{
    var job = await queue.CancelAsync(id, ct);
    return job is null ? Results.NotFound() : Results.Accepted($"/api/jobs/{id}", JobDto.From(job, progress.Get(id)));
});

app.Run();

static string SanitizeFileName(string value) => string.Concat(value.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c));
static string VideoContentType(string path) => Path.GetExtension(path).ToLowerInvariant() switch { ".mov" => "video/quicktime", ".mkv" => "video/x-matroska", _ => "video/mp4" };
public partial class Program { }
