using System.Globalization;
using System.Text;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan(SequenceDocument Document, IReadOnlyDictionary<Guid, EditDocument> Edits,
    SequenceFonts? Fonts = null)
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

    internal FinishType? FinishedCaptionStyle(Guid segmentId) =>
        Document.Assembly?.Segments.FirstOrDefault(s => s.Input.Id == segmentId)?.TextFinish?.Settings.CaptionStyle;

    internal IEnumerable<SequenceTrack> Tracks(string? track, string? item) => Document.Tracks
        .Where(t => track is null || t.Id == track)
        .Select(t => item is null ? t : t with { Items = t.Items.Where(i => i.Id == item).ToArray() });

    internal (IReadOnlyList<string> Arguments, string Graph) Compile(string sourcePath, SequenceReviewSpec spec, string output,
        bool video, bool audio, bool measure, bool image, bool wave, IReadOnlyList<string>? outputArguments = null)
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
            var mix = isVideo ? null : Document.Assembly?.Tracks.Single(t => t.Id == track.Id).Mix;
            var outgoing = isVideo ? track.Items.Where(item => item.Source is not null).ToLookup(item => item.End) : null;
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
                if (isVideo)
                {
                    var transition = entry?.VideoFinish?.Settings.Transition;
                    var previous = spec.ItemId is null ? outgoing![segment.StartFrame].FirstOrDefault() : null;
                    var transitionLength = transition is null ? 0 : Math.Min(localTo, transition.Frames) - localFrom;
                    if (transitionLength > 0)
                    {
                        var dip = transition!.Kind.StartsWith("dip-", StringComparison.Ordinal);
                        if (dip)
                        {
                            var color = transition.Kind == "dip-white" ? "white" : "black";
                            var plate = $"dip{nodeIndex++}";
                            graph.Add($"color=c={color}:s={Width}x{Height}:r={Fps},trim=end_frame={transitionLength},setpts=PTS+{offset}[{plate}]");
                            Overlay(plate);
                        }
                        if (previous is not null)
                        {
                            var last = previous.End - segments[previous.SegmentId].StartFrame - 1;
                            var frozen = VideoLayer(previous, last, last + 1);
                            var plate = $"hold{nodeIndex++}";
                            var alpha = dip ? Alpha($"max(0,1-2*({Progress(transition, $"N+{localFrom}")}))") : "";
                            graph.Add($"[{frozen}]tpad=stop={transitionLength - 1}:stop_mode=clone{alpha},setpts=PTS+{offset}[{plate}]");
                            Overlay(plate);
                        }
                    }
                    var layer = VideoLayer(item, localFrom, localTo, transition);
                    var shifted = $"time{nodeIndex++}";
                    graph.Add($"[{layer}]setpts=PTS+{offset}[{shifted}]");
                    var slide = transition?.Kind switch { "slide-left" => 1, "slide-right" => -1, _ => 0 };
                    var x = slide == 0 ? "0" :
                        $"'{slide * Width}*(1-({Progress(transition!, $"n-1+({spec.StartFrame - segment.StartFrame})")}))'";
                    Overlay(shifted, x);
                }
                else
                {
                    var i = nodeIndex++;
                    var input = InputFor(segment);
                    // Decoder audio PTS can be expressed in samples even when container PTS are in milliseconds.
                    var nativeRate = stream.SampleRate!.Value;
                    var toNativeSample = new SequenceRate(nativeRate, 1);
                    var ticks = new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator);
                    var from = toNativeSample.CeilingUnitsAt(ticks.SecondsFor(range.StartPts));
                    var to = toNativeSample.CeilingUnitsAt(ticks.SecondsFor(range.EndPts));
                    graph.Add($"[{input}:{stream.Index}]asettb=1/{nativeRate},atrim=start_pts={from}:end_pts={to}," +
                        $"asetpts=PTS-({from}),aresample={SampleRate}:async=1:first_pts=0," +
                        $"aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=end_sample={item.End - item.Start}," +
                        $"adelay={lead}S:all=1,volume={Num(edit?.Audio.Volume ?? 1)}{AudioFades(fadeIn, fadeOut, length)}" +
                        $"{Mix(entry?.AudioFinish, mix)}," +
                        $"atrim=start_sample={localFrom}:end_sample={localTo},asetpts=N/SR/TB,adelay={offset}S:all=1[sound{i}]");
                    sound.Add($"[sound{i}]");
                }
            }
        }
        if (video)
        {
            var cues = tracks.Where(t => t.Kind is "captions" or "titles").SelectMany(t => t.Items)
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
        if (outputArguments is not null) args.AddRange(outputArguments);
        else
        {
            if (video) args.AddRange(["-map", "[video]"]);
            if (audio) args.AddRange(["-map", "[audio]"]);
            if (image) args.AddRange(["-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1"]);
            else if (wave) args.AddRange(["-c:a", "pcm_s16le"]);
            else args.AddRange(["-c:v", "libx264", "-threads:v", "2", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-fps_mode", "passthrough", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]);
            args.Add(output);
        }
        return (args, string.Join(";\n", graph));

        int InputFor(SequenceSegment segment)
        {
            if (inputs.TryGetValue(segment.Id, out var input)) return input;
            input = inputs.Count;
            inputs.Add(segment.Id, input);
            // Independent decoders bound buffering when montage order differs from source order.
            // Preroll lets the CFR sampler retain a predecessor at a VFR cut.
            args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-noaccurate_seek",
                "-ss", Num(Math.Max(0, segment.SourceStartSeconds - 2)), "-i", sourcePath]);
            return input;
        }

        string VideoLayer(SequenceItem item, long from, long to, FinishTransition? transition = null)
        {
            var segment = segments[item.SegmentId];
            var edit = Edit(segment);
            var entry = assembly?.GetValueOrDefault(item.SegmentId);
            var range = item.Source!;
            var stream = streams[range.StreamIndex];
            var input = InputFor(segment);
            var i = nodeIndex++;
            var lead = item.Start - segment.StartFrame;
            graph.Add($"[{input}:{stream.Index}]settb={stream.TimeBase.Numerator}/{stream.TimeBase.Denominator}," +
                $"trim=end_pts={range.EndPts},setpts=PTS-({range.StartPts}),fps=fps={Fps}:start_time=0:round=up," +
                $"tpad=start={lead}:start_mode=clone:stop={item.End - item.Start}:stop_mode=clone," +
                $"trim=start_frame={from}:end_frame={to},setpts=PTS-STARTPTS,setsar=1[raw{i}]");
            var fade = entry?.Video?.Fade;
            var incoming = fade?.InFrames ?? HistoricalFade(edit?.Audio.FadeInSeconds, Fps);
            var outgoing = fade?.OutFrames ?? HistoricalFade(edit?.Audio.FadeOutSeconds, Fps);
            var opacity = FadeFactor(incoming, outgoing, segment.EndFrame - segment.StartFrame, from);
            if (transition is { Kind: "dissolve" or "dip-black" or "dip-white" })
            {
                var progress = Progress(transition, $"N+{from}");
                opacity = $"({opacity})*({(transition.Kind == "dissolve" ? progress : $"max(0,2*({progress})-1)")})";
            }
            var layout = edit?.Layout ?? new EditLayout();
            if (entry?.VideoFinish is { } finish)
                FinishVideo(graph, i, finish, from, to, opacity);
            else
            {
                graph.Add($"[raw{i}]split=2[bg{i}][fg{i}]");
                graph.Add($"[bg{i}]scale={Width}:{Height}:force_original_aspect_ratio=increase,crop={Width}:{Height},boxblur=20:10[b{i}]");
                graph.Add($"[fg{i}]crop=iw*{Num(layout.CropWidth)}:ih*{Num(layout.CropHeight)}:iw*{Num(layout.CropX)}:ih*{Num(layout.CropY)}," +
                    $"scale={Width}:{Height}:force_original_aspect_ratio=decrease," +
                    $"scale=trunc(iw*{Num(layout.Scale)}/2)*2:trunc(ih*{Num(layout.Scale)}/2)*2,setsar=1[f{i}]");
                graph.Add($"[b{i}][f{i}]overlay=(W-w)/2+({Num(layout.PositionX * Width / 2)}):(H-h)/2+({Num(layout.PositionY * Height / 2)})," +
                    $"format=yuva420p{Alpha(opacity)}[layer{i}]");
            }
            return $"layer{i}";
        }

        void Overlay(string layer, string x = "0")
        {
            var next = $"picture{nodeIndex++}";
            graph.Add($"[{picture}][{layer}]overlay=x={x}:eof_action=pass:repeatlast=0[{next}]");
            picture = next;
        }

        long HistoricalFade(double? seconds, int rate) =>
            Document.Version == SequenceProjection.Version && seconds is > 0 ? (long)Math.Round(seconds.Value * rate) : 0;
    }

    internal string Captions(SequenceReviewSpec spec)
    {
        var tracks = Tracks(spec.TrackId, spec.ItemId).ToArray();
        var captions = tracks.Where(t => t.Kind == "captions").SelectMany(t => t.Items)
            .Where(i => i.Start < spec.EndFrame && i.End > spec.StartFrame).ToArray();
        var titles = tracks.Where(t => t.Kind == "titles").SelectMany(t => t.Items)
            .Where(i => i.Start < spec.EndFrame && i.End > spec.StartFrame).ToArray();
        if (captions.Length == 0 && titles.Length == 0) return "";
        var segments = Document.Segments.ToDictionary(s => s.Id);
        var finishing = Document.Assembly?.Segments.Where(s => s.TextFinish is not null)
            .ToDictionary(s => s.Input.Id, s => s.TextFinish!);
        var styles = captions.Select(c => c.SegmentId).Distinct().Select((id, index) => (id, name: $"Caption{index}", style: CaptionStyle(segments[id])))
            .ToDictionary(item => item.id);
        var ass = new StringBuilder("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\nWrapStyle: 0\n\n[V4+ Styles]\n")
            .AppendLine("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding");
        foreach (var (id, name, style) in styles.Values)
        {
            if (finishing?.GetValueOrDefault(id)?.Settings.CaptionStyle is { } custom)
                ass.AppendLine(FinishStyle(name, custom, title: false));
            else
                ass.AppendLine($"Style: {name},{style.FontName},{style.FontSize},{CaptionStyles.ToAssColor(style.TextColor)},{CaptionStyles.ToAssColor(style.HighlightColor)},&H90000000,&H78000000,-1,0,0,0,100,100,0,0,{Math.Max(1, style.BorderStyle)},{style.Outline},1,2,70,70,{Height - style.PositionY},1");
        }
        foreach (var title in titles)
            ass.AppendLine(FinishStyle(TitleStyle(title), TypeFor(title), title: true));
        ass.AppendLine("\n[Events]").AppendLine("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text");
        foreach (var cue in captions)
        {
            var (_, name, style) = styles[cue.SegmentId];
            var custom = finishing?.GetValueOrDefault(cue.SegmentId)?.Settings.CaptionStyle;
            var text = custom is null && style.Uppercase ? cue.Text!.ToUpperInvariant() : cue.Text!;
            var position = custom is null ? "" : TextPosition(custom.X, custom.Y, 1);
            AddEvent(0, cue.Start, cue.End, name, position, EscapeText(text));
        }
        foreach (var title in titles)
        {
            var finish = finishing![title.SegmentId];
            var style = TypeFor(title);
            var keys = finish.Settings.Keys;
            var text = EscapeText(title.Text!);
            var name = TitleStyle(title);
            var animated = keys?.Values.Any(points => points.Length > 1) == true;
            var start = Math.Max(title.Start, spec.StartFrame);
            var end = Math.Min(title.End, spec.EndFrame);
            for (var frame = start; frame < end; frame++)
            {
                var clock = finish.Offset + frame - title.Start;
                var x = SequenceFinishing.Sample(keys?.GetValueOrDefault("x"), clock, style.X);
                var y = SequenceFinishing.Sample(keys?.GetValueOrDefault("y"), clock, style.Y);
                var opacity = SequenceFinishing.Sample(keys?.GetValueOrDefault("opacity"), clock, 1);
                AddEvent(1, frame, animated ? frame + 1 : end, name, TextPosition(x, y, opacity), text);
                if (!animated) break;
            }
        }
        return ass.ToString();

        string TitleStyle(SequenceItem title) => $"Title{title.SegmentId:N}";
        FinishType TypeFor(SequenceItem title) =>
            finishing![title.SegmentId].Settings.TitleStyle ?? SequenceFinishing.TextPresets["safe-title"];
        void AddEvent(int layer, long start, long end, string name, string position, string text) =>
            ass.AppendLine($"Dialogue: {layer},{AssTime(start)},{AssTime(end)},{name},,0,0,0,,{position}{text}");
    }

    private string FinishStyle(string name, FinishType style, bool title)
    {
        var font = (Fonts ?? new SequenceFonts()).Resolve(style.Font, style.Bold);
        var align = (style.Align switch { "left" => 1, "right" => 3, _ => 2 }) + (title ? 3 : 0);
        var color = CaptionStyles.ToAssColor(style.Color);
        return $"Style: {name},{font},{style.Size},{color},{color},&H30000000,&H78000000," +
            $"{(style.Bold ? -1 : 0)},0,0,0,100,100,{Num(style.Tracking)},0,{(style.Box ? 3 : 1)}," +
            $"{Num(style.Outline)},{Num(style.Shadow)},{align},70,70,0,1";
    }

    private static string TextPosition(double x, double y, double opacity) =>
        $"{{\\pos({Num(x)},{Num(y)})\\alpha&H{(int)Math.Round((1 - opacity) * 255):X2}&}}";

    // ASS overrides are code. Substitute literal lookalikes before including user text.
    private static string EscapeText(string text) => text.Replace('\\', '＼').Replace('{', '｛').Replace('}', '｝')
        .Replace("\r\n", "\n", StringComparison.Ordinal).Replace('\r', '\n').Replace("\n", "\\N", StringComparison.Ordinal);

    private static string AssTime(long frame)
    {
        // Floor both endpoints to ASS centiseconds. Every 30 fps PTS then falls on
        // the correct side of a half-open cue, even when PTS is converted to integer ms.
        var centiseconds = frame * 100 / Fps;
        return FormattableString.Invariant($"{centiseconds / 360000}:{centiseconds / 6000 % 60:00}:{centiseconds / 100 % 60:00}.{centiseconds % 100:00}");
    }

    private static string FadeFactor(long fadeIn, long fadeOut, long length, long localFrom)
    {
        if (fadeIn == 0 && fadeOut == 0) return "1";
        // Evaluate alpha at the segment's frame, including when a review opens mid-fade.
        var incoming = fadeIn == 0 ? "1" : $"min(1,(N+{localFrom})/{fadeIn})";
        var outgoing = fadeOut == 0 ? "1" : $"min(1,max(0,({length}-N-{localFrom})/{fadeOut}))";
        return $"{incoming}*{outgoing}";
    }

    private static string AudioFades(long fadeIn, long fadeOut, long length) =>
        (fadeIn > 0 ? $",afade=t=in:ss=0:ns={fadeIn}" : "") +
        (fadeOut > 0 ? $",afade=t=out:ss={Math.Max(0, length - fadeOut)}:ns={fadeOut}" : "");

    private static string Num(double value) => value.ToString("0.#########", CultureInfo.InvariantCulture);
    private static string Num(decimal value) => value.ToString("0.######", CultureInfo.InvariantCulture);
}
