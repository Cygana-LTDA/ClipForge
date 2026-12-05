using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan
{
    private static void FinishVideo(List<string> graph, int i, TimedFinish<VideoFinish> finish,
        long from, long to, string opacity)
    {
        var settings = finish.Settings;
        var time = $"n+{finish.Offset + from}";
        string Value(string cardinal, string clock = "") => Expression(settings.Keys?.GetValueOrDefault(cardinal),
            clock.Length == 0 ? time : clock, SequenceFinishing.Video[cardinal].Default);
        bool Set(string name) => settings.Keys?.ContainsKey(name) == true;
        var color = Set("brightness") || Set("contrast") || Set("saturation")
            ? $",eq=brightness='{Value("brightness")}':contrast='{Value("contrast")}':saturation='{Value("saturation")}':eval=frame" : "";
        var soft = settings.Blur > 0 ? $",gblur=sigma={Num(settings.Blur)}" : "";
        var background = settings.Background == "blur";
        graph.Add($"[raw{i}]null{color}{soft}" + (background ? $",split=2[bg{i}][fg{i}]" : $"[fg{i}]"));
        if (background)
            graph.Add($"[bg{i}]scale={Width}:{Height}:force_original_aspect_ratio=increase:force_divisible_by=2," +
                $"crop={Width}:{Height},boxblur=20:10,format=yuva420p[b{i}]");
        else
        {
            var shade = settings.Background == "transparent" ? "black@0" : "black";
            graph.Add($"color=c={shade}:s={Width}x{Height}:r={Fps},format=yuva420p,trim=end_frame={to - from}[b{i}]");
        }

        var crop = settings.Crop ?? new FinishCrop();
        var cropped = $"crop='max(2,floor(iw*{Num(1 - crop.Left - crop.Right)}/2)*2)':" +
            $"'max(2,floor(ih*{Num(1 - crop.Top - crop.Bottom)}/2)*2)':iw*{Num(crop.Left)}:ih*{Num(crop.Top)}";
        var fit = settings.Fit == "fill" ? "increase" : "decrease";
        var fill = settings.Fit == "fill" ? $",crop={Width}:{Height}" : "";
        var geometry = new[] { "x", "y", "anchorX", "anchorY", "rotation", "scaleX", "scaleY" }.Any(Set);
        // Changing the dimensions midstream makes FFmpeg's overlay framesync reuse geometry
        // from an earlier frame. An affine map keeps the surface size constant. Transparent
        // padding prevents perspective's edge extension from repeating opaque image pixels.
        var transform = geometry
            ? $",pad={Width + 4}:{Height + 4}:(ow-iw)/2:(oh-ih)/2:color=black@0," +
                $"perspective=sense=destination:eval=frame:{Corners()},crop={Width}:{Height}:2:2"
            : "";
        graph.Add($"[fg{i}]{cropped},scale={Width}:{Height}:force_original_aspect_ratio={fit}:force_divisible_by=2" +
            $"{fill},format=yuva420p{transform},setsar=1[f{i}]");
        var alpha = Set("opacity") ? $"({opacity})*({Value("opacity", $"N+{finish.Offset + from}")})" : opacity;
        graph.Add($"[b{i}][f{i}]overlay=x=(W-w)/2:y=(H-h)/2:format=yuv420,format=yuva420p{Alpha(alpha)}[layer{i}]");

        string Corners()
        {
            // perspective counts the first output as on=1. The sequence's first frame is 0.
            var clock = $"on-1+{finish.Offset + from}";
            var angle = $"({Value("rotation", clock)})*PI/180";
            var pivotX = $"(2+{Width}*({Value("anchorX", clock)}))";
            var pivotY = $"(2+{Height}*({Value("anchorY", clock)}))";
            return string.Join(':', new[] { ("0", "0"), ("W", "0"), ("0", "H"), ("W", "H") }
                .Select((corner, index) =>
                {
                    var x = $"(({corner.Item1}-{pivotX})*({Value("scaleX", clock)}))";
                    var y = $"(({corner.Item2}-{pivotY})*({Value("scaleY", clock)}))";
                    return $"x{index}='W/2+({Value("x", clock)})+{x}*cos({angle})-{y}*sin({angle})':" +
                        $"y{index}='H/2+({Value("y", clock)})+{x}*sin({angle})+{y}*cos({angle})'";
                }));
        }
    }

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

    private static string Expression(FinishKey[]? keys, string clock, double fallback)
    {
        if (keys is not { Length: > 0 }) return Num(fallback);
        var expression = Num(keys[^1].Value);
        for (var i = keys.Length - 2; i >= 0; i--)
        {
            var from = keys[i];
            var to = keys[i + 1];
            var ratio = $"clip((({clock})-{from.Frame})/{to.Frame - from.Frame},0,1)";
            expression = $"if(lt(({clock}),{to.Frame}),{Num(from.Value)}+({Num(to.Value - from.Value)})*({Curve(from.Curve, ratio)}),{expression})";
        }
        return expression;
    }

    private static string Progress(FinishTransition transition, string frame)
    {
        var ratio = $"clip(({frame})/{transition.Frames - 1},0,1)";
        return transition.Curve == "hold" ? $"gte({ratio},1)" : Curve(transition.Curve, ratio);
    }

    private static string Curve(string curve, string ratio) => curve switch
    {
        "hold" => "0", "ease-in" => $"pow({ratio},3)", "ease-out" => $"1-pow(1-({ratio}),3)",
        "ease-in-out" => $"pow({ratio},2)*(3-2*({ratio}))", _ => ratio
    };

    private static string Alpha(string value) => value == "1" ? "" :
        $",geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':a='alpha(X,Y)*({value})'";
}
