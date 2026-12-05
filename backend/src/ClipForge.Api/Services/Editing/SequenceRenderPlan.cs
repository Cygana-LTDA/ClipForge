using System.Globalization;
using System.Text;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed record SequenceRenderPlan(SequenceDocument Document, IReadOnlyDictionary<Guid, EditDocument> Edits)
{
    internal const int Width = 1080;
    internal const int Height = 1920;
    internal const int Fps = 30;
    internal const int SampleRate = 48_000;
    internal const int SamplesPerFrame = SampleRate / Fps;

    private EditDocument? Edit(SequenceSegment segment) =>
        segment.EditRevisionId is Guid id ? Edits[id] : null;

    internal CaptionVisualStyle CaptionStyle(SequenceSegment segment) =>
        CaptionStyles.Resolve(Edit(segment)?.Captions.Style, Edit(segment)?.Captions.StyleOptions);

    internal IEnumerable<SequenceTrack> Tracks(string? track, string? item) => Document.Tracks
        .Where(t => track is null || t.Id == track)
        .Select(t => item is null ? t : t with { Items = t.Items.Where(i => i.Id == item).ToArray() });

    internal (IReadOnlyList<string> Arguments, string Graph) Compile(string sourcePath, SequenceReviewSpec spec, string output,
        bool video, bool audio, bool measure, bool image, bool wave)
    {
        var args = new List<string> { "-hide_banner", "-nostdin", "-loglevel", measure ? "info" : "error", "-nostats",
            "-xerror", "-n", "-copyts", "-filter_complex_threads", "2" };
        var graph = new List<string>();
        var segments = Document.Segments.ToDictionary(s => s.Id);
        var streams = Document.Source.Streams.ToDictionary(s => s.Index);
        var assembly = Document.Assembly?.Segments.ToDictionary(s => s.Input.Id);
        var tracks = Tracks(spec.TrackId, spec.ItemId).ToArray();
        var windowFrames = spec.EndFrame - spec.StartFrame;
        var windowSamples = windowFrames * SamplesPerFrame;
        var picture = "base";
        var sound = new List<string> { "[silence]" };
        var inputs = new Dictionary<Guid, int>();
        var nodeIndex = 0;

        if (video)
            graph.Add($"color=c=black:s={Width}x{Height}:r={Fps},trim=end_frame={windowFrames},setsar=1[base]");
        if (audio)
            graph.Add($"anullsrc=r={SampleRate}:cl=stereo,atrim=end_sample={windowSamples},aformat=sample_fmts=fltp[silence]");

        foreach (var track in tracks)
        {
            if (!(video && track.Kind == "video" || audio && track.Kind == "audio")) continue;
            var isVideo = track.Kind == "video";
            var units = isVideo ? 1 : SamplesPerFrame;
            var windowStart = spec.StartFrame * units;
            var windowEnd = spec.EndFrame * units;
            foreach (var item in track.Items.Where(i => i.Start < windowEnd && i.End > windowStart && i.Source is not null))
            {
                var segment = segments[item.SegmentId];
                var range = item.Source!;
                var stream = streams[range.StreamIndex];
                var edit = Edit(segment);
                var localFrom = Math.Max(item.Start, windowStart) - segment.StartFrame * units;
                var localTo = Math.Min(item.End, windowEnd) - segment.StartFrame * units;
                var offset = Math.Max(item.Start, windowStart) - windowStart;
                var lead = item.Start - segment.StartFrame * units;
                var entry = assembly?.GetValueOrDefault(segment.Id);
                var fade = isVideo ? entry?.Video?.Fade : entry?.Audio?.Fade;
                var length = (segment.EndFrame - segment.StartFrame) * units;
                var rate = isVideo ? Fps : SampleRate;
                var fadeIn = fade is not null ? fade.InFrames * units : HistoricalFade(edit?.Audio.FadeInSeconds, rate);
                var fadeOut = fade is not null ? fade.OutFrames * units : HistoricalFade(edit?.Audio.FadeOutSeconds, rate);
                var i = nodeIndex++;
                if (!inputs.TryGetValue(segment.Id, out var input))
                {
                    input = inputs.Count;
                    inputs.Add(segment.Id, input);
                    // Independent decoders avoid unbounded buffering when montage order differs from source order.
                    // Retain preroll around a seek so the CFR sampler can use a predecessor at VFR cuts.
                    args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-noaccurate_seek",
                        "-ss", Num(Math.Max(0, segment.SourceStartSeconds - 2)), "-i", sourcePath]);
                }
                if (isVideo)
                {
                    var layout = edit?.Layout ?? new EditLayout();
                    graph.Add($"[{input}:{stream.Index}]settb={stream.TimeBase.Numerator}/{stream.TimeBase.Denominator}," +
                        $"trim=end_pts={range.EndPts},setpts=PTS-({range.StartPts}),fps=fps={Fps}:start_time=0:round=up," +
                        $"tpad=start={lead}:start_mode=clone:stop={item.End - item.Start}:stop_mode=clone," +
                        $"trim=start_frame={localFrom}:end_frame={localTo},setpts=PTS-STARTPTS,setsar=1,split=2[bg{i}][fg{i}]");
                    graph.Add($"[bg{i}]scale={Width}:{Height}:force_original_aspect_ratio=increase,crop={Width}:{Height},boxblur=20:10[b{i}]");
                    graph.Add($"[fg{i}]crop=iw*{Num(layout.CropWidth)}:ih*{Num(layout.CropHeight)}:iw*{Num(layout.CropX)}:ih*{Num(layout.CropY)}," +
                        $"scale={Width}:{Height}:force_original_aspect_ratio=decrease," +
                        $"scale=trunc(iw*{Num(layout.Scale)}/2)*2:trunc(ih*{Num(layout.Scale)}/2)*2,setsar=1[f{i}]");
                    graph.Add($"[b{i}][f{i}]overlay=(W-w)/2+({Num(layout.PositionX * Width / 2)}):(H-h)/2+({Num(layout.PositionY * Height / 2)})," +
                        $"format=yuva420p{VideoFade(fadeIn, fadeOut, length, localFrom)},setpts=PTS+{offset}[layer{i}]");
                    graph.Add($"[{picture}][layer{i}]overlay=eof_action=pass:repeatlast=0[picture{i}]");
                    picture = $"picture{i}";
                }
                else
                {
                    // Decoder audio PTS can be expressed in samples even when container PTS are in milliseconds.
                    var nativeRate = stream.SampleRate!.Value;
                    var toNativeSample = new SequenceRate(nativeRate, 1);
                    var ticks = new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator);
                    var from = toNativeSample.CeilingUnitsAt(ticks.SecondsFor(range.StartPts));
                    var to = toNativeSample.CeilingUnitsAt(ticks.SecondsFor(range.EndPts));
                    graph.Add($"[{input}:{stream.Index}]asettb=1/{nativeRate},atrim=start_pts={from}:end_pts={to}," +
                        $"asetpts=PTS-({from}),aresample={SampleRate}:async=1:first_pts=0," +
                        $"aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=end_sample={item.End - item.Start}," +
                        $"adelay={lead}S:all=1,volume={Num(edit?.Audio.Volume ?? 1)}{AudioFades(fadeIn, fadeOut, length)}," +
                        $"atrim=start_sample={localFrom}:end_sample={localTo},asetpts=N/SR/TB,adelay={offset}S:all=1[sound{i}]");
                    sound.Add($"[sound{i}]");
                }
            }
        }
        if (video)
        {
            var cues = tracks.Where(t => t.Kind == "captions").SelectMany(t => t.Items)
                .Any(i => i.Start < spec.EndFrame && i.End > spec.StartFrame);
            var captions = cues ? $",setpts=PTS+{spec.StartFrame},subtitles=sequence.ass,setpts=PTS-STARTPTS" : "";
            // A white sentinel closes a black interval at the exclusive EOF. Trim it before encoding.
            var black = measure
                ? $",tpad=stop=1:color=white,blackdetect=d=0:pic_th=0.98:pix_th=0.10,trim=end_frame={windowFrames}" : "";
            graph.Add($"[{picture}]settb=1/{Fps},setpts=N,format=yuv420p{captions}{black}[video]");
        }
        if (audio)
            graph.Add($"{string.Concat(sound)}amix=inputs={sound.Count}:duration=first:normalize=0:dropout_transition=0," +
                $"atrim=end_sample={windowSamples},asetpts=N/SR/TB{(measure ? ",astats=metadata=0:reset=0" : "")}[audio]");
        // With only scaffolds FFmpeg still needs a finite input for filter_complex.
        if (inputs.Count == 0) args.AddRange(["-f", "lavfi", "-i", "nullsrc=size=2x2:rate=1:duration=0.04"]);
        args.AddRange(["-/filter_complex", "sequence.ffgraph"]);
        if (video) args.AddRange(["-map", "[video]"]);
        if (audio) args.AddRange(["-map", "[audio]"]);
        if (image) args.AddRange(["-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1"]);
        else if (wave) args.AddRange(["-c:a", "pcm_s16le"]);
        else args.AddRange(["-c:v", "libx264", "-threads:v", "2", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-fps_mode", "passthrough", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]);
        args.Add(output);
        return (args, string.Join(";\n", graph));

        long HistoricalFade(double? seconds, int rate) =>
            Document.Version == SequenceProjection.Version && seconds is > 0 ? (long)Math.Round(seconds.Value * rate) : 0;
    }

    internal string Captions(SequenceReviewSpec spec)
    {
        var captions = Tracks(spec.TrackId, spec.ItemId).Where(t => t.Kind == "captions").SelectMany(t => t.Items)
            .Where(i => i.Start < spec.EndFrame && i.End > spec.StartFrame).ToArray();
        if (captions.Length == 0) return "";
        var segments = Document.Segments.ToDictionary(s => s.Id);
        var styles = captions.Select(c => c.SegmentId).Distinct().Select((id, index) => (id, name: $"Caption{index}", style: CaptionStyle(segments[id])))
            .ToDictionary(item => item.id);
        var ass = new StringBuilder("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\nWrapStyle: 0\n\n[V4+ Styles]\n")
            .AppendLine("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding");
        foreach (var (_, name, style) in styles.Values)
            ass.AppendLine($"Style: {name},{style.FontName},{style.FontSize},{CaptionStyles.ToAssColor(style.TextColor)},{CaptionStyles.ToAssColor(style.HighlightColor)},&H90000000,&H78000000,-1,0,0,0,100,100,0,0,{Math.Max(1, style.BorderStyle)},{style.Outline},1,2,70,70,{Height - style.PositionY},1");
        ass.AppendLine("\n[Events]").AppendLine("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text");
        foreach (var cue in captions)
        {
            var (_, name, style) = styles[cue.SegmentId];
            var text = style.Uppercase ? cue.Text!.ToUpperInvariant() : cue.Text!;
            // ASS overrides are code. Substitute literal lookalikes before writing cue text to a script.
            text = text.Replace('\\', '＼').Replace('{', '｛').Replace('}', '｝')
                .Replace("\r\n", "\n", StringComparison.Ordinal).Replace('\r', '\n').Replace("\n", "\\N", StringComparison.Ordinal);
            ass.AppendLine($"Dialogue: 0,{AssTime(cue.Start)},{AssTime(cue.End)},{name},,0,0,0,,{text}");
        }
        return ass.ToString();
    }

    private static string AssTime(long frame)
    {
        // Floor both endpoints to ASS centiseconds. Every 30 fps PTS then falls on
        // the correct side of a half-open cue, even when PTS is converted to integer ms.
        var centiseconds = frame * 100 / Fps;
        return FormattableString.Invariant($"{centiseconds / 360000}:{centiseconds / 6000 % 60:00}:{centiseconds / 100 % 60:00}.{centiseconds % 100:00}");
    }

    private static string VideoFade(long fadeIn, long fadeOut, long length, long localFrom)
    {
        if (fadeIn == 0 && fadeOut == 0) return "";
        // Evaluate alpha at the segment's frame, including when a review opens mid-fade.
        var incoming = fadeIn == 0 ? "1" : $"min(1,(N+{localFrom})/{fadeIn})";
        var outgoing = fadeOut == 0 ? "1" : $"min(1,max(0,({length}-N-{localFrom})/{fadeOut}))";
        return $",geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':a='255*{incoming}*{outgoing}'";
    }

    private static string AudioFades(long fadeIn, long fadeOut, long length) =>
        (fadeIn > 0 ? $",afade=t=in:ss=0:ns={fadeIn}" : "") +
        (fadeOut > 0 ? $",afade=t=out:ss={Math.Max(0, length - fadeOut)}:ns={fadeOut}" : "");

    private static string Num(double value) => value.ToString("0.#########", CultureInfo.InvariantCulture);
    private static string Num(decimal value) => value.ToString("0.######", CultureInfo.InvariantCulture);
}
