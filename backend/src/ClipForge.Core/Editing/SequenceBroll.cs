using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

public sealed record SequenceBrollCredit(string Title, string Creator, string License, string Authorization,
    DateOnly AccessedAt, string? SourceUrl, string? LicenseUrl, string? Restrictions, IReadOnlyList<string> ReviewFlags);

public sealed record SequenceBrollMedia(string Sha256, string Extension, long Bytes, int Width, int Height, double? DurationSeconds);

public sealed record SequenceBrollAsset(string Id, SequenceBrollMedia Media, SequenceBrollCredit Credit);

/// <param name="Picture">How a picture of another shape enters the screen. Null fills it.</param>
public sealed record SequenceBrollPlacement(Guid Id, long StartFrame, long EndFrame, SequenceBrollAsset Asset,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] PictureFit? Picture = null);

/// <summary>Independent, video-only output intervals and the base projection whose clocks they preserve.</summary>
public sealed record SequenceBrollDocument(int BaseVersion, IReadOnlyList<SequenceBrollPlacement> Items);

public sealed record PutBroll([property: JsonRequired] Guid Id, [property: JsonRequired] string AssetId,
    [property: JsonRequired] long StartFrame, [property: JsonRequired] long EndFrame,
    [property: JsonRequired] bool CreditsConfirmed,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] PictureFit? Picture = null) : AssemblyOperation;

public sealed record DeleteBroll([property: JsonRequired] Guid Id) : AssemblyOperation;

public static class SequenceBroll
{
    public const int DocumentVersion = 4;
    public const string TrackId = "broll:video";
    public const int MaxItems = 50;

    public static SequenceDocument Project(SequenceDocument basis, string name, IReadOnlyList<SequenceBrollPlacement>? placements)
    {
        if (basis.Format is { } format)
            return SequenceFormat.Wrap(Project(SequenceFormat.Strip(basis), name, placements), format);
        // Graphics (v5) sit above B-roll: project B-roll on the document without them, then put them back on top.
        if (basis.Graphics is { } graphics)
            return SequenceGraphics.Project(Project(SequenceGraphics.Strip(basis), name, placements), name, graphics.Items);
        // Adding a visual layer to v1 must not promote its original fades, PTS or cues
        // to assembly semantics. Keep the exact base projection for visual-only edits.
        var baseTracks = basis.Tracks.Where(track => track.Id != TrackId).ToArray();
        var baseVersion = basis.BaseVersion;
        if (placements is not { Count: > 0 })
            return basis with { Version = baseVersion, Name = name, Tracks = baseTracks, Broll = null };

        var items = placements.OrderBy(item => item.StartFrame).ToArray();
        var layer = new SequenceTrack(TrackId, "video", "frame", items.Select(item =>
            new SequenceItem($"broll:{item.Id:N}", item.Id, item.StartFrame, item.EndFrame, null, null,
                AssetId: item.Asset.Id)).ToArray());
        var tracks = baseTracks.ToList();
        tracks.Insert(tracks.FindLastIndex(track => track.Kind == "video") + 1, layer);
        return basis with { Version = DocumentVersion, Name = name, Tracks = tracks, Broll = new(baseVersion, items) };
    }

    internal static void Change(List<SequenceBrollPlacement> placements, AssemblyOperation operation, SequenceBrollAsset? asset)
    {
        var id = operation is PutBroll put ? put.Id : ((DeleteBroll)operation).Id;
        var index = placements.FindIndex(item => item.Id == id);
        if (operation is DeleteBroll)
        {
            if (index < 0) throw new ArgumentException("Inserção de B-roll não encontrada.");
            placements.RemoveAt(index);
            return;
        }
        var change = (PutBroll)operation;
        if (id == Guid.Empty || !change.CreditsConfirmed || asset is null || asset.Id != change.AssetId)
            throw new ArgumentException("Escolha um asset autorizado e confirme a revisão dos créditos.");
        SequenceHorizontalPicture.ValidateBroll(change.Picture);
        var item = new SequenceBrollPlacement(id, change.StartFrame, change.EndFrame, asset, change.Picture);
        if (index >= 0) placements[index] = item;
        else placements.Add(item);
    }

    internal static void Validate(IReadOnlyList<SequenceBrollPlacement> placements, long duration)
    {
        if (placements.Count > MaxItems)
            throw new ArgumentException($"A faixa de B-roll aceita até {MaxItems} inserções.");
        long previousEnd = 0;
        foreach (var item in placements.OrderBy(item => item.StartFrame))
        {
            if (item.StartFrame < 0 || item.EndFrame <= item.StartFrame || item.EndFrame > duration)
                throw new ArgumentException("Escolha início e fim exclusivo do B-roll dentro da sequência.");
            if (item.StartFrame < previousEnd)
                throw new ArgumentException("As inserções de B-roll na faixa superior não podem se sobrepor.");
            if (item.Asset.Media.DurationSeconds is double seconds &&
                item.EndFrame - item.StartFrame > Math.Floor((seconds + .000001) * SequenceProjection.FrameRate.Numerator))
                throw new ArgumentException("A duração da inserção excede os quadros disponíveis no vídeo de B-roll.");
            previousEnd = item.EndFrame;
        }
    }
}
