using System.Text.Json.Nodes;
using ClipForge.Core.Audio;

namespace ClipForge.Core.Animation;

/// <summary>
/// One sonified stretch: a DataSound metric from its first frame to the cut. <see cref="Levels"/>
/// holds, per frame of the stretch, the value at the line head normalized to [0, 1] by the Sonify
/// <c>scale</c> (see <see cref="AnimationCompositionSonify.Scales"/>).
/// </summary>
public sealed record AnimationSonifySegment(int StartFrame, int EndFrame, string SceneId, int MetricIndex, string DataRef,
    IReadOnlyList<double> Levels)
{
    /// <summary>The value at the line head in each frame.</summary>
    public IReadOnlyList<double> Values { get; init; } = [];
}

/// <summary>The sound of one frame: the value on the head of the line, its level in the scale and the pitch it gives.</summary>
public sealed record AnimationSonifyTone(int Frame, string SceneId, int MetricIndex, string DataRef, double Value, double Level, double Hz, double Volume);

/// <summary>
/// Sonify (docs/index.html#animacao-audio and #animacao-catalogo, DataSound): a deterministic tone whose pitch follows the
/// DataSound line. Pure: composition in, 48 kHz mono PCM out; no I/O (the API writes the WAV).
/// </summary>
/// <remarks>
/// <para><b>Score.</b> For each metric of a <c>data-sound.metric</c> v1 to v4 scene, or each metric slot of a
/// <c>data-sound.sequence</c> v1 to v4 scene, the level of frame k is <c>(value(head) − domain.min) /
/// (domain.max − domain.min)</c>, with the head, draw progress, hold frames, step look-ahead and Y domain
/// of <c>animation/src/elements/data/line-chart/math.ts</c>. Scale <c>series</c> (default) uses the domain
/// of the metric's last frame, which is the domain of the chart's <c>yScale: "fixed"</c> (the template
/// default), so the pitch follows the value and the head height as drawn on a fixed chart; scale
/// <c>screen</c> uses the <c>yScale: "rescale"</c> domain of frame k, i.e. the head height as drawn on a
/// rescaling chart (a rising series then stays at the top, a flat tone).
/// The TypeScript twin (<c>animation/src/audio/sonify.ts</c>) and this class must produce the same
/// levels: the shared fixture <c>animation/fixtures/sonify/</c> checks both. Changing the chart math
/// or the hold frames changes the frames AND the Sonify of existing revisions.</para>
/// <para><b>Mapping (mode <c>pitch</c>).</b> <c>f = minHz · (maxHz/minHz)^level</c>: equal steps on screen
/// are equal musical intervals. Levels are linearly interpolated between frame starts, sample by sample
/// (1600 samples per frame). This behaviour is INFERRED from the name of the format, not confirmed by
/// listening to the references (still pending, docs/pendencias.md, "Motor de animação"); the parameters live in the
/// document so they can change without a new version.</para>
/// <para><b>Synthesis.</b> Band-limited additive waveform (at most 16 harmonics, faded out between 14
/// and 16 kHz so nothing aliases), phase restarted at every cut, 5 ms fade-in and 10 ms fade-out
/// (smoothstep) at the edges of every stretch so cuts never click, peak 0.5 × volume, rounded to
/// 16-bit. Only <see cref="AnimationDeterministicMath"/> is used, so the PCM is bit-exact everywhere.</para>
/// </remarks>
public static class AnimationSonify
{
    public const int SampleRate = AudioFormat.SampleRate;
    public const int SamplesPerFrame = SampleRate / AnimationTiming.Fps;
    /// <summary>HOLD_FRAMES of data-sound.* v1 (<c>animation/src/templates/data-sound/timing.ts</c>).</summary>
    public const int HoldFrames = 4;
    /// <summary>SCALE_LOOKAHEAD_FRAMES of the step curve (<c>animation/src/elements/data/line-chart/state.ts</c>).</summary>
    public const int StepScaleLookahead = 8;
    public const int FadeInSamples = 240;
    public const int FadeOutSamples = 480;
    public const int MaxHarmonics = 16;
    private const double BandFadeStartHz = 14000;
    private const double BandLimitHz = 16000;
    private const double PeakAmplitude = 0.5;

    /// <summary>
    /// The templates whose scenes are sonified; any other scene is silence. Twin of SONIFIED_TEMPLATES in
    /// <c>animation/src/audio/sonify-templates.ts</c>. v2 (15/12/2026) only changes the default layout, v3 only
    /// the colors and v4 only the zones and the title, so the line, and therefore the score, is the same as v1.
    /// </summary>
    public static readonly IReadOnlyList<AnimationEntryReference> SonifiedTemplates =
        [.. from version in new[] { 1, 2, 3, 4 } from id in new[] { "data-sound.metric", "data-sound.sequence" } select new AnimationEntryReference(id, version)];

