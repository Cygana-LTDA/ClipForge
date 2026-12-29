using System.Numerics;
using ClipForge.Core.Audio;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Audio;

/// <summary>
/// The measured side of a treatment: the level the filters are tuned for and the noise of this recording. It is not in the document,
/// because it is a fact of the original and not a decision; every render measures it again and gets the same numbers.
/// </summary>
/// <param name="InputGainDb">Brings the voice to <see cref="SequenceVoice.WorkingLufs"/> before the filters.</param>
/// <param name="OutputGainDb">Takes it back, less what the tone and the compression changed. Turning a treatment on is not a change of mix.</param>
/// <param name="NoiseDb">Noise of the recording in each band of <see cref="SequenceVoiceFilters.NoiseBands"/> after the input gain, as the
/// level of a white noise that would be as strong in that band. Null when there was not enough sound to know.</param>
internal sealed record VoiceLevel(double InputGainDb, double OutputGainDb, IReadOnlyList<double>? NoiseDb)
{
    internal static VoiceLevel None { get; } = new(0, 0, null);
}

/// <summary>Which sound shares one measurement: everything on a track with the same treatment. One gain for all of it, because a gain
/// per segment would be a step in the middle of a sentence split in two.</summary>
internal readonly record struct VoiceKey(string TrackId, VoiceFinish Voice);

/// <summary>The FFmpeg text of a voice treatment (docs/index.html#producao).</summary>
internal static class SequenceVoiceFilters
{
    /// <summary>What <c>afftdn</c> holds back at 48 kHz, in samples: two hops. Measured; a test fails if an FFmpeg changes it.</summary>
    internal const int NoiseDelay = 1200;
    /// <summary>
    /// The treatment always starts on this grid of the original (12.5 ms), in samples at 48 kHz. <c>afftdn</c> works in blocks of this
    /// size: two readings of the same voice whose blocks fall in different places differ by −32 dB, which is heard at a cut; on the
    /// grid they are the same to below −85 dB.
    /// </summary>
    internal const int Grid = 600;
    /// <summary>Read before a segment so that the filters are already settled when it starts. The inputs are opened this early.</summary>
    internal const int WarmSeconds = 2;
    /// <summary>Silence after the last sample, more than any filter holds.</summary>
    internal const int Flush = 2 * NoiseDelay;
    // What the filter accepts around its floor, and the most that the loudest band can be above the quietest.
    private const double BandRange = 24, MaxSpread = 2 * BandRange;
    // The quiet tenth of the time reads 3 to 4 dB below the average of a street noise, and the filter needs 3 dB above the noise to
    // reach the reduction asked for. Known noises under a synthetic voice, 24/12/2026.
    private const double NoiseMarginDb = 7;
    // The end of the original can be at full scale, and a compressor lets the attacks through: the peak rises about 1 dB.
    private const double PeakLimit = .97;

    /// <summary>Centres of the bands of <c>afftdn</c>, in Hz, as FFmpeg computes them.</summary>
    internal static IReadOnlyList<int> NoiseBands { get; } = Bands();

    private static int[] Bands()
    {
        var bands = new int[15];
        bands[0] = 80;
        for (var i = 1; i < bands.Length; i++) bands[i] = (int)Math.Round(1.5 * bands[i - 1] + 5);
        return bands;
    }

    /// <summary>Where to start reading, in samples of the original: on the grid, at most <see cref="WarmSeconds"/> earlier. Before the
    /// first sample of the stream there is only silence, which <c>aresample</c> fills in.</summary>
    internal static long WarmStart(long from, long streamStart, int rate)
    {
        var step = rate / (long)BigInteger.GreatestCommonDivisor(rate, AudioFormat.SampleRate / Grid);
        var earliest = from - (long)WarmSeconds * rate;
        return earliest >= streamStart ? -Floor(-earliest, step) : Floor(streamStart, step);

        static long Floor(long value, long step) => value - ((value % step + step) % step);
    }

