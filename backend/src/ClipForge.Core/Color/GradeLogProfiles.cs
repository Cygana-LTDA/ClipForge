namespace ClipForge.Core.Color;

/// <summary>One way a camera writes Log.</summary>
/// <param name="Label">The name a person sees.</param>
/// <param name="Decode">Recorded value, 0 to 1, to scene light in which the 18% card is 0.18. Null when the maker published no formula.</param>
/// <param name="Encode">The way back.</param>
/// <param name="Checked">True when the numbers were read in the document of the maker; false when the document did not open and they come from
/// two independent programs that cite it. <see cref="Source"/> says which.</param>
/// <param name="CodeNumbers">True when the maker gives the formula in code numbers of the file, so that a file read as video range needs
/// <c>levels: video</c>: its own table puts black at (code - 64) / 876 on the waveform.</param>
public sealed record GradeLogProfile(string Name, string Label, GradePrimaries Primaries, Func<double, double>? Decode, Func<double, double>? Encode,
    bool Checked, string Source, bool CodeNumbers = false);

/// <summary>The Log formulas this program knows (docs/index.html#cor-entrada). None was tested with a real recording yet.</summary>
public static class GradeLogProfiles
{
    public const string NeedsTable = "d-log-m";
    private const string Programs = "OpenColorIO e colour-science, que citam o documento";

    public static IReadOnlyList<GradeLogProfile> All { get; } =
    [
        new("apple-log", "Apple Log", GradePrimaries.Bt2020, AppleDecode, AppleEncode, false, $"{Programs} da Apple (pede login)"),
        new("apple-log-2", "Apple Log 2", new(.725, .301, .221, .814, .068, -.076), AppleDecode, AppleEncode, false, $"{Programs} da Apple (pede login)"),
        new("s-log3", "Sony S-Log3 com S-Gamut3", new(.730, .280, .140, .855, .100, -.050), SonyDecode, SonyEncode, false, $"{Programs} da Sony (não abriu)", true),
        new("s-log3-cine", "Sony S-Log3 com S-Gamut3.Cine", new(.766, .275, .225, .800, .089, -.087), SonyDecode, SonyEncode, false, $"{Programs} da Sony (não abriu)", true),
        new("v-log", "Panasonic V-Log", new(.730, .280, .165, .840, .100, -.030), PanasonicDecode, PanasonicEncode, true, "Panasonic, V-Log/V-Gamut Reference Manual, rev. 1.0", true),
        new("c-log2", "Canon Log 2", new(.740, .270, .170, 1.140, .080, -.100), Canon2Decode, Canon2Encode, false, $"{Programs} da Canon (não abriu)"),
        new("c-log3", "Canon Log 3", new(.740, .270, .170, 1.140, .080, -.100), Canon3Decode, Canon3Encode, false, $"{Programs} da Canon (não abriu)"),
        new("d-log", "DJI D-Log", new(.71, .31, .21, .88, .09, -.08), DjiDecode, DjiEncode, true, "DJI, White Paper on D-Log and D-Gamut, 2017"),
        new(NeedsTable, "DJI D-Log M", GradePrimaries.Bt709, null, null, false, "a DJI não publicou a fórmula"),
        new("f-log2", "Fujifilm F-Log2", GradePrimaries.Bt2020, FujiDecode, FujiEncode, true, "Fujifilm, F-Log2 Data Sheet 1.0", true),
        new("logc3", "ARRI LogC3 (EI 800)", new(.6840, .3130, .2210, .8480, .0861, -.1020), Arri3Decode, Arri3Encode, true, "ARRI, ALEXA Log C Curve, Usage in VFX, 2017"),
        new("logc4", "ARRI LogC4", new(.7347, .2653, .1424, .8576, .0991, -.0308), Arri4Decode, Arri4Encode, true, "ARRI, LogC4 Specification, 2025"),
        new("bmd-film-gen5", "Blackmagic Film Gen 5", new(.7177215, .3171181, .2280410, .8615690, .1005841, -.0820452), BlackmagicDecode, BlackmagicEncode, false,
            "colour-science, que cita o documento da Blackmagic")
    ];

    public static GradeLogProfile? Find(string? name) => All.FirstOrDefault(profile => profile.Name == name);

    private const double AppleStart = -.05641088, AppleCut = .01, AppleC = 47.28711236, AppleBeta = .00964052, AppleGamma = .08550479, AppleDelta = .69336945;
    private static double AppleDecode(double value) => value >= AppleC * (AppleCut - AppleStart) * (AppleCut - AppleStart)
        ? Math.Pow(2, (value - AppleDelta) / AppleGamma) - AppleBeta : Math.Sqrt(Math.Max(value, 0) / AppleC) + AppleStart;
    private static double AppleEncode(double light) => light >= AppleCut ? AppleGamma * Math.Log2(light + AppleBeta) + AppleDelta
        : light > AppleStart ? AppleC * (light - AppleStart) * (light - AppleStart) : 0;

