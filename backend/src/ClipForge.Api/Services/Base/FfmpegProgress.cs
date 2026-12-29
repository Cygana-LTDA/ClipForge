using System.Globalization;
using System.Threading.Channels;
using ClipForge.Core;

namespace ClipForge.Api.Services.Base;

/// <summary>The stretch of the progress of a job that a step fills.</summary>
internal readonly record struct ProgressSpan(Func<int, Task> Report, int From, int To)
{
    /// <summary>What every request has already done when its own work starts.</summary>
    internal const int Prepared = 20;
    /// <summary>Where the drawing ends. What is left is checking the file, reading the original again and sealing the result.</summary>
    internal const int Drawn = 90;

    internal Task AtAsync(double share) => Report(From + (int)((To - From) * Math.Clamp(share, 0, 1)));
}

/// <param name="Sound">A run without a picture has no frames, only the time that it reached.</param>
internal sealed record DrawWatch(long Frames, bool Sound, Func<double, Task> Report);

/// <summary>What FFmpeg says of a run while it draws. The arguments go in only when the command is started: they change nothing in the file, and are neither in the plan nor
/// in what identifies a piece.</summary>
internal static class FfmpegProgress
{
    internal static readonly string[] Arguments = ["-progress", "pipe:1", "-stats_period", "1"];

    /// <summary>The share that a line tells, or null when it tells none. The output of a process is not trusted: anything else is ignored.</summary>
    internal static double? Share(string line, long frames, bool sound)
    {
        var name = sound ? "out_time_us=" : "frame=";
        return frames > 0 && line.StartsWith(name, StringComparison.Ordinal) &&
            long.TryParse(line.AsSpan(name.Length), NumberStyles.AllowLeadingWhite | NumberStyles.AllowTrailingWhite, CultureInfo.InvariantCulture, out var reached)
            ? Math.Clamp(reached / (sound ? frames * 1_000_000d / FrameFormat.Default.Fps : frames), 0, 1) : null;
    }

    /// <summary>Runs FFmpeg and reports each share in the flow of the caller, never from the thread that reads the output: who receives it writes with the context of the
    /// job, which takes one operation at a time. Of the lines that arrive during a report only the last one matters.</summary>
    internal static async Task<ProcessResult> RunAsync(IExternalProcessRunner runner, IEnumerable<string> arguments, DrawWatch watch, string? work, TimeSpan timeout, CancellationToken ct)
    {
        var shares = Channel.CreateBounded<double>(new BoundedChannelOptions(1) { FullMode = BoundedChannelFullMode.DropOldest, SingleReader = true });
        using var stop = CancellationTokenSource.CreateLinkedTokenSource(ct);
        var run = DrawAsync();
        try
        {
            await foreach (var share in shares.Reader.ReadAllAsync(CancellationToken.None)) await watch.Report(share);
        }
        catch
        {
            // Nobody leaves an FFmpeg writing behind a report that failed.
            await stop.CancelAsync();
            await ((Task)run).ConfigureAwait(ConfigureAwaitOptions.SuppressThrowing);
            throw;
        }
        return await run;

        async Task<ProcessResult> DrawAsync()
        {
            try
            {
                return await runner.RunStreamingAsync("ffmpeg", [.. Arguments, .. arguments], line =>
                {
                    if (Share(line, watch.Frames, watch.Sound) is { } share) shares.Writer.TryWrite(share);
                }, null, stop.Token, work, timeout);
            }
            finally { shares.Writer.TryComplete(); }
        }
    }
}
