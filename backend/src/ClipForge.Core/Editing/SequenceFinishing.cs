using System.Collections.ObjectModel;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Core.Color;

namespace ClipForge.Core.Editing;

public sealed record FinishKey(
    [property: JsonRequired] long Frame, [property: JsonRequired] double Value, string Curve = "linear");
public sealed record FinishParameter(double Default, double Min, double Max, string Unit);
public sealed record FinishCrop(double Left = 0, double Top = 0, double Right = 0, double Bottom = 0);
public sealed record FinishTransition(
    [property: JsonRequired] string Kind, [property: JsonRequired] int Frames, string Curve = "ease-in-out");
public sealed record VideoFinish(string Fit = "fit", string Background = "blur",
    FinishCrop? Crop = null, double Blur = 0, FinishTransition? Transition = null,
    IReadOnlyDictionary<string, FinishKey[]>? Keys = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SourceFraming? Framing = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, LiveMotion>? Live = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeDocument? Grade = null);
/// <summary>The voice of a segment wins over the one of its track, whole: the two are never mixed part by part.</summary>
public sealed record AudioFinish(IReadOnlyDictionary<string, FinishKey[]>? Keys = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] VoiceFinish? Voice = null);
public sealed record TrackMix(double Gain = 0, double Pan = 0, bool Muted = false,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] VoiceFinish? Voice = null);
public sealed record FinishType(string Font = "sans", int Size = 64, bool Bold = true, string Color = "#FFFFFF",
    string Align = "center", double Outline = 4, double Shadow = 1, bool Box = false, double Tracking = 0,
    double X = 540, double Y = 1500,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Weight = null);
public sealed record TextFinish(string? Title = null, FinishType? TitleStyle = null, FinishType? CaptionStyle = null,
    IReadOnlyDictionary<string, FinishKey[]>? Keys = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionHighlight? Highlight = null);

public static partial class SequenceFinishing
{
    public const int MaxKeys = 12;
    public const int MaxTransition = 60;
    public const int MaxAnimatedTitle = 300;
    /// <summary>One minute. Each frame of an animated grade has its own colour table, and up to 95 MB of them are on the disk for each second.</summary>
    public const int MaxGradeFrames = 1800;
    /// <summary>The curves whose arithmetic is written in the filter text. <see cref="SequenceCurves"/> has the shaped ones.</summary>
    public static IReadOnlyList<string> Curves { get; } = Array.AsReadOnly(new[] { "hold", "linear", "ease-in", "ease-out", "ease-in-out" });
    public static IReadOnlyList<string> Transitions { get; } = Array.AsReadOnly(new[] { "dissolve", "slide-left", "slide-right", "dip-black", "dip-white" });
    public static IReadOnlyList<string> Fonts { get; } = Array.AsReadOnly(new[] { "sans", "serif", "mono" });
    /// <summary>The weight above bold. Optional: without it a style keeps the regular or bold face it always had.</summary>
    public const string HeavyWeight = "heavy";
    public static IReadOnlyDictionary<string, FinishParameter> Video { get; } = Parameters(new()
    {
        ["x"] = new(0, -1080, 1080, "px"), ["y"] = new(0, -1920, 1920, "px"),
        ["scaleX"] = new(1, .1, 2, "factor"), ["scaleY"] = new(1, .1, 2, "factor"),
        ["anchorX"] = new(.5, 0, 1, "factor"), ["anchorY"] = new(.5, 0, 1, "factor"),
        ["rotation"] = new(0, -180, 180, "deg"), ["opacity"] = new(1, 0, 1, "factor"),
        ["brightness"] = new(0, -.5, .5, "offset"), ["contrast"] = new(1, .5, 2, "factor"),
        ["saturation"] = new(1, 0, 2, "factor")
    });
    /// <summary>The parameters that move the picture on the canvas, all drawn by one filter.</summary>
    public static IReadOnlyList<string> Geometry { get; } = Array.AsReadOnly(new[] { "x", "y", "anchorX", "anchorY", "rotation", "scaleX", "scaleY" });
    public static IReadOnlyList<string> Colors { get; } = Array.AsReadOnly(new[] { "brightness", "contrast", "saturation" });
    public static IReadOnlyDictionary<string, FinishParameter> Audio { get; } = Parameters(new()
    {
        ["gain"] = new(0, -60, 12, "dB"), ["pan"] = new(0, -1, 1, "balance")
    });
    public static IReadOnlyDictionary<string, FinishParameter> Title { get; } = Parameters(new()
    {
        ["x"] = new(540, 0, 1080, "px"), ["y"] = new(420, 0, 1920, "px"), ["opacity"] = new(1, 0, 1, "factor")
    });

