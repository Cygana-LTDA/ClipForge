namespace ClipForge.Core.Color;

/// <summary>The three colours a camera or a standard mixes, as CIE 1931 xy. White is always D65: every space read here uses it, and one white for all keeps a grey grey.</summary>
public sealed record GradePrimaries(double RedX, double RedY, double GreenX, double GreenY, double BlueX, double BlueY)
{
    public static readonly GradePrimaries Bt709 = new(.64, .33, .30, .60, .15, .06);
    public static readonly GradePrimaries Bt2020 = new(.708, .292, .170, .797, .131, .046);

    /// <summary>Light in this space to CIE XYZ.</summary>
    public GradeMatrix ToXyz()
    {
        var columns = new GradeMatrix(RedX, GreenX, BlueX, RedY, GreenY, BlueY, 1 - RedX - RedY, 1 - GreenX - GreenY, 1 - BlueX - BlueY);
        const double x = .3127, y = .3290;
        var part = columns.Inverse().Times(new Rgb(x / y, 1, (1 - x - y) / y));
        return columns.Times(new GradeMatrix(part.R, 0, 0, 0, part.G, 0, 0, 0, part.B));
    }

    public GradeMatrix To(GradePrimaries other) => other.ToXyz().Inverse().Times(ToXyz());
}
