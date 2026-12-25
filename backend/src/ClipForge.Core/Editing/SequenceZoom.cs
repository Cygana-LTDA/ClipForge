using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

public sealed record ZoomWord([property: JsonRequired] Guid TranscriptRevisionId,
    [property: JsonRequired] string ContentHash, [property: JsonRequired] int Index);
public sealed record ZoomRegion([property: JsonRequired] double X, [property: JsonRequired] double Y,
    [property: JsonRequired] double Width, [property: JsonRequired] double Height);
/// <param name="Curve">Rhythm of the ramp, on the way there and back. Without it, the one of the preset.</param>
public sealed record ZoomSegment([property: JsonRequired] Guid SegmentId, [property: JsonRequired] string Preset,
    long? AtFrame, ZoomWord? Word, [property: JsonRequired] ZoomRegion Region,
    [property: JsonRequired] double Factor, [property: JsonRequired] int RampFrames, long? ReturnFrame,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Curve = null) : AssemblyOperation;
public sealed record ZoomFrames(long? Before, long During, long? After);
public sealed record ZoomPreset(double Factor, int RampFrames, string Curve, bool RequiresReturn = false);

/// <summary>Compiles a screen-space region and editorial timing to ordinary image-finishing keys.</summary>
public static class SequenceZoom
{
    public static IReadOnlyDictionary<string, ZoomPreset> Presets { get; } =
        new System.Collections.ObjectModel.ReadOnlyDictionary<string, ZoomPreset>(new Dictionary<string, ZoomPreset>
        {
            ["in"] = new(1.2, 6, "ease-out"),
            ["out"] = new(.85, 6, "ease-in-out"),
            ["punch-in"] = new(1.3, 0, "hold", RequiresReturn: true),
            ["progressive"] = new(1.2, 18, "linear")
        });

