using ClipForge.Api.Services.Audio;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// The sound half of the graph: a silent bed with the length of the window, one branch per audio item and the sum of them all.
/// Every mode (preview, audio, review and export) compiles the same branches, so what is heard in one is heard in the others.
/// </summary>
internal sealed partial record SequenceRenderPlan
{
    /// <summary>Where an item goes, in samples: its delay inside the segment, the part of the segment the window shows, and the
    /// delay of that part inside the window.</summary>
    private readonly record struct SoundPlacement(long Lead, long From, long To, long Offset);

    private static string SoundBed(long windowSamples) =>
        $"anullsrc=r={SampleRate}:cl=stereo,atrim=end_sample={windowSamples},aformat=sample_fmts=fltp[silence]";

    /// <summary>One audio item, from the decoder to its place in the window.</summary>
    /// <param name="input">The input opened for the segment. It is read from two seconds before the segment, or from the start of
    /// the file when there is less than that.</param>
    /// <param name="fades">Result of <see cref="AudioFades"/>, on the clock of the segment.</param>
    /// <param name="mix">Result of <see cref="Mix"/>, on the clock of the segment.</param>
    /// <param name="voice">The treatment of the voice, or null for the sound as it was recorded.</param>
    /// <param name="clean">The stretch of the cleaned voice that <paramref name="input"/> has in place of the original, or null.</param>
    private string SoundBranch(int input, SequenceSourceStream stream, SequenceItem item, SoundPlacement place, double volume,
        string fades, string mix, string label, VoiceKey? voice = null, CleanStretch? clean = null)
    {
        var (nativeRate, from, to) = NativeSamples(stream, item.Source!);
        // The treatment goes on the sound as it was recorded, before the volume, the fades, the automation and the cut of the window,
        // so that a preview of a stretch goes through the same filters as the whole.
        var decoded = voice is { } key ? TreatedSound(from, to, key) : Decoded(from, to);
        var placed = $"apad,atrim=end_sample={item.End - item.Start},adelay={place.Lead}S:all=1";
        return $"{decoded},{placed},volume={Num(volume)}{fades}{mix}," +
            $"atrim=start_sample={place.From}:end_sample={place.To},asetpts=N/SR/TB,adelay={place.Offset}S:all=1[{label}]";

        string Decoded(long first, long last) => $"[{input}:{stream.Index}]asettb=1/{nativeRate},atrim=start_pts={first}:end_pts={last}," +
            $"asetpts=PTS-({first}),aresample={SampleRate}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo";

        // The item starts earlier in the original, to settle the filters, and ends later, for the ones that look ahead. Both and the
        // delay of the filters are dropped here, so the item keeps its samples in place.
        string TreatedSound(long first, long last, VoiceKey key)
        {
            var level = VoiceLevels?.GetValueOrDefault(key) ?? throw new InvalidOperationException("O tratamento da voz não foi medido antes do render.");
            var treatment = SequenceVoice.Resolve(key.Voice);
            var (start, lead) = TreatedStart(stream, item.Source!);
            var length = item.End - item.Start;
            var skip = lead + SequenceVoiceFilters.Delay(treatment, level);
            // The cleaned voice starts at the same place and has the same length.
            var sound = clean is null ? Decoded(start, last + nativeRate / 10) : CleanedInput(input);
            return $"{sound},apad,atrim=end_sample={skip + length + SequenceVoiceFilters.Flush}," +
                $"{SequenceVoiceFilters.Chain(treatment, level)},atrim=start_sample={skip}:end_sample={skip + length},asetpts=N/SR/TB";
        }
    }

    /// <summary>Where a treated item starts reading, in samples of the original, and how far that is from its first one, at 48 kHz.</summary>
    private static (long Start, long Lead) TreatedStart(SequenceSourceStream stream, SequenceSourceRange range)
    {
        var (rate, first, _) = NativeSamples(stream, range);
        var start = SequenceVoiceFilters.WarmStart(first, stream.StartPts is long pts ? NativeSample(stream, pts) : first, rate);
        // Rounded to the nearest sample: at 44.1 kHz the grid and the item rarely meet, and both halves of a split round alike.
        return (start, ((first - start) * SampleRate + rate / 2) / rate);
    }

    private static string CleanedInput(int input) =>
        $"[{input}:0]asettb=1/{SampleRate},asetpts=N/SR/TB,aformat=sample_fmts=fltp:sample_rates={SampleRate}:channel_layouts=stereo";

    /// <summary>The sum of the bed and the branches, never normalized: the volumes of the document are the real proportions.</summary>
    private static string SoundSum(IReadOnlyList<string> labels, long windowSamples, bool measure) =>
        $"{string.Concat(labels)}amix=inputs={labels.Count}:duration=first:normalize=0:dropout_transition=0," +
        $"atrim=end_sample={windowSamples},asetpts=N/SR/TB{(measure ? $",{PeakMeter}" : "")}[audio]";

    /// <summary>The peak of the mix before the AAC, for the quality control.</summary>
    internal const string PeakMeter = "astats=metadata=0:reset=0";

    private static string AudioFades(long fadeIn, long fadeOut, long length) =>
        (fadeIn > 0 ? $",afade=t=in:ss=0:ns={fadeIn}" : "") +
        (fadeOut > 0 ? $",afade=t=out:ss={Math.Max(0, length - fadeOut)}:ns={fadeOut}" : "");

    private static string Mix(TimedFinish<AudioFinish>? finish, TrackMix? mixer)
    {
        if (mixer?.Muted == true) return ",volume=0";
        var keys = finish?.Settings.Keys;
        if (keys is not { Count: > 0 } && mixer is null) return "";
        var clock = $"n/{SamplesPerFrame}+{finish?.Offset ?? 0}";
        var gain = Expression(keys?.GetValueOrDefault("gain"), clock, 0);
        var pan = Expression(keys?.GetValueOrDefault("pan"), clock, 0);
        var trim = mixer ?? new TrackMix();
        // Evaluate before clipping the review window. n counts samples from the segment start
        // after resampling and delay, so the same PCM sample gets the same gain in every view.
        return $",aeval=exprs='val(0)*pow(10,(({gain})+({Num(trim.Gain)}))/20)*min(1,1-({pan}))*{Num(Math.Min(1, 1 - trim.Pan))}" +
            $"|val(1)*pow(10,(({gain})+({Num(trim.Gain)}))/20)*min(1,1+({pan}))*{Num(Math.Min(1, 1 + trim.Pan))}':c=stereo";
    }
}
