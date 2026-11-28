using System.Net;
using System.Text.Json.Serialization;
using ClipForge.Api.Services;
using ClipForge.VerticalPilot;

var builder = WebApplication.CreateBuilder(args);
var workspace = builder.Configuration["workspace"]
    ?? throw new InvalidOperationException("Informe --workspace apontando para a pasta de fixtures do piloto.");
var port = builder.Configuration.GetValue("port", 5297);
builder.WebHost.ConfigureKestrel(options =>
{
    options.Listen(IPAddress.Loopback, port);
    options.Limits.MaxRequestBodySize = 16 * 1024;
});
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow;
    options.SerializerOptions.NumberHandling = JsonNumberHandling.Strict;
    options.SerializerOptions.AllowDuplicateProperties = false;
});
builder.Services.AddSingleton<IExternalProcessRunner, ProcessRunner>();
builder.Services.AddSingleton(await PilotWorkspace.OpenAsync(workspace));
builder.Services.AddSingleton<PilotRenderer>();

var app = builder.Build();
const string prefix = "/api/vertical-pilot";
var pilot = app.MapGroup(prefix);
pilot.MapGet("/fixture", (PilotWorkspace store) => Results.Ok(store.Fixture));
pilot.MapPost("/revisions", (EditRequest request, PilotWorkspace store, CancellationToken ct) =>
    Apply(() => store.CreateAsync(request, ct)));
pilot.MapGet("/revisions/{id}", async (string id, PilotWorkspace store, CancellationToken ct) =>
    await store.FindAsync(id, ct) is { } revision ? Results.Ok(revision) : Results.NotFound());
pilot.MapPut("/revisions/{id}/shots/{shotId}", async (
    string id, string shotId, ShotChange request, PilotWorkspace store, CancellationToken ct) =>
    await store.FindAsync(id, ct) is { } revision
        ? await Apply(() => store.UpdateShotAsync(id, revision, shotId, request, ct))
        : Results.NotFound());
pilot.MapPost("/revisions/{id}/outputs", async (
    string id, PilotWorkspace store, PilotRenderer renderer, CancellationToken ct) =>
    await store.FindAsync(id, ct) is { } revision
        ? Results.Ok(await renderer.RenderAsync(id, revision, ct))
        : Results.NotFound());
pilot.MapGet("/revisions/{id}/outputs/{file}", (string id, string file, PilotWorkspace store) =>
    store.OutputPath(id, file) is { } path && File.Exists(path)
        ? Results.File(path, file.EndsWith(".mp4", StringComparison.Ordinal) ? "video/mp4"
            : file.EndsWith(".png", StringComparison.Ordinal) ? "image/png" : "application/json",
            enableRangeProcessing: true)
        : Results.NotFound());

await app.RunAsync();

static async Task<IResult> Apply(Func<Task<string>> save)
{
    try
    {
        var id = await save();
        return Results.Created($"/api/vertical-pilot/revisions/{id}", new { revisionId = id });
    }
    catch (InvalidEditException exception)
    {
        return Results.BadRequest(new { error = exception.Message });
    }
}