    private const double SonyCut = 171.2102946929;
    private static double SonyDecode(double value) => value >= SonyCut / 1023 ? Math.Pow(10, (value * 1023 - 420) / 261.5) * .19 - .01
        : (value * 1023 - 95) * .01125 / (SonyCut - 95);
    private static double SonyEncode(double light) => (light >= .01125 ? 420 + Math.Log10((light + .01) / .19) * 261.5 : light * (SonyCut - 95) / .01125 + 95) / 1023;

    private static double PanasonicDecode(double value) => value < .181 ? (value - .125) / 5.6 : Math.Pow(10, (value - .598206) / .241514) - .00873;
    private static double PanasonicEncode(double light) => light < .01 ? 5.6 * light + .125 : .241514 * Math.Log10(light + .00873) + .598206;

    // Canon writes 1 for the white of 90%: the 0.9 takes it to reflection, as in the other makers.
    private static double Canon2Decode(double value) => .9 * Math.CopySign(Math.Pow(10, Math.Abs(value - .092864125) / .24136077) - 1, value - .092864125) / 87.099375;
    private static double Canon2Encode(double light) => .092864125 + Math.CopySign(.24136077 * Math.Log10(87.099375 * Math.Abs(light) / .9 + 1), light);
    private static double Canon3Decode(double value) => .9 * (value < .097465473 ? -(Math.Pow(10, (.12783901 - value) / .36726845) - 1) / 14.98325
        : value <= .15277891 ? (value - .12512219) / 1.9754798 : (Math.Pow(10, (value - .12240537) / .36726845) - 1) / 14.98325);
    private static double Canon3Encode(double light) => (light / .9) switch
    {
        < -.014 and var x => .12783901 - .36726845 * Math.Log10(1 - 14.98325 * x),
        <= .014 and var x => 1.9754798 * x + .12512219,
        var x => .36726845 * Math.Log10(14.98325 * x + 1) + .12240537
    };

    private static double DjiDecode(double value) => value <= .14 ? (value - .0929) / 6.025 : (Math.Pow(10, 3.89616 * value - 2.27752) - .0108) / .9892;
    private static double DjiEncode(double light) => light <= .0078 ? 6.025 * light + .0929 : Math.Log10(light * .9892 + .0108) * .256663 + .584555;

    private static double FujiDecode(double value) => value < .100686685370811 ? (value - .092864) / 8.799461 : (Math.Pow(10, (value - .384316) / .245281) - .064829) / 5.555556;
    private static double FujiEncode(double light) => light < .000889 ? 8.799461 * light + .092864 : .245281 * Math.Log10(5.555556 * light + .064829) + .384316;

    // The curve changes with the exposure index of the camera. The maker suggests 800 when it is not known: under 10% of difference from 200 to 1600.
    private static double Arri3Decode(double value) => value > .149658 ? (Math.Pow(10, (value - .385537) / .247190) - .052272) / 5.555556 : (value - .092809) / 5.367655;
    private static double Arri3Encode(double light) => light > .010591 ? .247190 * Math.Log10(5.555556 * light + .052272) + .385537 : 5.367655 * light + .092809;

    private const double Arri4A = (262_144 - 16) / 117.45, Arri4B = (1023d - 95) / 1023, Arri4C = 95d / 1023;
    private static readonly double arri4S = 7 * Math.Log(2) * Math.Pow(2, 7 - 14 * Arri4C / Arri4B) / (Arri4A * Arri4B);
    private static readonly double arri4T = (Math.Pow(2, 14 * -Arri4C / Arri4B + 6) - 64) / Arri4A;
    private static double Arri4Decode(double value) => value >= 0 ? (Math.Pow(2, 14 * (value - Arri4C) / Arri4B + 6) - 64) / Arri4A : value * arri4S + arri4T;
    private static double Arri4Encode(double light) => light >= arri4T ? (Math.Log2(Arri4A * light + 64) - 6) / 14 * Arri4B + Arri4C : (light - arri4T) / arri4S;

    private const double BlackA = .08692876065491224, BlackB = .005494072432257808, BlackC = .5300133392291939, BlackD = 8.283605932402494, BlackE = .09246575342465753;
    private static double BlackmagicDecode(double value) => value < BlackD * .005 + BlackE ? (value - BlackE) / BlackD : Math.Exp((value - BlackC) / BlackA) - BlackB;
    private static double BlackmagicEncode(double light) => light < .005 ? BlackD * light + BlackE : BlackA * Math.Log(light + BlackB) + BlackC;
}
