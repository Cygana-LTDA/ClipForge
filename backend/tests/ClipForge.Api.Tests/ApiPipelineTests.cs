using System.Collections.Concurrent;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Tests;

/// <summary>What every request goes through before its route, and the answers that no route gives by itself (docs/index.html#api-erros).</summary>
[Collection(LocalApi.Name)]
public sealed class ApiPipelineTests(LocalApi api)
{
    /// <summary>The list is the official one, so a new route is asked too. A form of another site needs no permission to send: it is the request that stops.</summary>
    [Fact]
    public async Task No_route_that_writes_takes_a_request_of_another_site_nor_reads_its_body()
    {
        var writes = Routes().Where(route => route.Method != "GET").ToArray();
        Assert.True(writes.Length > 100, $"só {writes.Length} rotas de escrita na lista: o formato dela mudou?");
        var wrong = new List<string>();
        foreach (var (method, address) in writes)
        {
            using var body = new Unsent();
            using var answer = await SendAsync(method, Filled(address), "https://outro.example", body);
            if (answer.StatusCode != HttpStatusCode.Forbidden || body.WasRead || await CodeAsync(answer) != "foreign_origin") wrong.Add($"{method} {address}: {(int)answer.StatusCode}");
        }
        Assert.True(wrong.Count == 0, $"Aceitam escrita de outro site:\n{string.Join('\n', wrong)}");
    }

    [Theory]
    [InlineData(null, true)]
    [InlineData("http://localhost:5173", true)]
    [InlineData("http://127.0.0.1:5187", true)]
    [InlineData("http://[::1]:4000", true)]
    [InlineData("null", false)]
    [InlineData("", false)]
    [InlineData("http://localhost.evil.com", false)]
    [InlineData("http://127.0.0.1.evil.com", false)]
    [InlineData("http://192.168.0.10:5173", false)]
    [InlineData("file://localhost", false)]
    public async Task Only_a_page_of_this_machine_or_a_program_writes(string? origin, bool passes)
    {
        // Nothing of these exists, so who passes gets the answer of the route and changes nothing.
        var id = Guid.NewGuid();
        foreach (var (method, address) in new[] { ("POST", $"/api/jobs/{id}/cancel"), ("DELETE", $"/api/projects/{id}"), ("POST", $"/api/projects/{id}/transcribe"), ("PUT", $"/api/animation/projects/{id}/current") })
        {
            using var answer = await SendAsync(method, address, origin);
            Assert.Equal((address, passes), (address, answer.StatusCode != HttpStatusCode.Forbidden));
            Assert.Equal(passes && origin is not null ? [origin] : [], Allowed(answer));
        }
        // Reading is not stopped: the browser does not show the answer to who has no permission.
        using var read = await SendAsync("GET", "/api/health", origin);
        Assert.Equal((HttpStatusCode.OK, passes && origin is not null ? 1 : 0), (read.StatusCode, Allowed(read).Length));
    }

    [Theory]
    [InlineData("GET", "/api/nada", null, null, 404, "route_not_found", "não existe")]
    [InlineData("DELETE", "/api/health", null, null, 405, "method_not_allowed", "método")]
    [InlineData("POST", Typed, "text/plain", "{}", 415, "invalid_content_type", "Content-Type")]
    [InlineData("POST", Typed, "application/json", "{", 400, "invalid_json", "JSON válido")]
    [InlineData("POST", Typed, "application/json", """{"startSeconds":"x"}""", 400, "invalid_json", "$.startSeconds")]
    [InlineData("POST", "/api/projects/5f0c2b1e-0000-4000-8000-000000000001/sequence/color/skin-mask", "application/json", "{}", 400, "invalid_json", "Faltam campos no JSON enviado: skin.")]
    [InlineData("POST", Typed, null, null, 400, "invalid_json", "veio sem ele")]
    [InlineData("POST", "/api/animation/projects", null, null, 415, "invalid_content_type", "Content-Type")]
    [InlineData("POST", "/api/motion/projects", null, null, 415, "invalid_content_type", "Content-Type")]
    [InlineData("GET", "/api/projects/5f0c2b1e-0000-4000-8000-000000000001/source-frame?seconds=abc", null, null, 400, "invalid_request", "seconds")]
    public async Task What_no_route_answers_has_a_code_and_a_sentence(string method, string address, string? type, string? body, int status, string code, string says)
    {
        using var content = body is null ? null : new StringContent(body, Encoding.UTF8, type!);
        using var answer = await SendAsync(method, address, null, content);
        await AssertErrorAsync(answer, status, code, says);
    }