    public static IReadOnlyDictionary<string, VideoFinish> VideoPresets { get; } =
        new ReadOnlyDictionary<string, VideoFinish>(new Dictionary<string, VideoFinish>
        {
            ["blurred-fit"] = new(),
            ["full-screen"] = new(Fit: "fill", Background: "black"),
            ["picture-in-picture"] = new(Background: "transparent",
                Keys: new ReadOnlyDictionary<string, FinishKey[]>(new Dictionary<string, FinishKey[]>
                {
                    ["x"] = [new(0, 240)], ["y"] = [new(0, -420)],
                    ["scaleX"] = [new(0, .42)], ["scaleY"] = [new(0, .42)]
                }))
        });
    public static IReadOnlyDictionary<string, FinishType> TextPresets { get; } =
        new ReadOnlyDictionary<string, FinishType>(new Dictionary<string, FinishType>
        {
            ["clean-caption"] = new(), ["safe-title"] = new(Size: 76, X: 450, Y: 420)
        });
    public static IReadOnlyDictionary<string, TrackMix> MixPresets { get; } =
        new ReadOnlyDictionary<string, TrackMix>(new Dictionary<string, TrackMix>
        {
            ["dialogue"] = new(), ["background"] = new(-18)
        });

    /// <param name="geometry">The screen of the sequence; null is the vertical, here and in the validators below.</param>
    public static void Validate(VideoFinish finish, long length, long offset = 0,
        VideoFinish? inherited = null, SequenceGeometry? geometry = null)
    {
        if (finish.Fit is not ("fit" or "fill") || finish.Background is not ("blur" or "black" or "transparent"))
            throw new ArgumentException("Escolha fit/fill e um fundo blur/black/transparent.");
        Range(finish.Blur, 0, 16, "Desfoque em pixels");
        if (finish.Crop is { } crop)
        {
            Range(crop.Left, 0, .9, "Recorte esquerdo");
            Range(crop.Right, 0, .9, "Recorte direito");
            Range(crop.Top, 0, .9, "Recorte superior");
            Range(crop.Bottom, 0, .9, "Recorte inferior");
            if (crop.Left + crop.Right > .9 || crop.Top + crop.Bottom > .9)
                throw new ArgumentException("O recorte deve preservar ao menos 10% de cada dimensão.");
        }
        if (finish.Transition is { Curve: var entering }) SequenceCurves.RequireSimple(entering, "A transição", "ela dura no máximo 2 segundos");
        if (finish.Transition is { } transition &&
            (!Transitions.Contains(transition.Kind) || !Curves.Contains(transition.Curve) ||
             transition.Frames < 2 || transition.Frames > Math.Min(length, MaxTransition)))
            throw new ArgumentException("Transição inválida. Informe tipo, curva e 2 a 60 quadros dentro do trecho.");
        // A trimmed segment keeps the original interpolation knots and advances its clock.
        // Keep that extent editable without extending the original key grid.
        var inheritedEnd = Math.Max(KeyExtent(inherited?.Keys), inherited?.Framing?.Points[^1].Frame + 1 ?? 0);
        var extent = Math.Max(length + offset, Math.Max(inheritedEnd, Grading.KeyExtent(inherited?.Grade)));
        // The clock of a segment stretched at the start begins before zero, and what is put there has a negative frame.
        var first = Math.Min(Math.Min(0, offset), FirstFrame(inherited));
        Validate(finish.Keys, (geometry ?? SequenceGeometry.Vertical).Video, extent, _ => null, first: first);
        // The seven of the geometry become the corners of one filter; the others are an expression each.
        SequenceCurves.RequireShort("Posição, escala e giro", offset, length, Geometry.Select(name => finish.Keys?.GetValueOrDefault(name)).ToArray());
        foreach (var name in Colors.Append("opacity")) SequenceCurves.RequireShort(name, offset, length, finish.Keys?.GetValueOrDefault(name));
        SequenceLive.Validate(finish, geometry ?? SequenceGeometry.Vertical);
        if (finish.Grade is { } grade)
        {
            // Both would correct the same picture, and nobody could say in which order.
            if (Colors.Any(name => finish.Keys?.ContainsKey(name) == true))
                throw EditRefusal.Of(EditRefusal.OldControls, "Use o ajuste de cor (grade) ou brilho, contraste e saturação do trecho, não os dois.");
            Grading.Validate(grade, extent, first: first);
            RequireStillConversions(grade);
            var moving = MovingGrade(grade, offset, length);
            if (moving > MaxGradeFrames)
                throw new ArgumentException(FormattableString.Invariant(
                    $"A cor animada soma até {MaxGradeFrames / 1800} minuto por trecho, e aqui soma {moving / 30d:0} s. Cor parada não conta. Divida o trecho e anime cada parte, ou aproxime os quadros-chave."));
            foreach (var layer in grade.Layers.Where(layer => layer.Enabled && layer.Mask is not null))
                if (SequenceCurves.MovingFrames(offset, length, layer.Mask!.Parts.SelectMany(part => part.Keys?.Values ?? []).ToArray()) is var walked and > GradeMasks.MaxMovingFrames)
                    throw EditRefusal.OfLayer(EditRefusal.MaskMoves, layer.Id, EditRefusal.Say(
                        $"as janelas em movimento somam até {GradeMasks.MaxMovingFrames / 1800} minutos por trecho, e aqui somam {walked / 30d:0} s. Divida o trecho."),
                        ("minutes", GradeMasks.MaxMovingFrames / 1800), ("seconds", Math.Round(walked / 30d)));
        }
        if (finish.Framing is not { } framing) return;
        // Two crops of the same picture would leave the window's size and limits ambiguous.
        if (finish.Crop is { } edges && edges != new FinishCrop())
            throw new ArgumentException("Use o recorte por bordas ou o enquadramento na fonte, não os dois.");
        SequenceFraming.Validate(framing, extent, first);
        SequenceCurves.RequireShort("Enquadramento", offset, length, SequenceFraming.Keys(framing, point => point.X),
            SequenceFraming.Keys(framing, point => point.Y));
    }

