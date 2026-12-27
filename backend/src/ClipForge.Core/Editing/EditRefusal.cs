using System.Globalization;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>
/// Why something was refused, as data (docs/index.html#cor-recusas). The message of an exception speaks to who writes the document, and names its fields; a screen
/// has names of its own, and makes its sentence from here. It travels with the exception, whatever its type, so nobody has to catch another one.
/// </summary>
/// <param name="Code">One of the names below. A screen that does not know it shows the message.</param>
/// <param name="Layer">The id of the layer it is about.</param>
/// <param name="Part">The id of the part of the mask, or the name of the effect when there is no layer.</param>
/// <param name="Away">It is about the colour of another project, the one of the reference.</param>
/// <param name="Values">Which control, which limit. Numbers go as they are in the document.</param>
public sealed record EditRefusal(string Code,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Layer = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Part = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Away = false,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, object>? Values = null)
{
    // One line each: frontend/tests/sequenceColorWords.test.ts reads them, and asks the screen for a sentence.
    public const string RequestField = "request-field";
    public const string OutOfRange = "out-of-range";
    public const string CurvePasses = "curve-passes";
    public const string StillAndMoving = "still-and-moving";
    public const string KeysCount = "keys-count";
    public const string KeysPlace = "keys-place";
    public const string TooManyLayers = "too-many-layers";
    public const string LayerMissing = "layer-missing";
    public const string OptionMissing = "option-missing";
    public const string ConversionLate = "conversion-late";
    public const string ConversionTakes = "conversion-takes";
    public const string ConversionMoves = "conversion-moves";
    public const string ConversionOnWhole = "conversion-on-whole";
    public const string CurvePoints = "curve-points";
    public const string CurveEnds = "curve-ends";
    public const string CurveGap = "curve-gap";
    public const string HueFolds = "hue-folds";
    public const string MeshFolds = "mesh-folds";
    public const string ClassicSepia = "classic-sepia";
    public const string LogFormula = "log-formula";
    public const string LutMissing = "lut-missing";
    public const string LutLicense = "lut-license";
    public const string BaseUnderHalation = "base-under-halation";
    public const string BaseAfterMask = "base-after-mask";
    public const string TwoBases = "two-bases";
    public const string LogUnderMask = "log-under-mask";
    public const string MaskParts = "mask-parts";
    public const string MaskStarts = "mask-starts";
    public const string MaskPoints = "mask-points";
    public const string MaskOrder = "mask-order";
    public const string MaskHue = "mask-hue";
    public const string MaskOnWhole = "mask-on-whole";
    public const string MaskMoves = "mask-moves";
    public const string PersonMissing = "person-missing";
    public const string OldControls = "old-controls";
    public const string ReferenceUnconverted = "reference-unconverted";

    private const string Key = "clipforge.refusal";
    // Not asked of the system: the colour program of the vertical ad runs without the cultures (InvariantGlobalization), and there «pt-BR» does not exist.
    private static readonly NumberFormatInfo Brazilian = new() { NumberDecimalSeparator = ",", NumberGroupSeparator = "." };

    /// <summary>The refusal that an exception, or the one that caused it, carries. Null when it only has its message.</summary>
    public static EditRefusal? Find(Exception? error)
    {
        for (; error is not null; error = error.InnerException) if (error.Data[Key] is EditRefusal found) return found;
        return null;
    }

    /// <returns>The same exception, now with its data.</returns>
    public static T With<T>(T error, string code, params (string Name, object Value)[] values) where T : Exception => Put(error, new(code, Values: values.Length == 0 ? null : values.ToDictionary()));

    public static ArgumentException Of(string code, string message, params (string Name, object Value)[] values) => With(new ArgumentException(message), code, values);

    /// <summary>About a layer, which the message calls by its id.</summary>
    public static ArgumentException OfLayer(string code, string layer, string message, params (string Name, object Value)[] values) =>
        Put(new ArgumentException($"Cor, camada {layer}: {message}"), new(code, layer, Values: values.Length == 0 ? null : values.ToDictionary()));

    /// <summary>A field of a request, with a sentence that also reads well without it.</summary>
    public static ArgumentException Field(string field, string sentence) =>
        Of(RequestField, $"{field}: {char.ToLowerInvariant(sentence[0])}{sentence[1..]}", ("field", field), ("sentence", sentence));

    /// <summary>Another message for the same refusal, now with the place where it happened. Without data in <paramref name="cause"/>, only the message goes on.</summary>
    public static T Carry<T>(T error, Exception cause, string? layer = null, string? part = null, bool away = false) where T : Exception =>
        Find(cause) is { } found ? Put(error, found with { Layer = found.Layer ?? layer, Part = found.Part ?? part, Away = found.Away || away }) : error;

    /// <summary>A sentence with its numbers as they are written in Portuguese.</summary>
    internal static string Say(FormattableString sentence) => sentence.ToString(Brazilian);

    private static T Put<T>(T error, EditRefusal refusal) where T : Exception
    {
        error.Data[Key] = refusal;
        return error;
    }
}
