namespace ClipForge.Core.Color;

public readonly record struct Rgb(double R, double G, double B)
{
    public Rgb Clip() => new(Math.Clamp(R, 0, 1), Math.Clamp(G, 0, 1), Math.Clamp(B, 0, 1));
    public Rgb Mix(Rgb other, double part) => new(R + (other.R - R) * part, G + (other.G - G) * part, B + (other.B - B) * part);
}

public readonly record struct Oklab(double L, double A, double B);

/// <summary>The spaces the colour is computed in. Every function accepts values outside 0 to 1 and treats a negative one as the mirror of the positive.</summary>
public static class GradeSpaces
{
    /// <summary>Light from coded value, with the curve of sRGB. The recording was coded by a camera whose exact curve nobody knows; this one is close to
    /// what a screen shows, is the one OKLab was made for, and has a finite slope at black, which a table can follow.</summary>
    public static double Decode(double value)
    {
        var size = Math.Abs(value);
        return Math.CopySign(size <= .04045 ? size / 12.92 : Math.Pow((size + .055) / 1.055, 2.4), value);
    }

    public static double Encode(double light)
    {
        var size = Math.Abs(light);
        return Math.CopySign(size <= .0031308 ? size * 12.92 : 1.055 * Math.Pow(size, 1 / 2.4) - .055, light);
    }

    public static Rgb Decode(Rgb value) => new(Decode(value.R), Decode(value.G), Decode(value.B));
    public static Rgb Encode(Rgb light) => new(Encode(light.R), Encode(light.G), Encode(light.B));

    /// <summary>The Y of BT.709, from light.</summary>
    public static double Luminance(Rgb light) => .2126 * light.R + .7152 * light.G + .0722 * light.B;

    /// <summary>Björn Ottosson, https://bottosson.github.io/posts/oklab/ (public domain).</summary>
    public static Oklab ToOklab(Rgb light)
    {
        var l = Math.Cbrt(.4122214708 * light.R + .5363325363 * light.G + .0514459929 * light.B);
        var m = Math.Cbrt(.2119034982 * light.R + .6806995451 * light.G + .1073969566 * light.B);
        var s = Math.Cbrt(.0883024619 * light.R + .2817188376 * light.G + .6299787005 * light.B);
        return new(.2104542553 * l + .7936177850 * m - .0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + .4505937099 * s,
            .0259040371 * l + .7827717662 * m - .8086757660 * s);
    }

    public static Rgb FromOklab(Oklab lab)
    {
        var l = lab.L + .3963377774 * lab.A + .2158037573 * lab.B;
        var m = lab.L - .1055613458 * lab.A - .0638541728 * lab.B;
        var s = lab.L - .0894841775 * lab.A - 1.2914855480 * lab.B;
        (l, m, s) = (l * l * l, m * m * m, s * s * s);
        return new(4.0767416621 * l - 3.3077115913 * m + .2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
            -.0041960863 * l - .7034186147 * m + 1.7076147010 * s);
    }

    /// <summary>0 up to <paramref name="from"/>, 1 from <paramref name="to"/> on, with no corner.</summary>
    public static double Smooth(double from, double to, double value)
    {
        var t = Math.Clamp((value - from) / (to - from), 0, 1);
        return t * t * (3 - 2 * t);
    }
}

/// <summary>Nine numbers in rows, for light.</summary>
public readonly record struct GradeMatrix(double A, double B, double C, double D, double E, double F, double G, double H, double I)
{
    /// <summary>BT.709 light to CIE XYZ, white D65 (CSS Color 4).</summary>
    public static readonly GradeMatrix Xyz = new(506752d / 1228815, 87881d / 245763, 12673d / 70218,
        87098d / 409605, 175762d / 245763, 12673d / 175545, 7918d / 409605, 87881d / 737289, 1001167d / 1053270);

    public Rgb Times(Rgb v) => new(A * v.R + B * v.G + C * v.B, D * v.R + E * v.G + F * v.B, G * v.R + H * v.G + I * v.B);

    public GradeMatrix Times(GradeMatrix o) => new(
        A * o.A + B * o.D + C * o.G, A * o.B + B * o.E + C * o.H, A * o.C + B * o.F + C * o.I,
        D * o.A + E * o.D + F * o.G, D * o.B + E * o.E + F * o.H, D * o.C + E * o.F + F * o.I,
        G * o.A + H * o.D + I * o.G, G * o.B + H * o.E + I * o.H, G * o.C + H * o.F + I * o.I);

    public GradeMatrix Times(double k) => new(A * k, B * k, C * k, D * k, E * k, F * k, G * k, H * k, I * k);

    public GradeMatrix Inverse()
    {
        var (a, d, g) = (E * I - F * H, F * G - D * I, D * H - E * G);
        return new GradeMatrix(a, C * H - B * I, B * F - C * E, d, A * I - C * G, C * D - A * F, g, B * G - A * H, A * E - B * D)
            .Times(1 / (A * a + B * d + C * g));
    }
}