    /// <summary>
    /// What does not exist answers 404 with what is missing, or is refused before anyone looks for it. The list is the official one, so a new route
    /// is asked too. A route that is in one of the two lists and no longer needs to be is told as well.
    /// </summary>
    [Fact]
    public async Task Every_route_asked_about_what_does_not_exist_answers_with_a_code_and_a_sentence()
    {
        Dictionary<string, int> others = new()
        {
            // An empty answer is the right one: there is nothing running, no clip, no analysis and no evaluation.
            ["/api/projects/{id:guid}/jobs/active GET"] = 200,
            ["/api/projects/{id:guid}/clips GET"] = 200,
            ["/api/projects/{id:guid}/analyses GET"] = 200,
            ["/api/editorial-quality/cohorts/{cohort} GET"] = 200,
            // The limits are of the program; only the size of the recording is of the project.
            ["/api/projects/{projectId:guid}/sequence/capabilities GET"] = 200,
            // It looks in the manifest of the animation engine, which this API does not have.
            ["/api/animation/brands/{brand}/guide GET"] = 503,
        };
        // What the services say only in the sentence, and ApiError turns into a code.
        Dictionary<string, string> codes = new()
        {
            ["/api/projects/{projectId:guid}/sequence/ GET"] = "project_not_found",
            ["/api/clips/{id:guid}/edit GET"] = "clip_not_found",
            ["/api/candidates/{id:guid}/quality-evaluations GET"] = "candidate_not_found",
            ["/api/motion/projects/{project:guid} GET"] = "composition_not_found",
            ["/api/projects/{projectId:guid}/sequence/revisions/{revisionId:guid} GET"] = "sequence_revision_not_found",
            ["/api/projects/{projectId:guid}/sequence/revisions/{revisionId:guid}/reviews/{jobId:guid} GET"] = "sequence_review_not_found",
        };
        var named = Routes().Where(route => route.Address.Contains('{')).ToArray();
        Assert.True(named.Length > 150, $"só {named.Length} rotas com identificador na lista: o formato dela mudou?");
        var wrong = new ConcurrentBag<string>();
        await AskAsync(api, named, "{}", Filled, (route, status, text) =>
        {
            var fine = others.TryGetValue(route, out var known) ? status == known : status is >= 400 and < 500;
            if (fine && status >= 400) fine = ReadError(text) is ({ Length: > 0 } code, { Length: > 0 }) && (!codes.TryGetValue(route, out var expected) || code == expected);
            if (!fine) wrong.Add($"{status} {route}: {text[..Math.Min(text.Length, 200)]}");
        });
        foreach (var left in others.Keys.Concat(codes.Keys).Except(named.Select(route => $"{route.Address} {route.Method}"))) wrong.Add($"{left}: está numa lista deste teste e não é mais uma rota da API.");
        Assert.True(wrong.Count == 0, $"Chamadas com o que não existe, respondem fora do formato (docs/index.html#api-erros):\n{string.Join('\n', wrong.Order())}");
    }

    [Fact]
    public async Task A_body_over_the_limit_has_a_code_and_a_sentence()
    {
        using var body = new Unsent();
        using var answer = await SendAsync("POST", Typed, null, body);
        await AssertErrorAsync(answer, 413, "request_too_large", "limite");
        Assert.False(body.WasRead);
    }

    /// <summary>The address and the data that an exception carries stay in the log of the API.</summary>
    [Fact]
    public async Task A_failure_says_nothing_of_the_inside_and_the_log_has_it()
    {
        using var answer = await api.Client.GetAsync(LocalApi.Fails);
        Assert.DoesNotContain("segredo", await answer.Content.ReadAsStringAsync());
        await AssertErrorAsync(answer, 500, "internal_error", "registro da API");
        Assert.Contains(api.Errors, line => line.Contains("segredo", StringComparison.Ordinal));
    }

    /// <summary>The general test of the errors of the routes counts on seeing it empty.</summary>
    [Fact]
    public async Task A_route_that_answers_nothing_is_not_covered_up()
    {
        using var answer = await api.Client.GetAsync(LocalApi.AnswersNothing);
        Assert.Equal((HttpStatusCode.NotFound, ""), (answer.StatusCode, await answer.Content.ReadAsStringAsync()));
    }

    [Fact]
    public async Task An_error_has_only_what_it_was_given_and_its_own_fields_beside()
    {
        using var answer = await api.Client.GetAsync(LocalApi.Refuses);
        Assert.Equal("""{"code":"test_refused","error":"Não.","issues":[{"path":"a"}],"projectId":7,"expected":null}""", Regex.Unescape(await answer.Content.ReadAsStringAsync()));
    }