    public static bool IsSonifiedTemplate(AnimationEntryReference reference) => SonifiedTemplates.Contains(reference);

    /// <summary>The score of a composition: one segment per DataSound metric, in frame order.</summary>
    public static IReadOnlyList<AnimationSonifySegment> Score(AnimationComposition composition, string scale)
    {
        if (!AnimationCompositionSonify.Scales.Contains(scale))
        {
            throw new ArgumentException($"Escala de Sonify desconhecida: {scale}.", nameof(scale));
        }

        return Score(composition, _ => scale);
    }

    private static List<AnimationSonifySegment> Score(AnimationComposition composition, Func<string, string> scaleOf)
    {
        ArgumentNullException.ThrowIfNull(composition);
        var segments = new List<AnimationSonifySegment>();
        foreach (var scene in composition.Scenes)
        {
            if (scene.Template is not { } template || !IsSonifiedTemplate(template) || scene.Props is not { } props)
            {
                continue;
            }

            var scale = scaleOf(scene.Id);
            if (template.Id == "data-sound.metric")
            {
                segments.Add(Segment(composition, scene, 0, props, scene.StartFrame, scene.DurationFrames, scale));
                continue;
            }

            // data-sound.sequence: the scene is split as MetricSlots does in templates/data-sound/sequence/slots.ts.
            var metrics = props["metrics"] as JsonArray ?? throw new InvalidDataException($"A cena {scene.Id} não tem a lista metrics.");
            for (var k = 0; k < metrics.Count; k++)
            {
                var from = (int)((long)k * scene.DurationFrames / metrics.Count);
                var to = (int)((long)(k + 1) * scene.DurationFrames / metrics.Count);
                var metric = metrics[k] as JsonObject ?? throw new InvalidDataException($"A métrica {k} da cena {scene.Id} não é um objeto.");
                segments.Add(Segment(composition, scene, k, metric, scene.StartFrame + from, to - from, scale));
            }
        }

        return segments;
    }

    /// <summary>The Sonify PCM of the whole document: 16-bit mono, <c>durationFrames × 1600</c> samples.</summary>
    public static short[] Synthesize(AnimationComposition composition)
    {
        ArgumentNullException.ThrowIfNull(composition);
        var sonify = composition.Sonify ?? throw new ArgumentException("A composição não tem Sonify ligado.", nameof(composition));
        return Synthesize(Score(composition, id => sonify.For(id).Scale), sonify, composition.DurationFrames);
    }

    /// <summary>The tone at the start of each frame that has one, to check the sound without hearing it.</summary>
    public static IReadOnlyList<AnimationSonifyTone> Tone(AnimationComposition composition)
    {
        ArgumentNullException.ThrowIfNull(composition);
        var sonify = composition.Sonify ?? throw new ArgumentException("A composição não tem Sonify ligado.", nameof(composition));
        return Score(composition, id => sonify.For(id).Scale).SelectMany(segment =>
        {
            var sound = sonify.For(segment.SceneId);
            return segment.Levels.Select((level, k) => new AnimationSonifyTone(segment.StartFrame + k, segment.SceneId, segment.MetricIndex,
                segment.DataRef, segment.Values[k], level, Hz(sound, level), sound.Volume));
        }).ToList();
    }

    private static double Hz(AnimationCompositionSonify sound, double level) =>
        sound.MinHz * AnimationDeterministicMath.Exp2(level * AnimationDeterministicMath.Log2(sound.MaxHz / sound.MinHz));

    public static short[] Synthesize(IReadOnlyList<AnimationSonifySegment> segments, AnimationCompositionSonify sonify, int durationFrames)
    {
        ArgumentNullException.ThrowIfNull(segments);
        ArgumentNullException.ThrowIfNull(sonify);
        foreach (var sound in new[] { sonify }.Concat(sonify.Scenes?.Select(item => item.Sound) ?? []))
        {
            if (sound.Mode != AnimationCompositionSonify.PitchMode)
            {
                throw new ArgumentException($"Modo de Sonify desconhecido: {sound.Mode}.", nameof(sonify));
            }

            if (!(sound.MinHz > 0) || !(sound.MaxHz > sound.MinHz))
            {
                throw new ArgumentException("A faixa de frequência do Sonify é inválida.", nameof(sonify));
            }
        }

        var pcm = new short[checked(durationFrames * SamplesPerFrame)];
        foreach (var segment in segments)
        {
            var sound = sonify.For(segment.SceneId);
            var harmonics = Harmonics(sound.Waveform);
            var octaves = AnimationDeterministicMath.Log2(sound.MaxHz / sound.MinHz);
            var gain = PeakAmplitude * sound.Volume;
            var frames = segment.EndFrame - segment.StartFrame;
            if (segment.StartFrame < 0 || segment.EndFrame > durationFrames || frames != segment.Levels.Count)
            {
                throw new ArgumentException("Segmento de Sonify fora do documento.", nameof(segments));
            }

            var length = frames * SamplesPerFrame;
            var offset = segment.StartFrame * SamplesPerFrame;
            var phase = 0.0; // restarted at every cut
            for (var j = 0; j < length; j++)
            {
                var frame = j / SamplesPerFrame;
                var t = j % SamplesPerFrame / (double)SamplesPerFrame;
                var current = segment.Levels[frame];
                var next = frame + 1 < frames ? segment.Levels[frame + 1] : current;
                var level = current + (next - current) * t;
                var frequency = sound.MinHz * AnimationDeterministicMath.Exp2(level * octaves);
                var sample = Wave(harmonics, phase, frequency) * gain * Fade(j, length);
                pcm[offset + j] = Quantize(sample);
                phase += frequency / SampleRate;
                phase -= Math.Floor(phase);
            }
        }

        return pcm;
    }

