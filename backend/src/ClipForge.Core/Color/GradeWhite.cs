namespace ClipForge.Core.Color;

/// <summary>Temperature and tint as one matrix in light: the white the recording has becomes the white of the screen (D65), by the CAT16 adaptation.
/// The document does not store kelvin, because nobody knows the white the camera already corrected to.</summary>
public static class GradeWhite
{
    /// <summary>-100 reads the recording as lit at 2,922 K, +100 at 14,475 K: both inside the range of the locus formula below.</summary>
    private const double Reach = .8;
    /// <summary>Distance from the locus at tint 100, in CIE 1960 uv.</summary>
    private const double TintReach = .04;
    private const double Day = 6504;
    private static readonly GradeMatrix Cat16 = new(.401288, .650173, -.051461, -.250268, 1.204414, .045854, -.002079, .048952, .953127);
    private static readonly GradeMatrix ToCone = Cat16.Times(GradeMatrix.Xyz);
    private static readonly GradeMatrix FromCone = ToCone.Inverse();

    /// <param name="temperature">-100 to 100: positive makes the picture warmer.</param>
    /// <param name="tint">-100 to 100: positive takes it to magenta, negative to green.</param>
    public static GradeMatrix Matrix(double temperature, double tint)
    {
        var from = Cat16.Times(Source(temperature, tint));
        var to = ToCone.Times(new Rgb(1, 1, 1));
        var matrix = FromCone.Times(new GradeMatrix(to.R / from.R, 0, 0, 0, to.G / from.G, 0, 0, 0, to.B / from.B)).Times(ToCone);
        // A grey keeps its brightness: white balance is not exposure.
        return matrix.Times(1 / GradeSpaces.Luminance(matrix.Times(new Rgb(1, 1, 1))));
    }

    /// <summary>XYZ of the white of the recording, with Y 1.</summary>
    internal static Rgb Source(double temperature, double tint)
    {
        var kelvin = Day * Math.Exp(Reach * temperature / 100);
        var (u, v) = Locus(kelvin);
        var (dayU, dayV) = Locus(Day);
        var (nextU, nextV) = Locus(kelvin + 1);
        var (alongU, alongV) = (nextU - u, nextV - v);
        var step = TintReach * tint / 100 / Math.Sqrt(alongU * alongU + alongV * alongV);
        // D65 is not on the locus: only the way travelled on it counts, so 0 and 0 are exactly the white of the screen.
        const double x = .3127, y = .3290, sum = -2 * x + 12 * y + 3;
        u += 4 * x / sum - dayU + alongV * step;
        v += 6 * y / sum - dayV - alongU * step;
        return new(1.5 * u / v, 1, (2 - .5 * u - 5 * v) / v);
    }

    /// <summary>Black body in CIE 1960 uv, 1,000 to 15,000 K. Krystek 1985, https://en.wikipedia.org/wiki/Planckian_locus.</summary>
    internal static (double U, double V) Locus(double t) =>
        ((.860117757 + 1.54118254e-4 * t + 1.28641212e-7 * t * t) / (1 + 8.42420235e-4 * t + 7.08145163e-7 * t * t),
         (.317398726 + 4.22806245e-5 * t + 4.20481691e-8 * t * t) / (1 - 2.89741816e-5 * t + 1.61456053e-7 * t * t));
}
