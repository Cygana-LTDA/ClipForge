namespace ClipForge.Api.Services.Editing;

public static class SequenceEndpoints
{
    public static void MapEditingSequences(this WebApplication app)
    {
        var group = app.MapGroup("/api/projects/{projectId:guid}/sequence");
        group.MapGet("", (Guid projectId, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.GetStateAsync(projectId, ct)));
        group.MapGet("/revisions/{revisionId:guid}", (Guid projectId, Guid revisionId, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.GetRevisionAsync(projectId, revisionId, ct)));
        group.MapPost("/revisions", (Guid projectId, SaveSequenceRequest input, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.SaveAsync(projectId, input, ct)));
        group.MapPut("/current", (Guid projectId, SelectSequenceRequest input, SequenceService service, CancellationToken ct) =>
            RunAsync(() => service.SelectAsync(projectId, input, ct)));

        group.WithMetadata(new Microsoft.AspNetCore.Mvc.RequestSizeLimitAttribute(32_768));
    }

    private static async Task<IResult> RunAsync<T>(Func<Task<T>> operation)
    {
        try { return Results.Ok(await operation()); }
        catch (ArgumentException error) { return Results.BadRequest(new { error = error.Message }); }
        catch (KeyNotFoundException error) { return Results.NotFound(new { error = error.Message }); }
        catch (SequenceConflictException error) { return Results.Conflict(new { error = error.Message }); }
        catch (SequenceMediaException error) { return Results.UnprocessableEntity(new { error = error.Message }); }
    }
}