    internal static int Delay(VoiceTreatment voice, VoiceLevel level) => Noise(voice, level) is null ? 0 : NoiseDelay;

    /// <summary>What the working level has no part in: below the voice. The level is measured after it, so wind does not count.</summary>
    internal static string LowCut(VoiceTreatment voice) => voice.LowCutHz is { } hz
        // Two sections of a fourth-order Butterworth: 24 dB per octave and flat above the corner.
        ? FormattableString.Invariant($"highpass=f={hz:0.##}:t=q:w=0.541,highpass=f={hz:0.##}:t=q:w=1.307") : "";

    internal static string? Noise(VoiceTreatment voice, VoiceLevel level)
    {
        if (voice.NoiseReductionDb is not { } reduction || level.NoiseDb is not { } noise) return null;
        // The noise of a street falls some 30 dB from the lows to the highs. With the white floor of the vertical ad the filter took
        // 1 dB off it; with the measured shape, what the strength asks for.
        double[] bands;
        double floor;
        var spread = MaxSpread;
        do
        {
            bands = noise.Select(band => Math.Max(band, noise.Max() - spread) + NoiseMarginDb).ToArray();
            // afftdn takes the average out of the bands it is given, so the average has to be the floor: with any other floor the
            // reduction is smaller than the one asked for and what is left of the noise chirps.
            floor = bands.Average();
        } while ((bands.Max() - floor > BandRange || floor - bands.Min() > BandRange) && --spread > 0);
        var shape = string.Join('|', bands.Select(band => FormattableString.Invariant($"{band - floor:0.#}")));
        return FormattableString.Invariant($"afftdn=nr={reduction:0.##}:nf={Math.Clamp(floor, -80, -20):0.##}:nt=c:bn='{shape}':gs=8");
    }

    /// <summary>Tone, «s» and compression, in this order: the presence raises the «s», and the compressor is the last to see the voice.</summary>
    internal static string Shape(VoiceTreatment voice)
    {
        var filters = new List<string>();
        if (voice.BodyDb is { } body) filters.Add(FormattableString.Invariant($"equalizer=f=180:t=q:w=0.9:g={body:0.##}"));
        if (voice.Clarity is { } clarity)
            filters.Add(FormattableString.Invariant(
                $"equalizer=f=300:t=q:w=1:g={clarity.BoxDb:0.##},equalizer=f=3200:t=q:w=1.2:g={clarity.PresenceDb:0.##},highshelf=f=9000:t=q:w=0.7:g={clarity.AirDb:0.##}"));
        if (voice.DeEss is { } hiss) filters.Add(FormattableString.Invariant($"deesser=i={hiss:0.###}:m=0.5:f=0.5"));
        // Above the average of the voice (−20) and with a slow release, unlike the ad (−20 dB, 90 ms): there it evens the words by one
        // decibel for each 1.2 that the street comes up between them; here, for each 1.
        if (voice.CompressRatio is { } ratio)
            filters.Add(FormattableString.Invariant($"acompressor=threshold=-17dB:ratio={ratio:0.##}:attack=6:release=180"));
        return string.Join(',', filters);
    }

    /// <summary>The whole treatment, which delays the sound by <see cref="Delay"/>.</summary>
    internal static string Chain(VoiceTreatment voice, VoiceLevel level) => Join(LowCut(voice), Gain(level.InputGainDb),
        Noise(voice, level), Shape(voice), Gain(level.OutputGainDb),
        FormattableString.Invariant($"alimiter=limit={PeakLimit}:attack=5:release=50:level=disabled:latency=1"));

    internal static string Gain(double db) => db == 0 ? "" : FormattableString.Invariant($"volume={db:0.##}dB");
    internal static string Join(params string?[] filters) => string.Join(',', filters.Where(filter => !string.IsNullOrEmpty(filter)));
}
