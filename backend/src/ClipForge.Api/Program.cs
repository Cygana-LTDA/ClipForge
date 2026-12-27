using ClipForge.Api;
using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Opportunities;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Publication;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Radar;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Api.Services.Motion;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Api.Services.Library;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Api.Services.Sources;
using ClipForge.Api.Services.VisualAssets;
using Microsoft.AspNetCore.Http.Features;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(new WebApplicationOptions { Args = args, ContentRootPath = ClipForgeServices.ContentRoot(args) });

builder.WebHost.UseUrls(builder.Configuration["Urls"] ?? "http://127.0.0.1:5187");
var maxUploadBytes = builder.Configuration.GetValue<long?>("Storage:MaxUploadBytes") ?? 10L * 1024 * 1024 * 1024;
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = maxUploadBytes);
builder.Services.Configure<FormOptions>(options => options.MultipartBodyLengthLimit = maxUploadBytes);
var dataRoot = Path.GetFullPath(Path.Combine(builder.Environment.ContentRootPath, builder.Configuration["Storage:DataRoot"] ?? "../../../data"));
Directory.CreateDirectory(dataRoot);

builder.Services.AddClipForgeServices(builder.Configuration, dataRoot);
builder.Services.AddProblemDetails();
builder.Services.AddOpenApi();
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p
    .SetIsOriginAllowed(origin => Uri.TryCreate(origin, UriKind.Absolute, out var uri) &&
        (uri.Host == "localhost" || uri.Host == "127.0.0.1"))
    // The screen is served from another port and may only read the headers named here.
    .AllowAnyHeader().AllowAnyMethod().WithExposedHeaders(SequenceColorPreview.TableSizeHeader, SequenceEffects.MissingHeader, ColorSteps.Header)));

var app = builder.Build();
app.UseExceptionHandler();
app.UseCors();
if (app.Environment.IsDevelopment()) app.MapOpenApi();

await using (var scope = app.Services.CreateAsyncScope())
{
    var db = await scope.ServiceProvider.GetRequiredService<IDbContextFactory<AppDbContext>>().CreateDbContextAsync();
    if (await DatabaseUpgrade.ApplyAsync(db, TimeProvider.System.GetUtcNow(), default) is { } backup)
        app.Logger.LogInformation("Banco migrado. Cópia verificada de antes da migração: {Backup}", backup);
    await scope.ServiceProvider.GetRequiredService<TranscriptRevisionService>().BackfillExistingAsync(default);
}

app.MapGet("/api/health", () => Results.Ok(new { status = "ok" }));
app.MapProductionEndpoints();
app.MapOpportunityEndpoints();
app.MapVideoPlanEndpoints();
app.MapResearchDossierEndpoints();
app.MapRadar();
app.MapEnglishScriptEndpoints();
app.MapNarrationEndpoints();
app.MapVisualAssetEndpoints();
app.MapTimelineEndpoints();
app.MapEditingSequences();
app.MapSources();
app.MapEditorActivity();
app.MapProductionPublication();
app.MapVerticalAdEndpoints();
app.MapMotion();
app.MapAnimation();
app.MapLibrary();
app.MapDownloadBatchEndpoints();
app.MapAnalysisEndpoints();
app.MapEditorialEndpoints();
app.MapClipEndpoints();
app.MapDownloadEndpoints();
app.MapProjectEndpoints();
app.MapJobEndpoints();

app.Run();

public partial class Program { }
