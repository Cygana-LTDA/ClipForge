using System.Collections;
using System.Diagnostics.CodeAnalysis;
using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>One colour to another. Coded BT.709 in and out, 0 to 1, but both may pass these ends: only the last step of the picture clips.</summary>
public delegate Rgb GradePixel(Rgb colour);

/// <summary>What a curve does past its first and last points.</summary>
public enum GradeCurveEnds { Extend, Hold, Around }

/// <param name="Neutral">The height that changes nothing; null when that is the diagonal, <c>y = x</c>.</param>
/// <param name="MinGap">The least distance between two points. A table cannot follow a narrower curve (docs/index.html#cor).</param>
/// <param name="MathVersion">The formulas (<see cref="Grading.MathVersion"/>) that last changed what this curve draws. The screen reads it to keep a saved curve with the formulas it
/// was made with and to say so, whichever curve it is.</param>
public sealed record GradeCurveSpec(double MinX, double MaxX, double MinY, double MaxY, double? Neutral, GradeCurveEnds Ends,
    double MinGap, string UnitX, string UnitY, int MathVersion = 1);

/// <param name="Rows">Exact numbers of rows and columns.</param>
public sealed record GradeGridSpec(int Rows, int Columns, double Default, double Min, double Max, string Unit);

/// <param name="Choices">The accepted words; null when the type checks the text by itself in <see cref="GradeLayerType.Validate"/>.</param>
/// <param name="Default">What an absent option means, so that writing it down is the same picture (<see cref="Grading.Signature"/>). Null when it has to be written or when its
/// absence says something of its own.</param>
public sealed record GradeOptionSpec(IReadOnlyList<string>? Choices = null, [property: JsonIgnore] string? Default = null);

/// <param name="MathVersion">The version the document asks for: a type whose formula changed answers to each one.</param>
/// <param name="Asset">Something kept outside the document, by the identity written in it, such as an imported table. Core never opens files.</param>
public sealed record GradeContext(int MathVersion = Grading.MathVersion, Func<string, GradePixel?>? Asset = null);

/// <summary>
/// A kind of layer. To add one: a new file with a class that inherits this one and has a constructor without parameters. Nothing else
/// is edited: the registry finds it, <see cref="Grading.Validate"/> checks the names and limits declared here,
/// <see cref="Grading.Capabilities"/> announces them, and keys, strength, signature and table already work.
/// </summary>
public abstract class GradeLayerType
{
    /// <summary>The <c>type</c> of the document, in English with hyphens.</summary>
    public abstract string Name { get; }
    /// <summary>The numbers in <c>values</c>, which are also the ones that take keys.</summary>
    public virtual IReadOnlyDictionary<string, FinishParameter> Parameters => ReadOnlyDictionary<FinishParameter>.Empty;
    public virtual IReadOnlyDictionary<string, GradeCurveSpec> Curves => ReadOnlyDictionary<GradeCurveSpec>.Empty;
    public virtual IReadOnlyDictionary<string, GradeOptionSpec> Options => ReadOnlyDictionary<GradeOptionSpec>.Empty;
    public virtual IReadOnlyDictionary<string, GradeGridSpec> Grids => ReadOnlyDictionary<GradeGridSpec>.Empty;
    /// <summary>True for a conversion of the recording (HDR, Log), which must come before every layer of another kind.</summary>
    public virtual bool First => false;
    /// <summary>False for a conversion, which is right or wrong and has no half.</summary>
    public virtual bool TakesStrength => true;

    /// <summary>What names and limits cannot say. Everything declared above was checked before.</summary>
    /// <exception cref="ArgumentException">With the reason in Portuguese; the layer is named by the caller.</exception>
    public virtual void Validate(GradeLayer layer) { }

    /// <summary>The colour of one pixel, with everything that does not depend on it computed now. Null when nothing would change.
    /// The layer has no keys, and its strength is applied by the caller. The result is called from several threads.</summary>
    public abstract GradePixel? Compile(GradeLayer layer, GradeContext context);

    protected double Number(GradeLayer layer, string name) => layer.Values is { } values && values.TryGetValue(name, out var value) ? value : Parameters[name].Default;

    /// <summary>Null when the curve is absent or changes nothing.</summary>
    protected GradeCurve? Curve(GradeLayer layer, string name) =>
        layer.Curves?.GetValueOrDefault(name) is { } points && Curves[name] is var spec && Bends(points, spec) ? new GradeCurve(points, spec) : null;

    /// <summary>False when every point of the curve is where nothing changes.</summary>
    internal static bool Bends(GradePoint[] points, GradeCurveSpec spec) => points.Any(point => point.Y != (spec.Neutral ?? point.X));

    private static class ReadOnlyDictionary<T>
    {
        public static readonly IReadOnlyDictionary<string, T> Empty = System.Collections.ObjectModel.ReadOnlyDictionary<string, T>.Empty;
    }
}

/// <summary>The kinds of layer by name.</summary>
public sealed class GradeLayerTypes : IEnumerable<GradeLayerType>
{
    /// <summary>Every kind of this program, found by itself so that two people adding kinds never edit the same line.</summary>
    public static GradeLayerTypes Default { get; } = new(typeof(GradeLayerType).Assembly.GetTypes()
        .Where(type => type.IsSubclassOf(typeof(GradeLayerType)) && !type.IsAbstract).Select(type => (GradeLayerType)Activator.CreateInstance(type)!));

    private readonly SortedDictionary<string, GradeLayerType> types = new(StringComparer.Ordinal);

    public GradeLayerTypes(IEnumerable<GradeLayerType> known)
    {
        foreach (var type in known)
        {
            if (type.Parameters.ContainsKey(Grading.Strength)) throw new InvalidOperationException($"{type.Name}: {Grading.Strength} belongs to every layer.");
            types.Add(type.Name, type);
        }
    }

    public bool TryGet(string? name, [NotNullWhen(true)] out GradeLayerType? type)
    {
        type = null;
        return name is not null && types.TryGetValue(name, out type);
    }

    public IEnumerator<GradeLayerType> GetEnumerator() => types.Values.GetEnumerator();
    IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
}
