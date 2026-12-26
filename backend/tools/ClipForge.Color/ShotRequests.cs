using ClipForge.Core.Color;

namespace ClipForge.Color;

/// <param name="Frames">A file with the frames one after the other, in <c>rgb24</c>, already in ordinary colour.</param>
public sealed record ShotPictures(string Frames, int Width, int Height);

/// <param name="Reference">Where it is in the reference shot, as parts of the picture from 0 to 1.</param>
public sealed record MatchArea(string Name, ShotRectangle Reference, ShotRectangle Shot, MatchSubject Subject = MatchSubject.SameThing);

public sealed record MatchRequest(ShotPictures Reference, ShotPictures Shot, IReadOnlyList<MatchArea>? Regions = null);

internal static class ShotRequests
{
    /// <summary>More than nine frames of a shot say nothing new (docs/index.html#cor-automatico).</summary>
    private const long MostBytes = 256L << 20;

    public static MatchProposal Match(MatchRequest request)
    {
        var (reference, shot) = (Read(request.Reference), Read(request.Shot));
        return ColorMatch.Propose(ShotMeasure.Of(reference), ShotMeasure.Of(shot), [.. (request.Regions ?? []).Select(area =>
            new MatchRegion(area.Name, Within(reference, area.Reference), Within(shot, area.Shot), area.Subject))]);
    }

    private static ShotMeasure Within(IReadOnlyList<ShotFrame> frames, ShotRectangle area) => ShotMeasure.Of([.. frames.Select(frame => frame.Within(area))]);

    private static IReadOnlyList<ShotFrame> Read(ShotPictures? pictures)
    {
        if (pictures?.Frames is null || pictures.Width is < 1 or > 4096 || pictures.Height is < 1 or > 4096) throw new ArgumentException("Diga o arquivo dos quadros e o tamanho deles, em width e height.");
        var one = 3L * pictures.Width * pictures.Height;
        var length = new FileInfo(pictures.Frames).Length;
        if (length == 0 || length % one != 0 || length > MostBytes) throw new ArgumentException($"{Path.GetFileName(pictures.Frames)} não tem quadros inteiros de {pictures.Width}x{pictures.Height} em rgb24.");
        var bytes = File.ReadAllBytes(pictures.Frames);
        return [.. Enumerable.Range(0, (int)(length / one)).Select(index => new ShotFrame(pictures.Width, pictures.Height, bytes.AsMemory((int)(index * one), (int)one)))];
    }
}
