using System.Collections.Concurrent;
using ClipForge.Api.Services.Audio;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The measurement of every treated sound of the document. <see cref="Compile"/> refuses to render one without it.</summary>
    internal IReadOnlyDictionary<VoiceKey, VoiceLevel>? VoiceLevels { get; init; }
    /// <summary>The same document with the treatments out: the «before» of the comparison.</summary>
    internal bool WithoutVoice { get; init; }

    /// <summary>Material shorter than this is measured with what is around it: a single word has no silence to show the noise.</summary>
    private const int EnoughSeconds = 10;

    private VoiceKey? VoiceOf(SequenceTrack track, SequenceSegment segment)
    {
        if (WithoutVoice || Document.Assembly is not { } assembly) return null;
        var mix = assembly.Tracks.Single(t => t.Id == track.Id).Mix;
        if (mix?.Muted == true) return null;
        var own = assembly.Segments.FirstOrDefault(s => s.Input.Id == segment.Id)?.AudioFinish?.Settings;
        return SequenceVoice.Of(own, mix) is { } voice ? new(track.Id, voice) : null;
    }

    /// <summary>The treated sound, by measurement. Each group is whole, also when only a window of it will be rendered.</summary>
    internal IReadOnlyDictionary<VoiceKey, SequenceItem[]> Voices(long startFrame = 0, long endFrame = long.MaxValue / SamplesPerFrame,
        string? trackId = null, string? itemId = null)
    {
        var segments = Document.Segments.ToDictionary(s => s.Id);
        return Document.Tracks.Where(track => track.Kind == "audio")
            .SelectMany(track => track.Items.Where(item => item.Source is not null)
                .Select(item => (Key: VoiceOf(track, segments[item.SegmentId]), Item: item)))
            .Where(entry => entry.Key is not null).GroupBy(entry => entry.Key!.Value, entry => entry.Item)
            .Where(group => (trackId is null || group.Key.TrackId == trackId) && group.Any(item => (itemId is null || item.Id == itemId) &&
                item.Start < endFrame * SamplesPerFrame && item.End > startFrame * SamplesPerFrame))
            .ToDictionary(group => group.Key, group => group.ToArray());
    }

    /// <summary>The sound of one group in a row, without what is below the voice, written raw and measured on the way. Each stretch is an
    /// input, so a group with more than <paramref name="most"/> takes several runs, which only read: their files in a row are the sound
    /// that <see cref="MeasuredVoice"/> then measures.</summary>
    internal IReadOnlyList<(IReadOnlyList<string> Arguments, string Graph)> CompileVoice(string sourcePath, IReadOnlyList<SequenceItem> items,
        VoiceTreatment voice, string output, int most)
    {
        var parts = MeasuredParts(items);
        return parts.Count <= most ? [CompileVoice(sourcePath, parts, voice, MeasuredVoice(voice), output)]
            : [.. parts.Chunk(most).Select(some => CompileVoice(sourcePath, some, voice, VoiceSamples, output))];
    }

    private static readonly string VoiceSamples = $"aformat=sample_fmts=flt:sample_rates={SampleRate}:channel_layouts=stereo";
    internal static string MeasuredVoice(VoiceTreatment voice) =>
        SequenceVoiceFilters.Join(SequenceVoiceFilters.LowCut(voice), "ebur128@voice=framelog=quiet", VoiceSamples);

    private (IReadOnlyList<string> Arguments, string Graph) CompileVoice(string sourcePath, IReadOnlyList<MeasuredPart> parts,
        VoiceTreatment voice, string filters, string output)
    {
        var args = new List<string> { "-hide_banner", "-nostdin", "-loglevel", "info", "-nostats", "-xerror", "-n", "-copyts",
            "-filter_complex_threads", "2" };
        var graph = new List<string>();
        for (var i = 0; i < parts.Count; i++)
        {
            var (segment, stream, from, to) = parts[i];
            if (voice.CleanDb is { } limit)
            {
                args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-i", CleanFile(CleanPart(parts[i], limit))]);
                graph.Add($"{CleanedInput(i)}[part{i}]");
                continue;
            }
            args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-noaccurate_seek",
                "-ss", Num(Math.Max(0, segment.SourceStartSeconds - SequenceVoiceFilters.WarmSeconds)), "-i", sourcePath]);
            graph.Add($"[{i}:{stream.Index}]asettb=1/{stream.SampleRate},atrim=start_pts={from}:end_pts={to}," +
                $"asetpts=PTS-STARTPTS,aresample={SampleRate}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo[part{i}]");
        }
        graph.Add(string.Concat(parts.Select((_, i) => $"[part{i}]")) + $"concat=n={parts.Count}:v=0:a=1,{filters}[voice]");
        args.AddRange(["-/filter_complex", "voice.ffgraph", "-map", "[voice]", "-c:a", "pcm_f32le", "-f", "f32le", output]);
        return (args, string.Join(";\n", graph));
    }

    /// <summary>A stretch that is measured, in samples of the original, and the first segment in it.</summary>
    private readonly record struct MeasuredPart(SequenceSegment Segment, SequenceSourceStream Stream, long From, long To);

    private List<MeasuredPart> MeasuredParts(IReadOnlyList<SequenceItem> items)
    {
        var segments = Document.Segments.ToDictionary(s => s.Id);
        var streams = Document.Source.Streams.ToDictionary(s => s.Index);
        var around = items.Sum(item => item.End - item.Start) < EnoughSeconds * SampleRate;
        // Pieces that follow each other in the original are read once: cutting a sentence in two must not change what is measured.
        var parts = new List<MeasuredPart>();
        foreach (var item in items)
        {
            var segment = segments[item.SegmentId];
            var stream = streams[item.Source!.StreamIndex];
            var (rate, from, to) = NativeSamples(stream, item);
            KeptSource.Require(Kept, segment.SourceStartSeconds, segment.SourceEndSeconds);
            var margin = around ? SequenceVoiceFilters.WarmSeconds * rate : 0;
            (from, to) = (from - margin, to + margin);
            if (parts.Count > 0 && parts[^1] is var last && last.Stream.Index == stream.Index && from >= last.From && from <= last.To)
                parts[^1] = last with { To = Math.Max(last.To, to) };
            else
                parts.Add(new(segment, stream, from, to));
        }
        return parts;
    }

    // Decoder audio PTS can be expressed in samples even when container PTS are in milliseconds.
    private (int Rate, long From, long To) NativeSamples(SequenceSourceStream stream, SequenceItem item)
    {
        var rate = stream.SampleRate!.Value;
        var (from, to) = (NativeSample(stream, item.Source!.StartPts), NativeSample(stream, item.Source.EndPts));
        // The PTS of an MKV is a whole millisecond, and a seam on the frame grid is not: each side would start up to 1 ms late, and the sound would jump there.
        // The exact sample is in the document. Only what a montage cut at a seam reads it, so every other document keeps the sound it had.
        if (Document.Assembly?.Segments.FirstOrDefault(entry => entry.Input.Id == item.SegmentId) is { Seams: not null } seamed)
        {
            var exact = new SequenceRate(rate, 1).CeilingUnitsAt(Document.Source.OriginMicroseconds / 1_000_000m + seamed.Input.StartSeconds);
            if (stream.StartPts is long first) exact = Math.Max(exact, NativeSample(stream, first));
            from = Math.Min(from, exact);
        }
        return (rate, from, to);
    }

    private static long NativeSample(SequenceSourceStream stream, long pts) => new SequenceRate(stream.SampleRate!.Value, 1)
        .CeilingUnitsAt(new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator).SecondsFor(pts));
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>Added to the recipe of a mode with sound when the document treats a voice. Bump when the treatment changes.</summary>
    internal const string VoiceRecipe = "/voice-v1";
    private const double MaxVoiceGainDb = 40;
    private const int RememberedVoices = 64;
    /// <summary>Stretches of a voice read in one run, as many as the sound of an export: each one reads the whole index of the original, and Windows takes a command of
    /// some 170. A voice with more takes several runs, and measures the same.</summary>
    internal int VoiceParts { get; init; } = UsualSoundCuts;
    // Whoever adjusts a cut asks for many windows of the same voice, and measuring ten minutes takes several seconds. The same bytes,
    // stretches and treatment always measure the same, so this only saves time.
    private readonly ConcurrentDictionary<string, VoiceLevel> measuredVoices = new();

    /// <summary>Measures each treated group once, over the whole of it, so a preview of a window and the export use the same numbers.</summary>
    internal async Task<SequenceRenderPlan> MeasureVoicesAsync(SequenceRenderPlan plan, long startFrame, long endFrame, string? trackId,
        string? itemId, string source, string work, CancellationToken ct)
    {
        var levels = new Dictionary<VoiceKey, VoiceLevel>();
        foreach (var (key, items) in plan.Voices(startFrame, endFrame, trackId, itemId))
            levels.Add(key, await MeasureVoiceAsync(plan, SequenceVoice.Resolve(key.Voice), items, source, work, ct));
        return levels.Count == 0 ? plan : plan with { VoiceLevels = levels };
    }

    private async Task<VoiceLevel> MeasureVoiceAsync(SequenceRenderPlan plan, VoiceTreatment voice, IReadOnlyList<SequenceItem> items,
        string source, string work, CancellationToken ct)
    {
        // Cutting the lows and cleaning depend on no level.
        if (voice with { LowCutHz = null, CleanDb = null } == new VoiceTreatment(null, null, null, null, null, null)) return VoiceLevel.None;
        const string raw = "voice.f32";
        var path = Path.Combine(work, raw);
        try
        {
            var runs = plan.CompileVoice(source, items, voice, raw, VoiceParts);
            var identity = string.Join('\n', [plan.Document.Source.Sha256, voice.ToString(), .. runs.SelectMany(run => run.Arguments.Prepend(run.Graph))]);
            if (measuredVoices.TryGetValue(identity, out var known)) return known;
            var measured = await MeasureAsync(runs);
            if (measuredVoices.Count >= RememberedVoices) measuredVoices.Clear();
            return measuredVoices[identity] = measured;
        }
        finally { File.Delete(path); }

        async Task<string> ReadAsync(IReadOnlyList<(IReadOnlyList<string> Arguments, string Graph)> runs)
        {
            const string joined = "voice-parts.f32";
            var all = Path.Combine(work, joined);
            try
            {
                foreach (var (arguments, graph) in runs)
                {
                    await File.WriteAllTextAsync(Path.Combine(work, "voice.ffgraph"), graph, ct);
                    var log = (await runner.RunAsync("ffmpeg", arguments, ct, work, TimeSpan.FromHours(1))).StandardError;
                    if (runs.Count == 1) return log;
                    await using (var part = File.OpenRead(path))
                    await using (var end = new FileStream(all, FileMode.Append))
                        await part.CopyToAsync(end, ct);
                    File.Delete(path);
                }
                return (await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-n",
                    "-protocol_whitelist", "file", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", joined,
                    "-af", SequenceRenderPlan.MeasuredVoice(voice), "-c:a", "pcm_f32le", "-f", "f32le", raw], ct, work, TimeSpan.FromHours(1))).StandardError;
            }
            finally { File.Delete(all); }
        }

        async Task<VoiceLevel> MeasureAsync(IReadOnlyList<(IReadOnlyList<string> Arguments, string Graph)> runs)
        {
            var log = await ReadAsync(runs);
            if (Loudness(log, "voice") is not { } loudness) return VoiceLevel.None;
            var input = Math.Round(Math.Clamp(SequenceVoice.WorkingLufs - loudness, -MaxVoiceGainDb, MaxVoiceGainDb), 1);
            var noise = voice.NoiseReductionDb is null ? null : await SequenceVoiceNoise.MeasureAsync(path, ct);
            var level = new VoiceLevel(input, -input, noise?.Select(band => band + input).ToArray());
            var shape = SequenceVoiceFilters.Shape(voice);
            if (shape.Length == 0) return level;
            // What the reduction takes away is noise and does not come back as volume. What the tone and the compression change does.
            var filters = SequenceVoiceFilters.Join(SequenceVoiceFilters.Gain(input), SequenceVoiceFilters.Noise(voice, level),
                "ebur128@middle=framelog=quiet", shape, "ebur128@end=framelog=quiet");
            log = (await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-nostats", "-loglevel", "info", "-filter_threads", "2",
                "-protocol_whitelist", "file", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", raw, "-af", filters, "-f", "null", "-"],
                ct, work, TimeSpan.FromHours(1))).StandardError;
            return Loudness(log, "middle") is { } middle && Loudness(log, "end") is { } end
                ? level with { OutputGainDb = Math.Round(middle - end - input, 1) } : level;
        }
    }

    private static double? Loudness(string log, string meter) => FfmpegLoudness.TryEbur128(log, meter, out var lufs) ? lufs
        : throw new SequenceMediaException("O FFmpeg não mediu o volume da voz.");
}