    /// <summary>Levels of one metric: pure function of the series, the curve, the stretch length and the scale.</summary>
    public static double[] Levels(IReadOnlyList<AnimationDataPoint> points, string curve, int durationFrames, string scale) =>
        Track(points, curve, durationFrames, scale).Levels;

    private static (double[] Levels, double[] Values) Track(IReadOnlyList<AnimationDataPoint> points, string curve, int durationFrames, string scale)
    {
        ArgumentNullException.ThrowIfNull(points);
        if (points.Count == 0 || durationFrames < 1)
        {
            throw new ArgumentException("A série precisa de pontos e a métrica de pelo menos um quadro.");
        }

        var step = curve == "step";
        var lookahead = step ? StepScaleLookahead : 0;
        var levels = new double[durationFrames];
        var values = new double[durationFrames];
        var final = scale == AnimationCompositionSonify.RangeScale
            ? (Min: points.Min(point => point.Y), Max: points.Max(point => point.Y))
            : YDomainAt(points, durationFrames - 1, step, durationFrames, HoldFrames, lookahead);
        var screen = scale == AnimationCompositionSonify.ScreenScale;
        for (var frame = 0; frame < durationFrames; frame++)
        {
            var head = HeadX(points, DrawProgress(frame, durationFrames, HoldFrames));
            var value = ValueAt(points, head, step);
            var (min, max) = screen ? YDomainAt(points, frame, step, durationFrames, HoldFrames, lookahead) : final;
            var span = max - min;
            // JavaScript: (max − min) || 1, which also maps NaN to 1.
            if (!(span != 0) || double.IsNaN(span))
            {
                span = 1;
            }

            levels[frame] = Math.Clamp((value - min) / span, 0, 1);
            values[frame] = value;
        }

        return (levels, values);
    }

    private static AnimationSonifySegment Segment(AnimationComposition composition, AnimationCompositionScene scene, int index, JsonObject metric,
        int startFrame, int frames, string scale)
    {
        var dataRef = metric["dataRef"]?.GetValue<string>() ?? throw new InvalidDataException($"A métrica {index} da cena {scene.Id} não tem dataRef.");
        var series = composition.Data.FirstOrDefault(item => item.Id == dataRef)
            ?? throw new InvalidDataException($"A série {dataRef} não está na composição.");
        // curve "series" (the default) uses the curve declared in data[] (shared-props.ts curveOf).
        var curveProp = metric["curve"]?.GetValue<string>() ?? "series";
        var curve = curveProp == "series" ? series.Curve : curveProp;
        var (levels, values) = Track(series.Points, curve, frames, scale);
        return new(startFrame, startFrame + frames, scene.Id, index, dataRef, levels) { Values = values };
    }

    // ---- chart math, ported line by line from animation/src/elements/data/line-chart/math.ts ----

    private static int LastAtOrBefore(IReadOnlyList<AnimationDataPoint> points, double x)
    {
        var lo = 0;
        var hi = points.Count - 1;
        if (x < points[0].X)
        {
            return -1;
        }

        while (lo < hi)
        {
            var mid = (lo + hi + 1) >> 1;
            if (points[mid].X <= x)
            {
                lo = mid;
            }
            else
            {
                hi = mid - 1;
            }
        }

        return lo;
    }

    private static double ValueAt(IReadOnlyList<AnimationDataPoint> points, double x, bool step)
    {
        var i = LastAtOrBefore(points, x);
        if (i < 0)
        {
            return points[0].Y;
        }

        if (i >= points.Count - 1 || step)
        {
            return points[i].Y;
        }

        var (x0, y0) = (points[i].X, points[i].Y);
        var (x1, y1) = (points[i + 1].X, points[i + 1].Y);
        return y0 + (x - x0) / (x1 - x0) * (y1 - y0);
    }

