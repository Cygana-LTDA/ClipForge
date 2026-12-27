using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>A layer that converts the recording: HDR, Log or an imported technical table. This is the only place that says which ones do, for the Edição and for
/// the vertical ad (docs/index.html#cor-entrada).</summary>
/// <param name="Expects">What the recording has to be: <c>hlg</c>, <c>pq</c>, a Log profile, or null when the layer does not say.</param>
/// <param name="Ordinary">The picture leaves the layer in ordinary colour. A table may go from one Log to another.</param>
public sealed record GradeConversion(string LayerId, string Type, string? Expects, bool Ordinary)
{
    /// <summary>The recording is Log: a file of it that names no matrix is read as BT.709 (docs/index.html#cor-render).</summary>
    public bool FromLog => GradeLogProfiles.Find(Expects) is not null;

    /// <summary>Null when the layer converts no recording. A technical table made for ordinary video is one of these.</summary>
    public static GradeConversion? Of(GradeLayer layer)
    {
        string? Option(string name) => layer.Options?.GetValueOrDefault(name);
        return layer.Type switch
        {
            "hdr" => new(layer.Id, layer.Type, Option("transfer"), true),
            "log" => new(layer.Id, layer.Type, Option("profile"), true),
            "lut" when GradeStages.IsTechnical(layer) && Option("expects") != LutLayer.Ordinary =>
                new(layer.Id, layer.Type, Option("expects") is LutLayer.Unknown ? null : Option("expects"), Option("produces") is null or LutLayer.Ordinary),
            _ => null
        };
    }

    /// <summary>The ones of the layers that are on, in order.</summary>
    public static IEnumerable<GradeConversion> In(GradeDocument? grade) => (grade?.Layers ?? []).Where(layer => layer.Enabled).Select(Of).OfType<GradeConversion>();
}
