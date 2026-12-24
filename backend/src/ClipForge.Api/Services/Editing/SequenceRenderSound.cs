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
    private static string SoundBranch(int input, SequenceSourceStream stream, SequenceItem item, SoundPlacement place, double volume,
        string fades, string mix, string label)
    {
        // Decoder audio PTS can be expressed in samples even when container PTS are in milliseconds.
        var nativeRate = stream.SampleRate!.Value;
        var toNativeSample = new SequenceRate(nativeRate, 1);
        var ticks = new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator);
        var from = toNativeSample.CeilingUnitsAt(ticks.SecondsFor(item.Source!.StartPts));
        var to = toNativeSample.CeilingUnitsAt(ticks.SecondsFor(item.Source.EndPts));
        var decoded = $"[{input}:{stream.Index}]asettb=1/{nativeRate},atrim=start_pts={from}:end_pts={to}," +
            $"asetpts=PTS-({from}),aresample={SampleRate}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo";
        // A treatment of the voice belongs between these two strings: on the sound as it was recorded, before the volume, the fades,
        // the automation and the cut of the window, so that a preview of a stretch goes through the same filters as the whole.
        // The seconds before the item are already decoded and only dropped by the first atrim. A treated item starts that atrim
        // earlier to warm the filters up, ends it later by their delay, and drops both here, so the item keeps its samples in place.
        var placed = $"apad,atrim=end_sample={item.End - item.Start},adelay={place.Lead}S:all=1";
        return $"{decoded},{placed},volume={Num(volume)}{fades}{mix}," +
            $"atrim=start_sample={place.From}:end_sample={place.To},asetpts=N/SR/TB,adelay={place.Offset}S:all=1[{label}]";
    }

    /// <summary>The sum of the bed and the branches, never normalized: the volumes of the document are the real proportions.</summary>
    private static string SoundSum(IReadOnlyList<string> labels, long windowSamples, bool measure) =>
        $"{string.Concat(labels)}amix=inputs={labels.Count}:duration=first:normalize=0:dropout_transition=0," +
        $"atrim=end_sample={windowSamples},asetpts=N/SR/TB{(measure ? ",astats=metadata=0:reset=0" : "")}[audio]";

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
