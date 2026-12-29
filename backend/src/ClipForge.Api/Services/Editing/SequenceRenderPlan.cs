using System.Globalization;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Audio;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan(SequenceDocument Document, IReadOnlyDictionary<Guid, EditDocument> Edits,
    SequenceFonts? Fonts = null, SequenceBrollInputs? VisualInputs = null, SequenceGraphicsInputs? GraphicsInputs = null)
{
    /// <summary>What is left of the original after it was released. Null reads the original.</summary>
    internal IReadOnlyList<SourceRange>? Kept { get; init; }

    /// <summary>The screen of the document. What is still drawn only on the vertical one says so with the two constants below.</summary>
    internal SequenceGeometry Geometry => Document.Geometry;
    internal int Width => Geometry.Width;
    internal int Height => Geometry.Height;
    internal const int VerticalWidth = 1080;
    internal const int VerticalHeight = 1920;
    internal const int Fps = 30;
    internal const int SampleRate = AudioFormat.SampleRate;
    internal const int SamplesPerFrame = SampleRate / Fps;

    /// <summary>The picture at the size it is shown, before the shape of its pixels is forgotten. Only the horizontal measures it.</summary>
    private string SquarePixels => Document.Original is { PixelAspect: not null } original ? $"scale={original.Width}:{original.Height}," : "";

    private EditDocument? Edit(SequenceSegment segment) =>
        segment.EditRevisionId is Guid id ? Edits[id] : null;

    internal CaptionVisualStyle CaptionStyle(SequenceSegment segment) =>
        CaptionStyles.Resolve(Edit(segment)?.Captions.Style, Edit(segment)?.Captions.StyleOptions);

    internal FinishType? FinishedCaptionStyle(Guid segmentId) =>
        Document.Assembly?.Segments.FirstOrDefault(s => s.Input.Id == segmentId)?.TextFinish?.Settings.CaptionStyle;

    internal IEnumerable<SequenceTrack> Tracks(string? track, string? item) => Document.Tracks
        .Where(t => track is null || t.Id == track)
        .Select(t => item is null ? t : t with { Items = t.Items.Where(i => i.Id == item).ToArray() });

    /// <param name="grades">Receives the colour tables the graph names. Whoever runs FFmpeg writes them in its folder first
    /// (<see cref="SequenceGrades.WriteAsync"/>); null refuses a segment with a grade.</param>
    /// <param name="draw">With <paramref name="sourceVideo"/>, what is put on the picture as soon as it is decoded. It returns the label of the new one.</param>
    internal (IReadOnlyList<string> Arguments, string Graph) Compile(string sourcePath, SequenceReviewSpec spec, string output,
        bool video, bool audio, bool measure, bool image, bool wave, IReadOnlyList<string>? outputArguments = null,
        bool sourceVideo = false, bool nearWindow = false, ICollection<GradeFile>? grades = null, string pixels = "yuv420p",
        Func<DecodedPicture, string>? draw = null)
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
        var nextInput = 0;
        var nodeIndex = 0;

        if (video && !sourceVideo)
            graph.Add($"color=c=black:s={Width}x{Height}:r={Fps},trim=end_frame={windowFrames},setsar=1[base]");
        if (audio)
            graph.Add(SoundBed(windowSamples));

        // The tracks with a picture of the original: the B-roll, the graphics and the texts are laid over the grain of the last one, and have none.
        var filmed = tracks.Where(track => track.Kind == "video" && track.Id != SequenceBroll.TrackId && track.Id != SequenceGraphics.TrackId).ToArray();

        foreach (var track in tracks)
        {
            // Graphics (v5) carry no audio and no source PTS; they only exist in the composed picture.
            if (track.Id == SequenceGraphics.TrackId)
            {
                if (video && !sourceVideo) OverlayGraphics(track);
                continue;
            }
            if (!(video && track.Kind == "video" || audio && track.Kind == "audio")) continue;
            if (track.Id == SequenceBroll.TrackId)
            {
                if (!sourceVideo) OverlayBroll(track);
                continue;
            }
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
                    if (sourceVideo)
                    {
                        // Use the identical PTS/CFR sampler before the editorial crop. A face
                        // missing from the composed pixels may still be present at the source.
                        if (picture != "base" || item.Id != spec.ItemId || localTo - localFrom != windowFrames)
                            throw new InvalidOperationException("A amostra de origem exige um único item de vídeo cobrindo a janela.");
                        picture = DecodeVideo(item, localFrom, localTo, nodeIndex++);
                        if (draw is not null) picture = draw(new(graph, picture, Open, () => PersonCut.Draw(People, graph, item, streams, segment, localFrom, localTo, Sampled(item, localFrom, localTo), Open)));
                        continue;
                    }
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
                            var frozen = VideoLayer(previous, last, last + 1, held: true);
                            var holding = nodeIndex++;
                            var plate = $"hold{holding}";
                            // The frozen frame belongs to the previous segment, which may be see-through on its own.
                            Fade(graph, holding, $"[{frozen}]tpad=stop={transitionLength - 1}:stop_mode=clone",
                                dip ? $"max(0,1-2*({Progress(transition, $"N+{localFrom}")}))" : "1", transitionLength,
                                FadesFast(entry), translucent: true, $",setpts=PTS+{offset}[{plate}]");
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
                    var label = $"sound{nodeIndex++}";
                    var voice = VoiceOf(track, segment);
                    CleanStretch? clean = voice is { } key && SequenceVoice.Resolve(key.Voice).CleanDb is { } limit
                        ? CleanItem(item, segment, stream, limit) : null;
                    graph.Add(SoundBranch(clean is { } stretch ? CleanInputFor(stretch) : InputFor(segment), stream, item, new(lead, localFrom, localTo, offset), edit?.Audio.Volume ?? 1,
                        AudioFades(fadeIn, fadeOut, length), Mix(entry?.AudioFinish, mix), label, voice, clean));
                    sound.Add($"[{label}]");
                }
            }
            if (ReferenceEquals(track, filmed.LastOrDefault()) && !sourceVideo && SequenceGrades.Of(Document).Any(GradeEffects.Grains))
            {
                args[args.IndexOf("-filter_complex_threads") + 1] = "4";
                picture = Grades.Grained(graph, picture, Document, Uppermost(filmed, spec), spec, grades, Open);
            }
        }
        if (video)
        {
            var cues = !sourceVideo && tracks.Where(t => t.Kind is "captions" or "titles").SelectMany(t => t.Items)
                .Any(i => i.Start < spec.EndFrame && i.End > spec.StartFrame);
            var words = cues && Text(spec).Events.Any(item => item.Words is not null) ? $"subtitles={WordsFile}," : "";
            var captions = cues ? $",setpts=PTS+{spec.StartFrame},{words}subtitles={TextFile},setpts=PTS-STARTPTS" : "";
            var black = measure ? BlackMeter(windowFrames) : "";
            graph.Add($"[{picture}]settb=1/{Fps},setpts=N,{(FullRange && pixels.Length > 0 ? "scale=out_range=tv," : "")}{(pixels.Length > 0 ? $"format={pixels}" : "null")}{captions}{black}[video]");
        }
        var music = audio ? MusicBranch(spec, args, ref nextInput) : null;
        if (music is not null)
        {
            graph.Add(music);
            sound.Add("[music]");
        }
        if (audio)
            graph.Add(SoundSum(sound, windowSamples, measure));
        // With only scaffolds FFmpeg still needs a finite input for filter_complex.
        if (nextInput == 0) args.AddRange(["-f", "lavfi", "-i", "nullsrc=size=2x2:rate=1:duration=0.04"]);
        args.AddRange(["-/filter_complex", "sequence.ffgraph"]);
        if (outputArguments is not null) args.AddRange(outputArguments);
        else
        {
            if (video) args.AddRange(["-map", "[video]"]);
            if (audio) args.AddRange(["-map", "[audio]"]);
            if (image) args.AddRange(["-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1"]);
            else if (wave) args.AddRange(["-c:a", "pcm_s16le"]);
            else args.AddRange([.. PictureCodec, .. SoundCodec(music is not null), "-movflags", "+faststart"]);
            args.Add(output);
        }
        return (args, string.Join(";\n", graph));

        int InputFor(SequenceSegment segment)
        {
            if (inputs.TryGetValue(segment.Id, out var input)) return input;
            // The graph counts by the time of the original, so each frame keeps its place wherever the file is opened.
            input = OpenOriginal(segment, nearWindow ? Math.Max(0, spec.StartFrame - segment.StartFrame) : 0);
            inputs.Add(segment.Id, input);
            return input;
        }

        int OpenOriginal(SequenceSegment segment, long frame)
        {
            Sources.KeptSource.Require(Kept, segment.SourceStartSeconds, segment.SourceEndSeconds);
            // Independent decoders bound buffering when montage order differs from source order.
            // Preroll lets the CFR sampler retain a predecessor at a VFR cut.
            args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-noaccurate_seek",
                "-ss", Num(Math.Max(0, segment.SourceStartSeconds + frame / (decimal)Fps - 2)), "-i", sourcePath]);
            return nextInput++;
        }

        int Open(string[] input)
        {
            args.AddRange(input);
            return nextInput++;
        }

        int CleanInputFor(CleanStretch stretch)
        {
            args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-i", CleanFile(stretch)]);
            return nextInput++;
        }

        string DecodeVideo(SequenceItem item, long from, long to, int i, bool held = false)
        {
            var segment = segments[item.SegmentId];
            var range = item.Source!;
            // A held frame is asked for before the segment it belongs to is drawn. From the same input, FFmpeg would read that segment
            // to its end and keep every decoded frame of it, at the size of the original, until each one was drawn.
            var input = held ? OpenOriginal(segment, from) : InputFor(segment);
            graph.Add($"[{input}:{range.StreamIndex}]{Sampled(item, from, to)},{SquarePixels}setsar=1[raw{i}]");
            return $"raw{i}";
        }

        // The frames of the original that a segment shows, by their times. The cut-out of the person passes by here too, and stays with the picture.
        string Sampled(SequenceItem item, long from, long to)
        {
            var range = item.Source!;
            var stream = streams[range.StreamIndex];
            return $"settb={stream.TimeBase.Numerator}/{stream.TimeBase.Denominator}," +
                $"trim=end_pts={range.EndPts},setpts=PTS-({range.StartPts}),fps=fps={Fps}:start_time=0:round=up," +
                $"tpad=start={item.Start - segments[item.SegmentId].StartFrame}:start_mode=clone:stop={item.End - item.Start}:stop_mode=clone," +
                $"trim=start_frame={from}:end_frame={to},setpts=PTS-STARTPTS";
        }

        string VideoLayer(SequenceItem item, long from, long to, FinishTransition? transition = null, bool held = false)
        {
            var segment = segments[item.SegmentId];
            var edit = Edit(segment);
            var entry = assembly?.GetValueOrDefault(item.SegmentId);
            var i = nodeIndex++;
            DecodeVideo(item, from, to, i, held);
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
            var lying = SequenceHorizontal.Is(Document.Format);
            // A cut saved in full screen has the same composition as the fill/black finishing.
            var finish = entry?.VideoFinish ?? (lying ? Unfinished(edit) : edit?.Appearance is { FillsScreen: true }
                ? new TimedFinish<VideoFinish>(SequenceService.CutFraming(layout, edit.Appearance)) : null);
            var (source, tone) = ($"raw{i}", finish is null ? "" : Tone(finish, from, to));
            var colours = new List<(GradeDocument Grade, long Clock)>();
            if (SequenceGrades.Acts(finish?.Settings.Grade)) colours.Add((finish!.Settings.Grade!, finish.Offset + from));
            if (SequenceGrades.Acts(Document.Assembly?.Grade))
            {
                // Brightness, contrast and saturation are colour of the segment too, and the one of the sequence comes after it.
                if (tone.Length > 0)
                {
                    graph.Add($"[{source}]{tone[1..]}[toned{i}]");
                    (source, tone) = ($"toned{i}", "");
                }
                colours.Add((Document.Assembly!.Grade!, segment.StartFrame + from));
            }
            if (colours.Count > 0)
            {
                // Going to RGB and back is most of the cost of a grade, and it divides well: 4K with a grade takes 15 to 17% longer than without
                // one, and 22 to 28% with two threads. The pixels are the same with any number (docs/index.html#cor-render).
                args[args.IndexOf("-filter_complex_threads") + 1] = "4";
                source = Grades.Graded(graph, i, source, colours, to - from, grades, Open, () => PersonCut.Draw(People, graph, item, streams, segment, from, to, Sampled(item, from, to), Open));
            }
            else if (Marks is { Converted: true } marks)
            {
                graph.Add($"[{source}]{GradeGraph.Rgb},{marks.Back}[graded{i}]");
                source = $"graded{i}";
            }
            if (finish is not null) FinishVideo(graph, i, source, finish, from, to, opacity, FadesFast(entry), tone);
            else if (lying)
                // The original has the shape of the screen, give or take a few lines of coding, or somebody chose to fill it
                // (SequenceHorizontalPicture.Original): no blurred copy behind and no bars.
                Fade(graph, i, $"[{source}]scale={Width}:{Height}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={Width}:{Height}," +
                    "setsar=1,format=yuva420p", opacity, to - from, FadesFast(entry), translucent: false, $"[layer{i}]");
            else
            {
                graph.Add($"[{source}]split=2[bg{i}][fg{i}]");
                graph.Add($"[bg{i}]scale={Width}:{Height}:force_original_aspect_ratio=increase,crop={Width}:{Height},{HiddenBackground.Blur(Covers(layout))}[b{i}]");
                graph.Add($"[fg{i}]crop=iw*{Num(layout.CropWidth)}:ih*{Num(layout.CropHeight)}:iw*{Num(layout.CropX)}:ih*{Num(layout.CropY)}," +
                    $"scale={Width}:{Height}:force_original_aspect_ratio=decrease," +
                    $"scale=trunc(iw*{Num(layout.Scale)}/2)*2:trunc(ih*{Num(layout.Scale)}/2)*2,setsar=1[f{i}]");
                Fade(graph, i, $"[b{i}][f{i}]overlay=(W-w)/2+({Num(layout.PositionX * Width / 2)}):(H-h)/2+({Num(layout.PositionY * Height / 2)})," +
                    "format=yuva420p", opacity, to - from, FadesFast(entry), translucent: false, $"[layer{i}]");
            }
            return $"layer{i}";
        }

        // Null when the picture simply fills the screen, which needs no composition.
        TimedFinish<VideoFinish>? Unfinished(EditDocument? edit) =>
            SequenceService.SegmentFraming(edit, Document) is var framing && framing is { Fit: "fill", Crop: null, Keys: null } ? null : new(framing);

        void Overlay(string layer, string x = "0", string enable = "")
        {
            var next = $"picture{nodeIndex++}";
            graph.Add($"[{picture}][{layer}]overlay=x={x}:eof_action=pass:repeatlast=0{enable}[{next}]");
            picture = next;
        }

        void OverlayBroll(SequenceTrack track)
        {
            var placements = Document.Broll!.Items.ToDictionary(item => item.Id);
            foreach (var item in track.Items.Where(item => item.Start < spec.EndFrame && item.End > spec.StartFrame))
            {
                var from = Math.Max(item.Start, spec.StartFrame);
                var to = Math.Min(item.End, spec.EndFrame);
                var offset = from - spec.StartFrame;
                var length = to - from;
                var (media, picture) = (placements[item.SegmentId].Asset.Media, placements[item.SegmentId].Picture);
                var path = VisualInputs!.PathFor(media);
                var input = nextInput++;
                var layer = $"broll{nodeIndex++}";
                args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-f", media.Extension switch
                {
                    "mp4" => "mov", "jpg" => "jpeg_pipe", "png" => "png_pipe", "webp" => "webp_pipe",
                    _ => throw new InvalidOperationException("Extensão de B-roll inválida.")
                }]);
                if (media.Extension == "mp4") args.AddRange(["-enable_drefs", "0"]);
                args.AddRange(["-i", path]);
                var sample = media.Extension == "mp4"
                    ? $"setpts=PTS-STARTPTS,fps=fps={Fps}:start_time=0:round=up,tpad=stop=1:stop_mode=clone," +
                        $"trim=start_frame={from - item.Start}:end_frame={to - item.Start}"
                    : $"trim=end_frame=1,settb=1/{Fps},setpts=0,tpad=stop={length - 1}:stop_mode=clone,trim=end_frame={length}";
                // Normalize the layer clock before framesync. The half-frame margins make the
                // [start,end) decision independent of rounding at rational timestamp boundaries.
                var enable = $":enable='between(t,({offset}-0.5)/{Fps},({offset + length}-0.5)/{Fps})'";
                var filled = $"scale={Width}:{Height}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={Width}:{Height}";
                var whole = $"scale={Width}:{Height}:force_original_aspect_ratio=decrease:force_divisible_by=2";
                var clock = $"setsar=1,format=yuv420p,settb=1/{Fps},setpts=N+{offset}[{layer}]";
                if (picture is { Fit: "fit", Background: "blur" })
                {
                    graph.Add($"[{input}:V:0]{sample},split=2[{layer}back][{layer}front]");
                    graph.Add($"[{layer}back]{filled},{HiddenBackground.Blur(hidden: false)}[{layer}blur]");
                    graph.Add($"[{layer}front]{whole}[{layer}whole]");
                    graph.Add($"[{layer}blur][{layer}whole]overlay=x=(W-w)/2:y=(H-h)/2,{clock}");
                }
                else if (picture is { Fit: "fit" }) graph.Add($"[{input}:V:0]{sample},{whole},pad={Width}:{Height}:(ow-iw)/2:(oh-ih)/2:color=black,{clock}");
                else graph.Add($"[{input}:V:0]{sample},{filled},{clock}");
                Overlay(layer, enable: enable);
            }
        }

        void OverlayGraphics(SequenceTrack track)
        {
            var items = Document.Graphics!.Items.ToDictionary(item => item.Id);
            foreach (var entry in track.Items.Where(entry => entry.Start < spec.EndFrame && entry.End > spec.StartFrame))
            {
                var item = items[entry.SegmentId];
                var from = Math.Max(entry.Start, spec.StartFrame);
                var to = Math.Min(entry.End, spec.EndFrame);
                var offset = from - spec.StartFrame;
                var input = nextInput++;
                var layer = $"graphics{nodeIndex++}";
                // The overlay is a MOV of RGBA PNG frames written by the animation engine: frame k is animation frame
                // fromFrame + k, shown at sequence frame startFrame + k (no resampling, both grids are 30 fps).
                args.AddRange(["-threads", "1", "-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0",
                    "-i", GraphicsInputs!.PathFor(item.Overlay)]);
                // Straight alpha is kept (overlay's default); opacity scales alpha only. The RGBA → YUV conversion is left
                // to FFmpeg's colorspace negotiation on purpose: FFmpeg (7.1+) makes both overlay inputs share one
                // colorspace/range and converts whichever side is flexible. Forcing BT.709 on the overlay (out_color_matrix)
                // made it convert the *video* chain of untagged sources instead, shifting every exported frame by up to
                // ~18 levels inside and outside the item (measured in F5); relabelling the video as BT.709 kept its YUV
                // bytes but changed how the whole frame is read (review PNGs moved ~9 levels). Left flexible, the graphics
                // take the video's own tags: BT.709 limited for tagged HD sources, swscale's default for untagged ones,
                // which is also how FFmpeg (and ClipForge's review frames) read that video and how B-roll is converted.
                // The video bytes never change where the overlay is transparent.
                var opacity = item.Opacity is { } value ? $",colorchannelmixer=aa={Num(value)}" : "";
                var enable = $":enable='between(t,({offset}-0.5)/{Fps},({offset + to - from}-0.5)/{Fps})'";
                graph.Add($"[{input}:V:0]setpts=PTS-STARTPTS,trim=start_frame={from - entry.Start}:end_frame={to - entry.Start}," +
                    $"format=rgba{opacity},scale,format=yuva420p,settb=1/{Fps},setpts=N+{offset}[{layer}]");
                var next = $"picture{nodeIndex++}";
                graph.Add($"[{picture}][{layer}]overlay=x=0:y=0:format=auto:alpha=straight:eof_action=pass:repeatlast=0{enable}[{next}]");
                picture = next;
            }
        }

        bool FadesFast(AssemblySegment? entry) => entry is not null && Document.Assembly!.FadesFast(entry);

        long HistoricalFade(double? seconds, int rate) =>
            Document.BaseVersion == SequenceProjection.Version && seconds is > 0 ? (long)Math.Round(seconds.Value * rate) : 0;
    }

    /// <summary>The picture of every movie. The same pictures through these arguments are the same bytes, whoever draws them.</summary>
    internal static readonly string[] PictureCodec = ["-c:v", "libx264", "-threads:v", "2", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "passthrough"];

    /// <summary>A white sentinel closes a black interval at the exclusive EOF. It is trimmed before encoding.</summary>
    internal static string BlackMeter(long frames) => $",tpad=stop=1:color=white,blackdetect=d=0:pic_th=0.98:pix_th=0.10,trim=end_frame={frames}";

    private static string FadeFactor(long fadeIn, long fadeOut, long length, long localFrom)
    {
        if (fadeIn == 0 && fadeOut == 0) return "1";
        // Evaluate alpha at the segment's frame, including when a review opens mid-fade.
        var incoming = fadeIn == 0 ? "1" : $"min(1,(N+{localFrom})/{fadeIn})";
        var outgoing = fadeOut == 0 ? "1" : $"min(1,max(0,({length}-N-{localFrom})/{fadeOut}))";
        return $"{incoming}*{outgoing}";
    }

    private static string Num(double value) => value.ToString("0.#########", CultureInfo.InvariantCulture);
    private static string Num(decimal value) => value.ToString("0.######", CultureInfo.InvariantCulture);
}
