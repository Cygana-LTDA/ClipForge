using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>An HDR recording (HLG or PQ, both in BT.2020) as ordinary BT.709 video, by the curve of BT.2446 method A
/// (docs/index.html#cor-entrada). It reads the recorded values, never light: a table of 65 points could not follow linear light.</summary>
internal sealed class HdrLayer : GradeLayerType
{
    public override string Name => "hdr";
    public override bool First => true;
    public override bool TakesStrength => false;

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } =
        SequenceFinishing.Parameters(new(GradeRendering.Controls()) { ["peak"] = new(GradeHdr.HlgPeak, 400, 10_000, "nits") });

    public override IReadOnlyDictionary<string, GradeOptionSpec> Options { get; } =
        new Dictionary<string, GradeOptionSpec> { ["transfer"] = new(["hlg", "pq"]) }.AsReadOnly();

    public override void Validate(GradeLayer layer)
    {
        if (layer.Options?.ContainsKey("transfer") != true)
            throw EditRefusal.Of(EditRefusal.OptionMissing, "diga em transfer como a gravação HDR foi feita: hlg ou pq. O arquivo traz essa marca.", ("control", "transfer"));
    }

    public override GradePixel Compile(GradeLayer layer, GradeContext context)
    {
        double Value(string name) => Number(layer, name);
        var hlg = layer.Options!["transfer"] == "hlg";
        // The curve of ITU is for a peak of 1,000. A higher one would darken the whole picture with it, faces included, so there only what is above diffuse
        // white bends to fit; a lower one brightens the picture, as the Report has it.
        var top = Value("peak");
        var peak = Math.Min(top, GradeHdr.HlgPeak);
        var rendering = new GradeRendering(GradeHdr.Grey, Value("exposure"), Value("highlights"), Value("highlightsStart"), Value("shadows"), Value("shadowsStart"),
            peak, hlg ? peak : top);
        return hlg ? colour => rendering.Show(GradeHdr.HlgLight(colour.Clip())) : colour => rendering.Show(GradeHdr.PqLight(colour.Clip()));
    }
}
