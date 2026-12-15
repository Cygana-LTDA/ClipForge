using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Api.Services.Animation;

/// <summary>
/// Reads the renderer stdout (docs/index.html#animacao-render-input, "Stdout") as untrusted process output. A line of
/// ASCII digits is cumulative progress; any other line must be one JSON object with a known <c>event</c>. Everything
/// else is counted and sampled as garbage, never interpreted. Only the last JSON event decides the outcome, and only
/// together with the exit code and the API's own probe.
/// </summary>
public sealed class AnimationRendererProtocol
{
    private static readonly string[] Events = ["started", "phase", "warning", "result", "error"];
    private const int MaxLineLength = 256 * 1024;
    private const int MaxSamples = 5;
    private const int MaxWarnings = 20;
    private readonly Lock sync = new();
    private readonly List<string> garbage = [];
    private readonly List<AnimationRenderWarning> warnings = [];

    public AnimationRendererProtocol(int totalFrames, Action<int, string?>? onProgress = null)
    {
        TotalFrames = totalFrames;
        OnProgress = onProgress;
    }

    public int TotalFrames { get; }
    private Action<int, string?>? OnProgress { get; }
    /// <summary>Highest progress seen, clamped to the total; a decreasing value is ignored.</summary>
    public int Frames { get; private set; }
    public string? Phase { get; private set; }
    public JsonObject? Started { get; private set; }
    /// <summary>The last <c>result</c> or <c>error</c> event; <see cref="LastEvent"/> must be this same object to count.</summary>
    public JsonObject? Terminal { get; private set; }
    public JsonObject? LastEvent { get; private set; }
    public int GarbageLines { get; private set; }
    public IReadOnlyList<string> GarbageSamples { get { lock (sync) return garbage.ToArray(); } }
    public IReadOnlyList<AnimationRenderWarning> Warnings { get { lock (sync) return warnings.ToArray(); } }

    /// <summary>True when the last JSON line was <c>{"event":"result","status":"completed"}</c>.</summary>
    public bool Completed => Terminal is not null && ReferenceEquals(Terminal, LastEvent) &&
        Text(Terminal, "event") == "result" && Text(Terminal, "status") == "completed";

    public (string Code, string Message)? Error => Terminal is not null && ReferenceEquals(Terminal, LastEvent) && Text(Terminal, "event") == "error"
        ? (Bounded(Text(Terminal, "code") ?? "render.unknown", 80), Bounded(Text(Terminal, "message") ?? "", 1000))
        : null;

    public void Feed(string line)
    {
        lock (sync)
        {
            if (line.Length is > 0 and <= 9 && line.All(char.IsAsciiDigit))
            {
                var value = int.Parse(line, System.Globalization.CultureInfo.InvariantCulture);
                if (value > Frames)
                {
                    Frames = Math.Min(value, TotalFrames);
                    OnProgress?.Invoke(Frames, Phase);
                }
                return;
            }
            if (line.Length == 0 || line.Length > MaxLineLength || line[0] != '{' || Parse(line) is not { } item ||
                Text(item, "event") is not { } name || !Events.Contains(name))
            {
                Garbage(line);
                return;
            }
            LastEvent = item;
            switch (name)
            {
                case "started": Started = item; break;
                case "phase":
                    Phase = Text(item, "phase") is { } phase && phase is "capture" or "concat" or "mux" ? phase : Phase;
                    OnProgress?.Invoke(Frames, Phase);
                    break;
                case "warning":
                    if (warnings.Count < MaxWarnings)
                        warnings.Add(new(Bounded(Text(item, "code") ?? "render.warning", 80), Bounded(Text(item, "message") ?? "", 500)));
                    break;
                default: Terminal = item; break;
            }
        }
    }

    private void Garbage(string line)
    {
        GarbageLines++;
        if (garbage.Count < MaxSamples && line.Length > 0) garbage.Add(Bounded(line, 200));
    }

    private static JsonObject? Parse(string line)
    {
        try { return JsonNode.Parse(line, documentOptions: new JsonDocumentOptions { MaxDepth = 32 }) as JsonObject; }
        catch (JsonException) { return null; }
    }

    internal static string? Text(JsonObject item, string name) =>
        item[name] is JsonValue value && value.TryGetValue<string>(out var text) ? text : null;

    /// <summary>Truncates untrusted text and drops control characters before it reaches a job message or a response.</summary>
    internal static string Bounded(string text, int max)
    {
        var clean = new string(text.Select(character => char.IsControl(character) && character != '\n' ? ' ' : character).ToArray());
        return clean.Length <= max ? clean : clean[..max] + "…";
    }
}

public sealed record AnimationRenderWarning(string Code, string Message);