    /// <summary>A route whose body ASP.NET reads, before the code of the API.</summary>
    private const string Typed = "/api/projects/5f0c2b1e-0000-4000-8000-000000000001/clips";

    internal static (string Method, string Address)[] Routes() =>
        [.. File.ReadLines(RepositoryRoot.PathOf("backend", "tests", "ClipForge.Api.Tests", "Fixtures", "api-routes.txt"))
            .Select(line => Regex.Match(line, @"^(/api\S*) ([A-Z,]+)$")).Where(line => line.Success)
            .SelectMany(line => line.Groups[2].Value.Split(',').Select(method => (method, line.Groups[1].Value)))];

    internal static string Filled(string address) => Regex.Replace(address, @"\{\w+(?::(\w+))?\}", part => part.Groups[1].Value switch { "guid" => Guid.NewGuid().ToString(), "" => "x", _ => "0" });

    /// <summary>Asks many routes, together because the first call of each is the slow one.</summary>
    /// <param name="body">A JSON, or null for none.</param>
    /// <param name="answered">Gets the route as the record writes it, the status and the text. It is called by many threads.</param>
    internal static Task AskAsync(LocalApi api, IEnumerable<(string Method, string Address)> routes, string? body, Func<string, string> fill, Action<string, int, string> answered) =>
        Parallel.ForEachAsync(routes, new ParallelOptions { MaxDegreeOfParallelism = 16 }, async (route, _) =>
        {
            using var content = body is null || route.Method is "GET" or "DELETE" ? null : new StringContent(body, Encoding.UTF8, "application/json");
            using var answer = await SendAsync(api, route.Method, fill(route.Address), null, content);
            answered($"{route.Address} {route.Method}", (int)answer.StatusCode, await answer.Content.ReadAsStringAsync());
        });

    private Task<HttpResponseMessage> SendAsync(string method, string address, string? origin, HttpContent? body = null) => SendAsync(api, method, address, origin, body);

    internal static async Task<HttpResponseMessage> SendAsync(LocalApi api, string method, string address, string? origin, HttpContent? body = null)
    {
        using var request = new HttpRequestMessage(new(method), address) { Content = body };
        if (origin is not null) request.Headers.TryAddWithoutValidation("Origin", origin);
        // The client waits for the server to ask for the body, so one that was sent is one that the server began to read.
        if (body is Unsent) request.Headers.ExpectContinue = true;
        // Without one, half of the narrative production would refuse the request before looking for anything.
        request.Headers.Add("Idempotency-Key", Guid.NewGuid().ToString());
        return await api.Client.SendAsync(request);
    }

    private static string[] Allowed(HttpResponseMessage answer) => answer.Headers.TryGetValues("Access-Control-Allow-Origin", out var origins) ? [.. origins] : [];

    internal static (string? Code, string? Error) ReadError(string text)
    {
        try
        {
            using var body = JsonDocument.Parse(text);
            return (body.RootElement.GetProperty("code").GetString(), body.RootElement.GetProperty("error").GetString());
        }
        catch (Exception error) when (error is JsonException or InvalidOperationException or KeyNotFoundException) { return default; }
    }

    private static async Task<string?> CodeAsync(HttpResponseMessage answer)
    {
        using var body = JsonDocument.Parse(await answer.Content.ReadAsStringAsync());
        return body.RootElement.GetProperty("code").GetString();
    }

    private static async Task AssertErrorAsync(HttpResponseMessage answer, int status, string code, string says)
    {
        var text = await answer.Content.ReadAsStringAsync();
        Assert.True((int)answer.StatusCode == status && text.Length > 0, $"{(int)answer.StatusCode}: {text}");
        using var body = JsonDocument.Parse(text);
        Assert.Equal(code, body.RootElement.GetProperty("code").GetString());
        Assert.Contains(says, body.RootElement.GetProperty("error").GetString());
    }

    /// <summary>Says that it is 11 GiB, over the limit of the API, and is never sent.</summary>
    private sealed class Unsent : HttpContent
    {
        public Unsent() => Headers.ContentType = new MediaTypeHeaderValue("application/json");
        public bool WasRead { get; private set; }

        protected override bool TryComputeLength(out long length) { length = 11L << 30; return true; }

        protected override Task SerializeToStreamAsync(Stream stream, TransportContext? context)
        {
            WasRead = true;
            throw new IOException("O servidor começou a ler o corpo.");
        }
    }
}
