namespace ClipForge.Api.Models;

/// <summary>
/// Payload of a persisted <see cref="JobKinds.VerticalAdMusic"/> job ("aplicar trilha"). The vertical-ad workspaces
/// live on disk and are owned by the Skill; only the job, its idempotency receipt and the registered output are stored
/// here. Paths are relative to the repository root so the row stays valid if the checkout moves.
/// </summary>
internal sealed class VerticalAdMusicWork
{
    public Guid JobId { get; init; }
    public required string Slug { get; init; }
    public required string EditRelativePath { get; init; }
    public required string WorkRelativePath { get; init; }
    public required string TrackId { get; init; }
    public string? DropOn { get; init; }
    public double? DropAt { get; init; }
    public required string OutputName { get; init; }
    public required string OutputRelativePath { get; init; }
    public required string IdempotencyKey { get; init; }
    public required string Fingerprint { get; init; }
    public DateTimeOffset CreatedAt { get; init; }

    // Lufs, TruePeak, OutputSha256 and OutputBytes are committed together after the file was produced and validated,
    // BEFORE the rename to its final name ("pending promotion"). OutputRegisteredAt is set only after the rename and
    // is the single marker of a published output; a resumed job adopts a final file only when its hash and size
    // match the pending values (VerticalAdMusicService.TryCompletePendingPromotionAsync).
    public double? Lufs { get; set; }
    public double? TruePeak { get; set; }
    public string? OutputSha256 { get; set; }
    public long? OutputBytes { get; set; }
    public DateTimeOffset? OutputRegisteredAt { get; set; }

    public Job Job { get; init; } = null!;
}