    private static double DrawProgress(int frame, int durationInFrames, int holdFrames)
    {
        var drawFrames = Math.Max(1, durationInFrames - 1 - Math.Max(0, holdFrames));
        return Math.Min(1, Math.Max(0, frame / (double)drawFrames));
    }

    private static double HeadX(IReadOnlyList<AnimationDataPoint> points, double progress)
    {
        var x0 = points[0].X;
        var xN = points[^1].X;
        var p = Math.Min(1, Math.Max(0, progress));
        return p >= 1 ? xN : x0 + p * (xN - x0);
    }

    private static (double Min, double Max) VisibleExtent(IReadOnlyList<AnimationDataPoint> points, double head, bool step)
    {
        var min = double.PositiveInfinity;
        var max = double.NegativeInfinity;
        var last = LastAtOrBefore(points, head);
        for (var i = 0; i <= Math.Max(0, last); i++)
        {
            var y = points[i].Y;
            if (y < min)
            {
                min = y;
            }

            if (y > max)
            {
                max = y;
            }
        }

        var value = ValueAt(points, head, step);
        return (Math.Min(min, value), Math.Max(max, value));
    }

    private static (double Min, double Max) YDomainAt(IReadOnlyList<AnimationDataPoint> points, int frame, bool step, int durationInFrames,
        int holdFrames, int lookahead)
    {
        var lastFrame = durationInFrames - 1;
        var window = Math.Max(0, lookahead);
        var sumMax = 0.0;
        var sumMin = 0.0;
        for (var k = 0; k <= window; k++)
        {
            var f = Math.Min(lastFrame, Math.Max(0, frame + k));
            var head = HeadX(points, DrawProgress(f, durationInFrames, holdFrames));
            var extent = VisibleExtent(points, head, step);
            sumMax += extent.Max;
            sumMin += extent.Min;
        }

        var max = sumMax / (window + 1);
        var min = Math.Min(0, sumMin / (window + 1));
        if (max - min > 0)
        {
            return (min, Math.Max(max, 0));
        }

        var span = Math.Abs(min) > 0 ? Math.Abs(min) : 1;
        return (min, min + span);
    }

    // ---- synthesis ----

    /// <summary>Fourier coefficients (harmonic number, amplitude) of the band-limited waveform.</summary>
    private static (int Number, double Amplitude)[] Harmonics(string waveform)
    {
        var list = new List<(int, double)>();
        for (var h = 1; h <= MaxHarmonics; h++)
        {
            var amplitude = waveform switch
            {
                "sine" => h == 1 ? 1.0 : 0,
                "triangle" => h % 2 == 1 ? 8 / (Math.PI * Math.PI) * ((h - 1) / 2 % 2 == 0 ? 1 : -1) / (h * h) : 0,
                "square" => h % 2 == 1 ? 4 / Math.PI / h : 0,
                "sawtooth" => 2 / Math.PI * (h % 2 == 1 ? 1 : -1) / h,
                _ => throw new ArgumentException($"Forma de onda desconhecida: {waveform}.", nameof(waveform)),
            };
            if (amplitude != 0)
            {
                list.Add((h, amplitude));
            }
        }

        return list.ToArray();
    }

    private static double Wave((int Number, double Amplitude)[] harmonics, double phase, double frequency)
    {
        var sum = 0.0;
        foreach (var (number, amplitude) in harmonics)
        {
            var hz = number * frequency;
            if (hz >= BandLimitHz)
            {
                break; // harmonics are in increasing order
            }

            var weight = hz <= BandFadeStartHz ? 1 : (BandLimitHz - hz) / (BandLimitHz - BandFadeStartHz);
            sum += amplitude * weight * AnimationDeterministicMath.Sin2Pi(number * phase);
        }

        return sum;
    }

    /// <summary>Smoothstep fade-in at the start and fade-out at the end of a stretch (0 on the first and last sample).</summary>
    private static double Fade(int sample, int length)
    {
        var fadeIn = sample < FadeInSamples ? Smooth(sample / (double)FadeInSamples) : 1;
        var remaining = length - 1 - sample;
        var fadeOut = remaining < FadeOutSamples ? Smooth(remaining / (double)FadeOutSamples) : 1;
        return fadeIn * fadeOut;
    }

    private static double Smooth(double t) => t * t * (3 - 2 * t);

    private static short Quantize(double sample)
    {
        var scaled = Math.Round(sample * 32767, MidpointRounding.AwayFromZero);
        return (short)Math.Clamp(scaled, short.MinValue, short.MaxValue);
    }
}