    private static long MovingGrade(GradeDocument grade, long offset, long length) =>
        SequenceCurves.MovingFrames(offset, length, grade.Layers.Where(layer => layer.Enabled).SelectMany(layer => layer.Keys?.Values ?? []).ToArray());

    /// <summary>A conversion needs 129 points a side, and one table of them for each frame: a second of video would take 640 MB of disk and five
    /// times its own length to calculate (docs/index.html#cor-render). An adjustment after it moves the same light for a fraction of that.</summary>
    /// <exception cref="ArgumentException">A conversion of the recording has controls that change along the time.</exception>
    public static void RequireStillConversions(GradeDocument grade)
    {
        if (grade.Layers.FirstOrDefault(layer => GradeStages.IsConversion(layer) && Grading.IsAnimated(grade with { Layers = [layer] })) is { } moving)
            throw EditRefusal.OfLayer(EditRefusal.ConversionMoves, moving.Id, $"a conversão da gravação ({moving.Type}) não pode ser animada. Deixe-a parada e anime um ajuste depois dela.");
    }

    /// <param name="length">Frames of the sequence, which are the clock of the keys.</param>
    /// <param name="inherited">The grade already there: its keys may be past the end of a sequence that got shorter.</param>
    internal static void ValidateSequence(GradeDocument grade, long length, GradeDocument? inherited = null)
    {
        Grading.Validate(grade);
        if (Grading.KeyExtent(grade) is var extent && extent > Math.Max(length, Grading.KeyExtent(inherited)))
            throw new ArgumentException($"A animação da cor da sequência vai até o quadro {extent - 1}, e a sequência tem {length} quadros. Traga os quadros-chave para dentro dela.");
        // The recording is converted before anything else, and each segment already has its colour when this one arrives.
        if (grade.Layers.FirstOrDefault(layer => GradeStages.Converts(layer)) is { } conversion)
            throw EditRefusal.OfLayer(EditRefusal.ConversionOnWhole, conversion.Id, "converter a gravação é por trecho. Na cor da sequência inteira, use só ajustes, estilos e LUT criativa.");
        RequireNoMasks(grade);
        if (MovingGrade(grade, 0, Math.Max(length, 1)) is var moving && moving > MaxGradeFrames)
            throw new ArgumentException(FormattableString.Invariant(
                $"A cor animada da sequência soma até {MaxGradeFrames / 1800} minuto, e aqui soma {moving / 30d:0} s. Cor parada não conta. Aproxime os quadros-chave."));
    }