    internal static (VideoFinish Settings, ZoomFrames Frames) Compile(AssemblySegment segment, VideoFinish? inherited,
        ZoomSegment command, long localStart, SequenceGeometry geometry)
    {
        var region = command.Region;
        var factor = command.Factor;
        if (command.Preset is null || !Presets.TryGetValue(command.Preset, out var preset))
            throw new ArgumentException("Escolha um preset de zoom conhecido.");
        if (!double.IsFinite(factor) || factor <= 0 || (command.Preset == "out" ? factor >= 1 : factor <= 1))
            throw new ArgumentException("Informe fator abaixo de 1 para afastar ou acima de 1 para aproximar.");
        if (region is null || !InternalRegion(region.X, region.Width) || !InternalRegion(region.Y, region.Height))
            throw new ArgumentException("A região de interesse deve ter área positiva e caber no quadro.");
        var ramp = command.RampFrames;
        if (preset.RequiresReturn ? ramp != 0 || command.ReturnFrame is null : ramp < 1)
            throw new ArgumentException("Punch-in exige início imediato e quadro de retorno. Os outros presets exigem uma rampa positiva.");
        if (command.Curve is not null && ramp == 0) throw new ArgumentException("Punch-in muda de uma vez e não tem curva. Escolha outro preset ou tire a curva.");
        var curve = command.Curve ?? preset.Curve;
        var localPeak = localStart + ramp;
        if (localStart < 0 || localPeak >= segment.Length)
            throw new ArgumentException("A âncora e o fim da rampa devem ficar dentro do trecho.");
        if (command.ReturnFrame < segment.StartFrame || command.ReturnFrame >= segment.EndFrame)
            throw new ArgumentException("O retorno deve ficar dentro do trecho.");
        var localReturn = command.ReturnFrame - segment.StartFrame;
        if (localReturn is long returning && (returning >= segment.Length || returning - ramp <= localPeak))
            throw new ArgumentException("O retorno deve caber no trecho e deixar ao menos um quadro entre as rampas.");

        var settings = segment.VideoFinish?.Settings ?? inherited ?? new();
        var offset = segment.VideoFinish?.Offset ?? 0;
        var start = offset + localStart;
        var peak = offset + localPeak;
        var end = offset + (localReturn ?? (segment.Length - 1));
        var before = localStart > 0 ? start - 1 : start;
        var keys = new Dictionary<string, FinishKey[]>(settings.Keys ?? new Dictionary<string, FinishKey[]>());
        CompileAxis("x", "scaleX", region.X, region.Width, geometry.Width);
        CompileAxis("y", "scaleY", region.Y, region.Height, geometry.Height);
        var after = localReturn ?? (localPeak + 1 < segment.Length ? localPeak + 1 : (long?)null);
        return (settings with { Keys = keys }, new(localStart > 0 ? localStart - 1 : null, localPeak, after));

        void CompileAxis(string position, string scale, double centre, double size, int canvas)
        {
            var halfZoomed = factor * size / 2;
            if (halfZoomed > .5) throw new ArgumentException("A região de interesse ampliada não cabe no quadro.");
            var targetCentre = Math.Clamp(centre, halfZoomed, 1 - halfZoomed);
            Update(position, baseline => factor * (baseline - (centre - .5) * canvas) + (targetCentre - .5) * canvas);
            Update(scale, baseline => factor * baseline);
        }

        void Update(string parameter, Func<double, double> targetFor)
        {
            var spec = geometry.Video[parameter];
            // The new keys would become part of what repeats.
            if (settings.Live?.GetValueOrDefault(parameter)?.Repeat is not null)
                throw new ArgumentException($"{parameter} já se repete neste trecho. Tire a repetição ou ajuste os quadros-chave manualmente.");
            var original = keys.GetValueOrDefault(parameter) ?? [];
            var baseline = SequenceFinishing.Sample(original, before, spec.Default);
            // An event replaces only a stable part of position or scale. Fitting new keys
            // across an existing curve would change its shape outside the editorial window.
            if (SequenceFinishing.Sample(original, end, spec.Default) != baseline ||
                original.Any(point => point.Frame > before && point.Frame < end && point.Value != baseline) ||
                original.Zip(original.Skip(1)).Any(pair => pair.First.Curve != "hold" &&
                    pair.First.Value != pair.Second.Value && pair.First.Frame < end && pair.Second.Frame > before))
                throw new ArgumentException($"O zoom cruza a animação de {parameter}. Escolha uma janela estável ou ajuste os quadros-chave manualmente.");

            var target = targetFor(baseline);
            if (target == baseline) return;
            // Said here in the words of the request: the check of the keys only knows the names of the finishing.
            if (target < spec.Min || target > spec.Max) throw new ArgumentException(OutOfReach(parameter, baseline, spec));
            var points = original.Where(point => point.Frame < start).ToList();
            if (before < start && (points.Count == 0 || points[^1].Frame != before))
                points.Add(new(before, baseline, "hold"));
            points.Add(ramp == 0 ? new(start, target, "hold") : new(start, baseline, curve));
            if (ramp > 0) points.Add(new(peak, target, "hold"));
            if (localReturn is not null)
            {
                if (ramp > 0) points.Add(new(end - ramp, target, command.Curve ?? "ease-in-out"));
                var continuation = original.LastOrDefault(point => point.Frame <= end)?.Curve ?? "hold";
                points.Add(new(end, baseline, continuation));
            }
            points.AddRange(original.Where(point => point.Frame > end));
            if (points.Count > SequenceFinishing.MaxKeys)
                throw new ArgumentException($"O zoom excede o limite de {SequenceFinishing.MaxKeys} chaves em {parameter}. Edite os quadros-chave ou divida o trecho.");
            keys[parameter] = points.ToArray();
        }
    }

    private static string OutOfReach(string parameter, double baseline, FinishParameter spec) => parameter is "scaleX" or "scaleY"
        ? FormattableString.Invariant($"factor: neste trecho, use um valor entre {Tidy(spec.Min / baseline, up: true)} e {Tidy(spec.Max / baseline, up: false)}.") +
            (baseline == 1 ? "" : FormattableString.Invariant($" O trecho já está com escala {baseline}."))
        : "region: com este fator, a imagem teria de andar além do limite. Use um fator menor ou uma região mais perto do centro.";

    // Rounded to the inside, so that the number of the message is always accepted.
    private static double Tidy(double value, bool up) => (up ? Math.Ceiling(value * 100 - 1e-9) : Math.Floor(value * 100 + 1e-9)) / 100;

    private static bool InternalRegion(double centre, double extent) => double.IsFinite(centre) &&
        double.IsFinite(extent) && extent > 0 && centre >= extent / 2 && centre <= 1 - extent / 2;
}
