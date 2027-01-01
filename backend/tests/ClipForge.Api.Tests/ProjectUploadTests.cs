using System.Net;
using System.Text.Json;
using ClipForge.Api.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>The video that the browser sends, and the same one sent again (docs/index.html#api-envio). The files are only bytes: ffprobe is answered here.</summary>
[Collection(LocalApi.Name)]
public sealed class ProjectUploadTests : IDisposable
{
    private const string Video = """{"streams":[{"codec_type":"video","codec_name":"h264","width":320,"height":180,"avg_frame_rate":"30/1"}],"format":{"duration":"2.5"}}""";
    private static readonly byte[] First = [1, 2, 3, 4, 5], Other = [1, 2, 3, 4, 6];
    private readonly LocalApi api;
    private readonly AppPaths paths;
    private readonly Guid id = Guid.NewGuid();

    public ProjectUploadTests(LocalApi api)
    {
        this.api = api;
        paths = api.Services.GetRequiredService<AppPaths>();
        api.Ffprobe = _ => Task.FromResult(Video);
    }

    public void Dispose() => api.Ffprobe = null;

    [Fact]
    public async Task The_same_request_again_gives_the_same_project_and_never_takes_another_file()
    {
        Assert.Equal((HttpStatusCode.Created, id), await ProjectAsync(First));
        Assert.Equal((HttpStatusCode.OK, id), await ProjectAsync(First));
        Assert.Equal((HttpStatusCode.Conflict, "request_id_in_use"), await ErrorAsync(Other));
        Assert.Equal((HttpStatusCode.BadRequest, "invalid_request_id"), await ErrorAsync(First, "um"));
        await AssertOnlyTheFirstAsync();
        // Who sends none has a project for each request, as always.
        Assert.NotEqual((await ProjectAsync(First, "")).Id, (await ProjectAsync(First, "")).Id);
    }

    [Fact]
    public async Task Two_equal_requests_at_once_make_one_project()
    {
        var (arrived, both) = (0, new TaskCompletionSource());
        api.Ffprobe = async _ =>
        {
            if (Interlocked.Increment(ref arrived) == 2) both.SetResult();
            await both.Task.WaitAsync(TimeSpan.FromSeconds(10));
            return Video;
        };
        var answers = await Task.WhenAll(ProjectAsync(First), ProjectAsync(First));
        Assert.Equal([(HttpStatusCode.OK, id), (HttpStatusCode.Created, id)], answers.OrderBy(answer => answer.Status));
        await AssertOnlyTheFirstAsync();
    }

    /// <summary>The second one is half way when the first ends, and what it cleans is only its own.</summary>
    [Fact]
    public async Task A_request_that_fails_half_way_does_not_touch_the_original_of_another()
    {
        var (late, ended) = (new TaskCompletionSource(), new TaskCompletionSource());
        api.Ffprobe = async _ =>
        {
            late.SetResult();
            await ended.Task.WaitAsync(TimeSpan.FromSeconds(10));
            throw new IOException(@"segredo em C:\Users\alguem");
        };
        var failing = ErrorAsync(First);
        await late.Task.WaitAsync(TimeSpan.FromSeconds(10));
        api.Ffprobe = _ => Task.FromResult(Video);
        Assert.Equal((HttpStatusCode.Created, id), await ProjectAsync(First));
        ended.SetResult();
        Assert.Equal((HttpStatusCode.InternalServerError, "internal_error"), await failing);
        await AssertOnlyTheFirstAsync();
    }

    [Fact]
    public async Task A_file_that_is_not_a_video_leaves_nothing_and_the_request_can_be_made_again()
    {
        api.Ffprobe = null;         // ffprobe ends with an error
        Assert.Equal((HttpStatusCode.BadRequest, "invalid_video"), await ErrorAsync(First));
        Assert.False(Directory.Exists(paths.Project(id)));
        api.Ffprobe = _ => Task.FromResult(Video);
        Assert.Equal((HttpStatusCode.Created, id), await ProjectAsync(Other));
        await AssertOnlyTheFirstAsync(Other);
    }

    /// <summary>The errors of Windows for a disk without space, in each place that may fill: reading the form, writing the file and what comes after it.</summary>
    [Theory]
    [InlineData("form", 0x70)]
    [InlineData("file", 0x27)]
    [InlineData("after", 0x70)]
    public async Task A_full_disk_asks_for_space_and_leaves_nothing(string place, int windowsError)
    {
        var full = new IOException(@"segredo em C:\Users\alguem", unchecked((int)0x80070000) | windowsError);
        if (place == "after") api.Ffprobe = _ => throw full;
        var body = new FillsTheDisk(place == "form" ? full : null);
        var context = new DefaultHttpContext { RequestServices = api.Services, Request = { Method = "POST", ContentType = "multipart/form-data; boundary=x", Body = body } };
        if (place != "form")
            context.Request.Form = new FormCollection(new() { ["authorizationConfirmed"] = "true", ["requestId"] = id.ToString() },
                new FormFileCollection { new FormFile(new FillsTheDisk(place == "file" ? full : null), 0, First.Length, "file", "gravacao.mp4") });
        using var answer = new MemoryStream();
        context.Response.Body = answer;

        var result = await ProjectUpload.ReceiveAsync(context.Request, paths, api.Services.GetRequiredService<MediaService>(), api.Database,
            api.Services.GetRequiredService<IConfiguration>(), CancellationToken.None);
        await result.ExecuteAsync(context);

        var error = JsonElement.Parse(answer.ToArray());
        Assert.Equal((422, "disk_full", "Falta espaço em disco para receber este vídeo. Libere espaço e envie de novo."),
            (context.Response.StatusCode, error.GetProperty("code").GetString(), error.GetProperty("error").GetString()));
        // A browser only reads the answer after it sent everything.
        Assert.Equal(body.Length, body.Position);
        Assert.False(Directory.Exists(paths.Project(id)));
        Assert.Empty(Directory.GetFiles(Path.GetDirectoryName(paths.Project(id))!));
    }

    /// <summary>The bytes of the video, with the error of the disk in the first read: for who copies it, the same as in the write.</summary>
    private sealed class FillsTheDisk(IOException? full) : MemoryStream(First)
    {
        private IOException? full = full;

        public override ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken ct = default) => Fail() ?? base.ReadAsync(buffer, ct);
        public override Task<int> ReadAsync(byte[] buffer, int offset, int count, CancellationToken ct) => Fail()?.AsTask() ?? base.ReadAsync(buffer, offset, count, ct);
        public override Task CopyToAsync(Stream destination, int bufferSize, CancellationToken ct) => Fail()?.AsTask() ?? base.CopyToAsync(destination, bufferSize, ct);
        private ValueTask<int>? Fail() => Interlocked.Exchange(ref full, null) is { } error ? ValueTask.FromException<int>(error) : null;
    }

    private async Task AssertOnlyTheFirstAsync(byte[]? bytes = null)
    {
        await using var db = api.Database.CreateDbContext();
        var project = await db.Projects.AsNoTracking().SingleAsync(row => row.Id == id);
        Assert.Equal([project.SourcePath], Directory.GetFiles(paths.Project(id)));
        Assert.Equal(bytes ?? First, await File.ReadAllBytesAsync(project.SourcePath));
        Assert.Empty(Directory.GetFiles(Path.GetDirectoryName(paths.Project(id))!));
    }

    private async Task<(HttpStatusCode Status, Guid Id)> ProjectAsync(byte[] bytes, string? requestId = null)
    {
        var (status, body) = await SendAsync(bytes, requestId);
        return (status, body.GetProperty("id").GetGuid());
    }

    private async Task<(HttpStatusCode Status, string? Code)> ErrorAsync(byte[] bytes, string? requestId = null)
    {
        var (status, body) = await SendAsync(bytes, requestId);
        Assert.DoesNotContain("segredo", body.GetRawText());
        return (status, body.GetProperty("code").GetString());
    }

    private async Task<(HttpStatusCode Status, JsonElement Body)> SendAsync(byte[] bytes, string? requestId)
    {
        using var form = new MultipartFormDataContent { { new ByteArrayContent(bytes), "file", "gravacao.mp4" }, { new StringContent("true"), "authorizationConfirmed" }, { new StringContent(requestId ?? id.ToString()), "requestId" } };
        using var answer = await api.Client.PostAsync("/api/projects", form);
        return (answer.StatusCode, JsonElement.Parse(await answer.Content.ReadAsStringAsync()));
    }
}
