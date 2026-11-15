using System.Diagnostics;
using System.Text.Json;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public sealed record PipelineStageTiming(
    long DurationMilliseconds,
    DateTimeOffset CompletedAt,
    string? Detail = null);

public static class PipelineTimings
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public static void Record(Job job, string stage, TimeSpan duration, string? detail = null) =>
        job.StageTimingsJson = Record(job.StageTimingsJson, stage, duration, detail);

    public static string Record(string? json, string stage, TimeSpan duration, string? detail = null)
    {
        var timings = Read(json);
        timings[stage] = new(
            Math.Max(0, (long)Math.Round(duration.TotalMilliseconds)),
            DateTimeOffset.UtcNow,
            detail);
        return JsonSerializer.Serialize(timings, JsonOptions);
    }

    public static Dictionary<string, PipelineStageTiming> Read(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return new(StringComparer.Ordinal);
        try
        {
            return JsonSerializer.Deserialize<Dictionary<string, PipelineStageTiming>>(json, JsonOptions)
                ?? new(StringComparer.Ordinal);
        }
        catch (JsonException)
        {
            return new(StringComparer.Ordinal);
        }
    }

    public static Stopwatch Start() => Stopwatch.StartNew();
}
