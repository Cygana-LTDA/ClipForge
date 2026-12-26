namespace ClipForge.Core.Color;

/// <summary>HDR signals to the light of the screen, in cd/m² (nits), by ITU-R BT.2100-3 (Tables 4 and 5, read in the Recommendation).
/// The colours stay in BT.2020.</summary>
public static class GradeHdr
{
    /// <summary>The nominal screen of HLG, on which BT.2408 gives its levels.</summary>
    public const double HlgPeak = 1000;
    /// <summary>The levels of BT.2408-9, Table 1: diffuse white (75% HLG, 58% PQ) and the 18% grey card (38% in both).</summary>
    public const double White = 203, Grey = 26;
    private const double HlgA = .17883277, HlgB = 1 - 4 * HlgA;
    private static readonly double HlgC = .5 - HlgA * Math.Log(4 * HlgA);
    private const double M1 = 2610d / 16384, M2 = 2523d / 32, C1 = 3424d / 4096, C2 = 2413d / 128, C3 = 2392d / 128;

    /// <summary>The Y of BT.2020, from light.</summary>
    public static double Luminance(Rgb light) => .2627 * light.R + .6780 * light.G + .0593 * light.B;

    /// <summary>The scene light of an HLG value, 0 to 1.</summary>
    public static double HlgScene(double signal) => signal <= .5 ? signal * signal / 3 : (Math.Exp((signal - HlgC) / HlgA) + HlgB) / 12;
    public static double HlgSignal(double scene) => scene <= 1d / 12 ? Math.Sqrt(3 * scene) : HlgA * Math.Log(12 * scene - HlgB) + HlgC;

    /// <summary>With the gamma of the system on the luminance, not on each channel: on each channel, as zscale does by default, orange turns to red.</summary>
    public static Rgb HlgLight(Rgb signal)
    {
        var scene = new Rgb(HlgScene(signal.R), HlgScene(signal.G), HlgScene(signal.B));
        return scene.Times(HlgPeak * Math.Pow(Luminance(scene), .2));
    }

    public static double PqLight(double signal)
    {
        var root = Math.Pow(Math.Max(signal, 0), 1 / M2);
        return 10_000 * Math.Pow(Math.Max(root - C1, 0) / (C2 - C3 * root), 1 / M1);
    }

    public static double PqSignal(double nits)
    {
        var root = Math.Pow(Math.Max(nits, 0) / 10_000, M1);
        return Math.Pow((C1 + C2 * root) / (1 + C3 * root), M2);
    }

    public static Rgb PqLight(Rgb signal) => new(PqLight(signal.R), PqLight(signal.G), PqLight(signal.B));

    internal static Rgb Times(this Rgb colour, double k) => new(colour.R * k, colour.G * k, colour.B * k);
}
