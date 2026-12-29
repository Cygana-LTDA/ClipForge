namespace ClipForge.Api.Models;

/// <summary>How far a job is, for the screen: downloads, transcriptions, narrations and renders use the same shape.</summary>
public sealed record DownloadProgress(string Stage, double Percent, long? DownloadedBytes, long? TotalBytes, double? SpeedBytesPerSecond, int? EtaSeconds,
    DateTimeOffset? ActivityAt = null);
