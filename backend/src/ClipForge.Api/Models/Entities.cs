using ClipForge.Api.Services;

namespace ClipForge.Api.Models;

public sealed class Project
{
    public Guid Id { get; set; }
    public string Name { get; set; } = "";
    public string OriginalFileName { get; set; } = "";
    public string SourcePath { get; set; } = "";
    public double DurationSeconds { get; set; }
    public int Width { get; set; }
    public int Height { get; set; }
    public double Fps { get; set; }
    public string VideoCodec { get; set; } = "";
    public string? AudioCodec { get; set; }
    public bool HasAudio { get; set; }
    public long FileSizeBytes { get; set; }
    public string OriginalCreator { get; set; } = "";
    public string SourceReference { get; set; } = "";
    public string AuthorizationType { get; set; } = "";
    public string AuthorizationNotes { get; set; } = "";
    public string? TranscriptJsonPath { get; set; }
    public string? TranscriptSrtPath { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public List<Clip> Clips { get; set; } = [];
    public List<TranscriptRevision> TranscriptRevisions { get; set; } = [];
}

public sealed class TranscriptRevision
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Project Project { get; set; } = null!;
    public int SchemaVersion { get; set; } = 1;
    public string ContentHash { get; set; } = "";
    public string SourceFingerprint { get; set; } = "";
    public string JsonPath { get; set; } = "";
    public string SrtPath { get; set; } = "";
    public string? Language { get; set; }
    public double DurationSeconds { get; set; }
    public int WordCount { get; set; }
    public string? Model { get; set; }
    public string ModelConfigurationJson { get; set; } = "{}";
    public bool IsCurrent { get; set; }
    public bool IsWordAnalysisCompatible { get; set; }
    public string? IncompatibilityReason { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class Clip
{
    public Guid Id { get; set; }
    public Guid ProjectId { get; set; }
    public Project Project { get; set; } = null!;
    public string Title { get; set; } = "";
    public double StartSeconds { get; set; }
    public double EndSeconds { get; set; }
    public bool SubtitlesEnabled { get; set; }
    public string Status { get; set; } = "draft";
    public string? OutputPath { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
}

public sealed class Job
{
    public Guid Id { get; set; }
    public string Kind { get; set; } = "";
    public string Status { get; set; } = JobStatus.Queued;
    public Guid? ProjectId { get; set; }
    public Guid? ClipId { get; set; }
    public int Progress { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? StartedAt { get; set; }
    public DateTimeOffset? CompletedAt { get; set; }
    public static Job Create(string kind, Guid? projectId = null, Guid? clipId = null) => new() { Id = Guid.NewGuid(), Kind = kind, ProjectId = projectId, ClipId = clipId };
}

public static class JobStatus { public const string Queued = "queued"; public const string Running = "running"; public const string Completed = "completed"; public const string Failed = "failed"; public const string Cancelled = "cancelled"; }
public static class JobKinds { public const string Transcribe = "transcribe"; public const string Render = "render"; public const string Download = "download"; }

public sealed record CreateClipRequest(string Title, double StartSeconds, double EndSeconds, bool SubtitlesEnabled);
public sealed record YoutubeMetadataRequest(string Url);
public sealed record YoutubeDownloadRequest(string Url, string Quality, bool AuthorizationConfirmed, string AuthorizationType, string AuthorizationNotes);
public sealed record ProjectDto(Guid Id, string Name, string OriginalFileName, double DurationSeconds, int Width, int Height, double Fps, string VideoCodec, string? AudioCodec, bool HasAudio, long FileSizeBytes, bool HasTranscript, DateTimeOffset CreatedAt)
{
    public static ProjectDto From(Project p) => new(p.Id, p.Name, p.OriginalFileName, p.DurationSeconds, p.Width, p.Height, p.Fps, p.VideoCodec, p.AudioCodec, p.HasAudio, p.FileSizeBytes, p.TranscriptJsonPath is not null, p.CreatedAt);
}
public sealed record ProjectDetailsDto(Guid Id, string Name, string OriginalFileName, double DurationSeconds, int Width, int Height, double Fps, string VideoCodec, string? AudioCodec, bool HasAudio, long FileSizeBytes, bool HasTranscript, DateTimeOffset CreatedAt, string OriginalCreator, string SourceReference, string AuthorizationType, string AuthorizationNotes, IEnumerable<ClipDto> Clips)
{
    public static ProjectDetailsDto From(Project p) => new(p.Id, p.Name, p.OriginalFileName, p.DurationSeconds, p.Width, p.Height, p.Fps, p.VideoCodec, p.AudioCodec, p.HasAudio, p.FileSizeBytes, p.TranscriptJsonPath is not null, p.CreatedAt, p.OriginalCreator, p.SourceReference, p.AuthorizationType, p.AuthorizationNotes, p.Clips.OrderByDescending(c => c.CreatedAt).Select(ClipDto.From));
}
public sealed record ClipDto(Guid Id, Guid ProjectId, string Title, double StartSeconds, double EndSeconds, bool SubtitlesEnabled, string Status, bool HasOutput, string? ErrorMessage, DateTimeOffset CreatedAt)
{
    public static ClipDto From(Clip c) => new(c.Id, c.ProjectId, c.Title, c.StartSeconds, c.EndSeconds, c.SubtitlesEnabled, c.Status, c.OutputPath is not null, c.ErrorMessage, c.CreatedAt);
}
public sealed record JobDto(Guid Id, string Kind, string Status, Guid? ProjectId, Guid? ClipId, int Progress, string? ErrorMessage, DateTimeOffset CreatedAt, DateTimeOffset? StartedAt, DateTimeOffset? CompletedAt,
    string? Stage = null, long? DownloadedBytes = null, long? TotalBytes = null, double? SpeedBytesPerSecond = null, int? EtaSeconds = null)
{
    public static JobDto From(Job j, DownloadProgress? download = null) => new(j.Id, j.Kind, j.Status, j.ProjectId, j.ClipId,
        download is null ? j.Progress : (int)Math.Round(download.Percent), j.ErrorMessage, j.CreatedAt, j.StartedAt, j.CompletedAt,
        download?.Stage, download?.DownloadedBytes, download?.TotalBytes, download?.SpeedBytesPerSecond, download?.EtaSeconds);
}
