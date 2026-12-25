using ClipForge.Api.Services.Animation;
using Microsoft.Extensions.Logging;
using Xunit;

namespace ClipForge.Api.Tests;

public sealed class AnimationRendererProcessTests
{
    /// <summary>The line starts with NOTES_LOG_PREFIX of animation/render/lib/gpu-notes.mjs; its test checks the same text.</summary>
    [Fact]
    public async Task OnlyTheLineAboutTheListOfTheCardGoesFromStderrToTheLog()
    {
        const string note = "[lista da placa] 3 apagadas";
        var logger = new Lines();
        var stderr = new List<string>();
        var windows = OperatingSystem.IsWindows();
        var script = windows ? $"echo {note}>&2&echo outra>&2" : $"echo '{note}' >&2; echo outra >&2";

        var exit = await new AnimationRendererProcess(logger).RunAsync(windows ? "cmd.exe" : "sh", [windows ? "/c" : "-c", script],
            Path.GetTempPath(), _ => { }, stderr.Add, TimeSpan.FromSeconds(30), CancellationToken.None);

        Assert.Equal(0, exit);
        Assert.Equal([note, "outra"], stderr);
        Assert.Contains(note, logger.Messages);
        Assert.DoesNotContain("outra", logger.Messages);
    }

    private sealed class Lines : ILogger<AnimationRendererProcess>
    {
        public List<string> Messages { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? error, Func<TState, Exception?, string> format) =>
            Messages.Add(format(state, error));
    }
}