    /// <summary>The place of a mask is a place of the recording, and in the grade of the sequence each segment shows another one.</summary>
    /// <exception cref="ArgumentException">A layer has a mask.</exception>
    public static void RequireNoMasks(GradeDocument grade)
    {
        if (grade.Layers.FirstOrDefault(layer => layer.Mask is not null) is { } masked)
            throw EditRefusal.OfLayer(EditRefusal.MaskOnWhole, masked.Id, "máscara é por trecho, porque o lugar dela é o da gravação de cada um. Na cor da sequência inteira, tire mask.");
    }

    private static long FirstFrame(VideoFinish? finish) => Math.Min(FirstFrame(finish?.Keys), Math.Min(finish?.Framing?.Points[0].Frame ?? 0, Grading.FirstFrame(finish?.Grade)));

    internal static long FirstFrame(IReadOnlyDictionary<string, FinishKey[]>? keys) =>
        Math.Min(0, keys?.Values.Select(points => points[0].Frame).DefaultIfEmpty().Min() ?? 0);

    private static long KeyExtent(IReadOnlyDictionary<string, FinishKey[]>? keys) =>
        keys?.Values.Select(points => points[^1].Frame + 1).DefaultIfEmpty().Max() ?? 0;

    public static void Validate(TextFinish finish, long length, SequenceGeometry? geometry = null)
    {
        if (finish.Title is { } title) ValidateTitle(title);
        if (finish.Title is null && (finish.TitleStyle is not null || finish.Keys is { Count: > 0 }))
            throw new ArgumentException("Informe um título para usar estilo ou animação de título.");
        if (finish.Keys?.Values.Any(keys => keys is { Length: > 1 }) == true && length > MaxAnimatedTitle)
            throw new ArgumentException($"Um título animado pode ocupar até {MaxAnimatedTitle} quadros. Divida o trecho.");
        if (finish.TitleStyle is { } titleStyle) Validate(titleStyle, geometry);
        if (finish.CaptionStyle is { } captionStyle) Validate(captionStyle, geometry);
        if (finish.Highlight is { } highlight) SequenceWordCaptions.Validate(highlight);
        if (finish.Highlight?.Box is not null && finish.CaptionStyle is not { Box: false })
            throw new ArgumentException("A caixa da palavra exige captionStyle, sem o fundo da linha (box): escolha uma caixa ou a outra.");
        Validate(finish.Keys, (geometry ?? SequenceGeometry.Vertical).Title, length, _ => null);
    }

    public static void Validate(AudioFinish finish, long length, long offset = 0, AudioFinish? inherited = null)
    {
        // Like the picture: a trimmed segment keeps its keys and only advances the clock.
        // Sound is computed for every sample: one value for each frame would be heard as steps.
        Validate(finish.Keys, Audio, Math.Max(length + offset, KeyExtent(inherited?.Keys)), _ => "curva com ritmo vale na imagem, não no som",
            first: Math.Min(Math.Min(0, offset), FirstFrame(inherited?.Keys)));
        SequenceVoice.Validate(finish.Voice);
    }

    public static void Validate(TrackMix mix)
    {
        Range(mix.Gain, -60, 12, "Ganho da faixa em dB");
        Range(mix.Pan, -1, 1, "Balanço da faixa");
        SequenceVoice.Validate(mix.Voice);
    }

    public static void Validate(SequenceLoudness loudness)
    {
        if (loudness.TargetLufs is < -36 or > -8 || loudness.ToleranceLufs is < .1m or > 6 || loudness.MaxTruePeakDbtp is < -9 or > -.1m)
            throw new ArgumentException("Use alvo de −36 a −8 LUFS, tolerância de 0,1 a 6 LU e teto de −9 a −0,1 dBTP.");
    }

    internal static void ValidateTitle(string? title)
    {
        if (string.IsNullOrWhiteSpace(title) || title.Length > 200 || title.Any(c => char.IsControl(c) && c is not ('\n' or '\r')))
            throw new ArgumentException("O título deve ter de 1 a 200 caracteres e pode conter quebras de linha.");
    }

    internal static bool IsColor(string? value) => value is not null && Color().IsMatch(value);

