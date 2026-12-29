namespace ClipForge.Api.Services;

/// <summary>Who asked for a write: the person in the browser editor, or an agent or script (docs/index.html#atividade-editor).</summary>
public static class RequestClient
{
    /// <summary>Header the browser editor sends with a write. A sequence or clip revision written without it came from an agent or script.</summary>
    public const string ClientHeader = "X-ClipForge-Client";
    public const string EditorClient = "editor", ApiClient = "api";

    internal static string ClientOf(HttpRequest request) =>
        request.Headers.TryGetValue(ClientHeader, out var value) && value == EditorClient ? EditorClient : ApiClient;
}
