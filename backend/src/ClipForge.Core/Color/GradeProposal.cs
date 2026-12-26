using System.Globalization;

namespace ClipForge.Core.Color;

/// <param name="Name">The name the control has in <c>adjust</c>.</param>
/// <param name="Reason">Why, in Portuguese, for the screen.</param>
/// <param name="Confidence">0 to 1: how far the measure supports the number, not how good the picture will look.</param>
public sealed record ProposedControl(string Name, double Value, string Reason, double Confidence);

/// <summary>Numbers for controls that already exist (docs/index.html#cor-automatico). Nothing here is applied: a person takes it, changes it or leaves it.</summary>
/// <param name="Controls">Empty when there is nothing to change or nothing that can be decided; <paramref name="Notes"/> says which of the two.</param>
/// <param name="Notes">What the method could not decide, what it assumed and what it noticed, in Portuguese.</param>
public sealed record GradeProposal(IReadOnlyList<ProposedControl> Controls, IReadOnlyList<string> Notes)
{
    /// <summary>The weakest of the numbers; 0 when there is none.</summary>
    public double Confidence => Controls.Count == 0 ? 0 : Controls.Min(control => control.Confidence);

    /// <summary>The proposal as a layer of <c>clipforge.grade</c>, or null when it has no number.</summary>
    public GradeLayer? ToLayer(string id) => Controls.Count == 0 ? null : new(id, "adjust", Values: Controls.ToDictionary(control => control.Name, control => control.Value));
}

/// <summary>What the three proposals share: the picture a set of controls gives, by the formulas of the layer itself, and the search for the controls that give a wanted one.</summary>
internal static class ProposalSolver
{
    /// <summary>A control of <c>adjust</c> in a search.</summary>
    /// <param name="Unit">A change of about the same size to the eye in every control.</param>
    internal sealed record Knob(string Name, double Neutral, double Least, double Most, double Unit, int Digits);

    internal static readonly Knob Exposure = new("exposure", 0, -2, 2, 1, 2), Temperature = new("temperature", 0, -60, 60, 60, 0), Tint = new("tint", 0, -40, 40, 60, 0),
        Contrast = new("contrast", 1, .7, 1.45, .5, 2), Saturation = new("saturation", 1, .6, 1.6, .7, 2);

    internal static GradePixel Pixel(IEnumerable<(string Name, double Value)> values) =>
        Grading.Compile(new(Grading.Version, Grading.MathVersion, [new("a", "adjust", Values: values.ToDictionary(value => value.Name, value => value.Value))]));

    internal static Oklab Lab(Rgb coded) => GradeSpaces.ToOklab(GradeSpaces.Decode(coded));
    internal static Rgb Coded(Oklab lab) => GradeSpaces.Encode(GradeSpaces.FromOklab(lab));
    internal static double Size(double a, double b) => Math.Sqrt(a * a + b * b);

    internal static string Percent(double part) => (100 * part).ToString("F0", CultureInfo.GetCultureInfo("pt-BR")) + "%";

    /// <summary>The controls with the least sum of squares, from the neutral ones, inside their limits, already rounded to what is shown. Levenberg-Marquardt with
    /// a fixed start and a fixed order: the same question always has the same answer.</summary>
    /// <param name="errors">What is left with these controls, always the same number of values.</param>
    /// <param name="pull">How strongly each control is held at neutral. What the picture does not decide stays there.</param>
    internal static double[] Solve(IReadOnlyList<Knob> knobs, double pull, Func<double[], double[]> errors)
    {
        var count = knobs.Count;
        double[] Values(double[] at) => [.. at.Select((step, i) => knobs[i].Neutral + step * knobs[i].Unit)];
        double[] All(double[] at) => [.. errors(Values(at)), .. at.Select(step => pull * step)];
        static double Sum(double[] values) => values.Sum(value => value * value);

        var place = new double[count];
        var now = All(place);
        var cost = Sum(now);
        var damping = 1e-3;
        for (var turn = 0; turn < 25 && count > 0; turn++)
        {
            const double nudge = 1e-3;
            var slopes = new double[count][];
            for (var i = 0; i < count; i++)
            {
                var next = (double[])place.Clone();
                next[i] += nudge;
                slopes[i] = [.. All(next).Zip(now, (after, before) => (after - before) / nudge)];
            }
            var better = false;
            for (var attempt = 0; attempt < 6 && !better; attempt++)
            {
                var system = new double[count, count + 1];
                for (var i = 0; i < count; i++)
                {
                    for (var j = 0; j < count; j++) system[i, j] = slopes[i].Zip(slopes[j], (a, b) => a * b).Sum() * (i == j ? 1 + damping : 1);
                    system[i, i] += 1e-9;
                    system[i, count] = -slopes[i].Zip(now, (a, b) => a * b).Sum();
                }
                var step = Linear(system);
                double[] next = [.. place.Select((value, i) => Math.Clamp(value + step[i], (knobs[i].Least - knobs[i].Neutral) / knobs[i].Unit, (knobs[i].Most - knobs[i].Neutral) / knobs[i].Unit))];
                var (made, moved) = (All(next), next.Zip(place, (a, b) => Math.Abs(a - b)).Max());
                var total = Sum(made);
                if (total < cost)
                {
                    (place, now, cost, damping, better) = (next, made, total, Math.Max(1e-7, damping / 5), true);
                    if (moved < 1e-4) return Rounded(place);
                }
                else damping *= 8;
            }
            if (!better) break;
        }
        return Rounded(place);

        double[] Rounded(double[] at) => [.. Values(at).Select((value, i) => Math.Round(value, knobs[i].Digits) + 0d)];
    }

    private static double[] Linear(double[,] system)
    {
        var count = system.GetLength(0);
        for (var column = 0; column < count; column++)
        {
            var best = column;
            for (var row = column + 1; row < count; row++) if (Math.Abs(system[row, column]) > Math.Abs(system[best, column])) best = row;
            if (best != column) for (var k = 0; k <= count; k++) (system[column, k], system[best, k]) = (system[best, k], system[column, k]);
            for (var row = 0; row < count; row++)
            {
                if (row == column) continue;
                var part = system[row, column] / system[column, column];
                for (var k = column; k <= count; k++) system[row, k] -= part * system[column, k];
            }
        }
        return [.. Enumerable.Range(0, count).Select(i => system[i, count] / system[i, i])];
    }

    /// <summary>The temperature and tint that turn this colour of light into grey.</summary>
    internal static (double Temperature, double Tint) Neutralise(Rgb coded)
    {
        var found = Solve([Temperature with { Least = -100, Most = 100 }, Tint with { Least = -100, Most = 100 }], .01,
            at => Lab(Pixel([("temperature", at[0]), ("tint", at[1])])(coded)) is var lab ? [100 * lab.A, 100 * lab.B] : []);
        return (found[0], found[1]);
    }
}
