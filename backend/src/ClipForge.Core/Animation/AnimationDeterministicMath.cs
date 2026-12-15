namespace ClipForge.Core.Animation;

/// <summary>
/// sin, 2^x and log2 built only from IEEE-754 +, −, ×, ÷ and floor. <see cref="Math.Sin"/>,
/// <see cref="Math.Pow"/> and <see cref="Math.Log2"/> call the C runtime, whose last bit may differ
/// between CPUs, operating systems and .NET versions; the Sonify PCM must be bit-exact for the same
/// composition on any machine (its hash is part of the tests), so it uses these instead. The JIT never
/// contracts <c>a * b + c</c> into a fused multiply-add on its own, so every step rounds the same way.
/// Accuracy (better than 1e-10) is far below the 16-bit PCM step (3e-5).
/// </summary>
internal static class AnimationDeterministicMath
{
    private const double Ln2 = 0.6931471805599453;
    private const double TwoPi = 2 * Math.PI;

    /// <summary>sin(2π·<paramref name="cycles"/>), for any finite argument.</summary>
    public static double Sin2Pi(double cycles)
    {
        var r = cycles - Math.Floor(cycles); // [0, 1)
        if (r >= 0.5)
        {
            r -= 1; // [-0.5, 0.5)
        }

        // Quarter-wave symmetry: sin(π − y) = sin(y), so |r| ≤ 0.25 and |y| ≤ π/2.
        if (r > 0.25)
        {
            r = 0.5 - r;
        }
        else if (r < -0.25)
        {
            r = -0.5 - r;
        }

        var y = TwoPi * r;
        var y2 = y * y;
        // Taylor series to y^15: the remainder is below 7e-12 on [−π/2, π/2].
        return y * (1 + y2 * (-1.0 / 6 + y2 * (1.0 / 120 + y2 * (-1.0 / 5040 + y2 * (1.0 / 362880 +
            y2 * (-1.0 / 39916800 + y2 * (1.0 / 6227020800 + y2 * (-1.0 / 1307674368000))))))));
    }

    /// <summary>2^<paramref name="x"/> for <c>0 ≤ x ≤ 64</c>.</summary>
    public static double Exp2(double x)
    {
        if (x < 0 || x > 64 || !double.IsFinite(x))
        {
            throw new ArgumentOutOfRangeException(nameof(x), x, "Exp2 aceita de 0 a 64.");
        }

        var whole = (int)Math.Floor(x);
        var z = (x - whole) * Ln2; // [0, ln 2)
        // e^z by Taylor to z^17 (remainder below 1e-17), Horner form.
        var result = 1.0;
        for (var n = 17; n >= 1; n--)
        {
            result = 1 + z * result / n;
        }

        for (var i = 0; i < whole; i++)
        {
            result *= 2; // exact
        }

        return result;
    }

    /// <summary>log2(<paramref name="x"/>) for <c>1 ≤ x &lt; 2^64</c>.</summary>
    public static double Log2(double x)
    {
        if (!(x >= 1) || x >= 18446744073709551616.0)
        {
            throw new ArgumentOutOfRangeException(nameof(x), x, "Log2 aceita de 1 a 2^64.");
        }

        var whole = 0;
        var m = x;
        while (m >= 2)
        {
            m /= 2; // exact
            whole++;
        }

        // ln m = 2·atanh(s), s = (m − 1)/(m + 1) in [0, 1/3): the series converges by 1/9 per term.
        var s = (m - 1) / (m + 1);
        var s2 = s * s;
        var term = s;
        var sum = 0.0;
        for (var k = 1; k <= 61; k += 2)
        {
            sum += term / k;
            term *= s2;
        }

        return whole + 2 * sum / Ln2;
    }
}
