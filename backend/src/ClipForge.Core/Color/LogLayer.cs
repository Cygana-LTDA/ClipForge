using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>A Log recording as ordinary BT.709 video, a colour space transform (docs/index.html#cor-entrada): curve and colours of the maker to scene light,
/// that light on the screen as HLG would show it, and from there the same path as <see cref="HdrLayer"/>. So one scene filmed in HDR and in Log looks alike.</summary>
internal sealed class LogLayer : GradeLayerType
{
    /// <summary>The light in which the 18% card comes out at the level the curve of a BT.709 camera gives it, 0.409. The maker's own tables aim near it.
    /// The HDR level of BT.2408 (26 cd/m²) would leave it at 0.33.</summary>
    private const double Grey = 45.84;
    /// <summary>The light that becomes white. Everything brighter that the profile can record bends to fit below it.</summary>
    private const double Peak = GradeHdr.HlgPeak;
    /// <summary>The gentle foot of the curve, centred 5 stops under the grey card. Black in Log is noise around zero, and without a foot the screen's own curve
    /// would multiply it without limit.</summary>
    private const double Foot = .18 / 32;
    private const double GamutKnee = .7;

    public override string Name => "log";
    public override bool First => true;
    public override bool TakesStrength => false;

    public override IReadOnlyDictionary<string, FinishParameter> Parameters { get; } = SequenceFinishing.Parameters(GradeRendering.Controls());

    public override IReadOnlyDictionary<string, GradeOptionSpec> Options { get; } = new Dictionary<string, GradeOptionSpec>
    {
        ["profile"] = new([.. GradeLogProfiles.All.Select(profile => profile.Name)]),
        // full: the value that arrives is the one of the formula. video: the camera wrote the formula in code numbers and the file was read as video range.
        ["levels"] = new(["full", "video"], "full")
    }.AsReadOnly();

    public override void Validate(GradeLayer layer)
    {
        var name = layer.Options?.GetValueOrDefault("profile") ?? throw EditRefusal.Of(EditRefusal.OptionMissing, "diga em profile em qual Log a câmera gravou.", ("control", "profile"));
        if (GradeLogProfiles.Find(name) is { Decode: null } profile)
            throw EditRefusal.Of(EditRefusal.LogFormula, $"{profile.Label} não tem fórmula publicada pelo fabricante. Importe a LUT que ele oferece e use uma camada lut com role technical.", ("profile", profile.Label));
    }

    public override GradePixel Compile(GradeLayer layer, GradeContext context)
    {
        double Value(string name) => Number(layer, name);
        var profile = GradeLogProfiles.Find(layer.Options!["profile"])!;
        var decode = profile.Decode!;
        // The exposure of a camera: before the curve that shows the scene, unlike the one of an HDR recording, which is already a picture.
        var exposure = Math.Pow(2, Value("exposure"));
        var matrix = profile.Primaries.To(GradePrimaries.Bt2020).Times(exposure);
        var video = layer.Options.GetValueOrDefault("levels") == "video";
        var rendering = new GradeRendering(Grey, 0, Value("highlights"), Value("highlightsStart"), Value("shadows"), Value("shadowsStart"), Peak,
            Shown(decode(video ? Code(1) : 1) * exposure));
        return colour =>
        {
            colour = colour.Clip();
            if (video) colour = new(Code(colour.R), Code(colour.G), Code(colour.B));
            var scene = Hold(matrix.Times(new Rgb(decode(colour.R), decode(colour.G), decode(colour.B))));
            var before = GradeHdr.Luminance(scene);
            return before <= 0 ? default : rendering.Show(scene.Times(Shown(before * before * (1 + Foot / .18) / (before + Foot)) / before));
        };
    }

    private static double Code(double value) => (value * 876 + 64) / 1023;
    private static double Shown(double scene) => Grey * Math.Pow(scene / .18, 1.2);

    /// <summary>A camera sees colours that BT.2020 does not have, with a channel below zero. Each channel is pressed by its distance from the strongest one,
    /// as in the reference gamut compression of ACES 1.3, and never reaches zero.</summary>
    private static Rgb Hold(Rgb scene)
    {
        var most = Math.Max(scene.R, Math.Max(scene.G, scene.B));
        return most <= 0 ? default : new(One(scene.R), One(scene.G), One(scene.B));

        double One(double channel) => most * (1 - GradeRendering.Knee((most - channel) / most, GamutKnee));
    }
}