    internal static void Validate(FinishType style, SequenceGeometry? geometry = null)
    {
        geometry ??= SequenceGeometry.Vertical;
        if (style.Font is not { Length: >= 1 and <= 60 } || !FontName().IsMatch(style.Font) ||
            !IsColor(style.Color) || style.Align is not ("left" or "center" or "right") ||
            style.Weight is not (null or HeavyWeight))
            throw new ArgumentException("Fonte, peso, cor RGB ou alinhamento inválido.");
        Range(style.Size, 24, 140, "Tamanho em pixels");
        Range(style.Outline, 0, 12, "Contorno em pixels");
        Range(style.Shadow, 0, 12, "Sombra em pixels");
        Range(style.Tracking, -4, 16, "Espaçamento em pixels");
        Range(style.X, 0, geometry.Width, "Posição X em pixels");
        Range(style.Y, 0, geometry.Height, "Posição Y em pixels");
    }

    /// <param name="first">The first frame of the clock.</param>
    /// <param name="simpleOnly">Why a parameter takes only the five simple curves; null when it takes every curve.</param>
    internal static void Validate(IReadOnlyDictionary<string, FinishKey[]>? keys,
        IReadOnlyDictionary<string, FinishParameter> parameters, long length, Func<string, string?> simpleOnly, int most = MaxKeys, long first = 0)
    {
        if (keys is null) return;
        foreach (var (name, points) in keys)
        {
            if (!parameters.TryGetValue(name, out var parameter) || points is not { Length: >= 1 } || points.Length > most)
                throw EditRefusal.Of(EditRefusal.KeysCount, $"Parâmetro desconhecido ou número inválido de quadros-chave: {name}.", ("control", name), ("max", most));
            var previous = first - 1;
            foreach (var point in points)
            {
                if (point is null || point.Frame <= previous || point.Frame >= length)
                    throw EditRefusal.Of(EditRefusal.KeysPlace, $"Quadros-chave de {name} devem ser únicos, crescentes e internos ao trecho.", ("control", name));
                if (SequenceCurves.Shaped(point.Curve) is not null && simpleOnly(name) is { } reason)
                    SequenceCurves.RequireSimple(point.Curve, name, reason);
                Range(point.Value, parameter, name);
                previous = point.Frame;
            }
            SequenceCurves.RequireRange(points, parameter.Min, parameter.Max, name, parameter.Unit);
        }
    }

    // Each key controls the interval to its right. Outside the keys, hold the nearest endpoint.
    public static double Sample(FinishKey[]? keys, double position, double fallback)
    {
        if (keys is not { Length: > 0 }) return fallback;
        for (var i = 1; i < keys.Length; i++)
        {
            var from = keys[i - 1];
            var to = keys[i];
            if (position >= to.Frame) continue;
            var ratio = Math.Clamp((position - from.Frame) / (to.Frame - from.Frame), 0, 1);
            return from.Value + (to.Value - from.Value) * Ease(from, to, ratio);
        }
        return keys[^1].Value;
    }

    private static double Ease(FinishKey from, FinishKey to, double ratio) => from.Curve switch
    {
        "hold" => 0, "ease-in" => ratio * ratio * ratio,
        "ease-out" => 1 - Math.Pow(1 - ratio, 3), "ease-in-out" => ratio * ratio * (3 - 2 * ratio), "linear" => ratio,
        _ => SequenceCurves.Shaped(from.Curve, to.Frame - from.Frame)!.At(ratio)
    };

    internal static IReadOnlyDictionary<string, FinishParameter> Parameters(Dictionary<string, FinishParameter> parameters) =>
        new ReadOnlyDictionary<string, FinishParameter>(parameters);

    internal static void Range(double value, FinishParameter parameter, string name) => Range(value, parameter.Min, parameter.Max, name, parameter.Unit);

    /// <param name="unit">For a screen that shows this control in another scale, such as a part of a whole in percentage.</param>
    /// <param name="axis">Of a point of a curve or of a window.</param>
    internal static void Range(double value, double min, double max, string name, string unit = "", string? axis = null)
    {
        if (!double.IsFinite(value) || value < min || value > max)
            throw EditRefusal.Of(EditRefusal.OutOfRange, EditRefusal.Say($"{name}{(axis is null ? "" : ", " + axis)}: use um valor entre {min} e {max}."),
                [("control", name), ("min", min), ("max", max), .. unit == "" ? [] : new (string, object)[] { ("unit", unit) }, .. axis is null ? [] : new (string, object)[] { ("axis", axis) }]);
    }

    [GeneratedRegex(@"\A[A-Za-z0-9 _-]+\z")] private static partial Regex FontName();
    [GeneratedRegex(@"\A#[0-9A-Fa-f]{6}\z")] private static partial Regex Color();
}
