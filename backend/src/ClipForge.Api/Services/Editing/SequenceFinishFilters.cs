using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed partial record SequenceRenderPlan
{
    /// <summary>The filter of the brightness, contrast and saturation of a segment, after a comma. Empty without them.</summary>
    private static string Tone(TimedFinish<VideoFinish> finish, long from, long to)
    {
        var keys = finish.Settings.Keys;
        if (!SequenceFinishing.Colors.Any(name => keys?.ContainsKey(name) == true)) return "";
        // An expression, or a value for each frame when its curve is one that FFmpeg cannot compute.
        string Color(string name) => SequenceCurves.HasShape(keys!.GetValueOrDefault(name))
            ? Table(Values(keys[name], SequenceFinishing.Video[name].Default, finish.Offset + from, to - from), "n", 0)
            : Expression(keys.GetValueOrDefault(name), $"n+{finish.Offset + from}", SequenceFinishing.Video[name].Default);
        return $",eq=brightness='{Color("brightness")}':contrast='{Color("contrast")}':saturation='{Color("saturation")}':eval=frame";
    }

    /// <param name="source">The label of the picture: the original, or what the grade made of it.</param>
    /// <param name="color">What <see cref="Tone"/> wrote; empty when it is already in the picture.</param>
    private void FinishVideo(List<string> graph, int i, string source, TimedFinish<VideoFinish> finish,
        long from, long to, string opacity, bool fast, string color)
    {
        var settings = finish.Settings;
        var time = $"n+{finish.Offset + from}";
        string Value(string cardinal, string clock = "") => Expression(settings.Keys?.GetValueOrDefault(cardinal),
            clock.Length == 0 ? time : clock, SequenceFinishing.Video[cardinal].Default);
        bool Set(string name) => settings.Keys?.ContainsKey(name) == true;
        var soft = settings.Blur > 0 ? $",gblur=sigma={Num(settings.Blur)}" : "";
        var background = settings.Background == "blur";
        graph.Add($"[{source}]null{color}{soft}" + (background ? $",split=2[bg{i}][fg{i}]" : $"[fg{i}]"));
        if (background)
            graph.Add($"[bg{i}]scale={Width}:{Height}:force_original_aspect_ratio=increase:force_divisible_by=2," +
                $"crop={Width}:{Height},{HiddenBackground.Blur(HiddenBackground.ByFinish(Picture, settings, Width, Height))},format=yuva420p[b{i}]");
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
        var placed = settings.Framing is { } framing ? Framed(framing, settings.Fit == "fill", time, finish.Offset + from, to - from) + fill :
            $"{cropped},scale={Width}:{Height}:force_original_aspect_ratio={fit}:force_divisible_by=2{fill}";
        var geometry = settings.Live is not null || SequenceFinishing.Geometry.Any(Set);
        var shaped = settings.Live is not null || SequenceFinishing.Geometry.Any(name => SequenceCurves.HasShape(settings.Keys?.GetValueOrDefault(name)));
        // Changing the dimensions midstream makes FFmpeg's overlay framesync reuse geometry
        // from an earlier frame. An affine map keeps the surface size constant. Transparent
        // padding prevents perspective's edge extension from repeating opaque image pixels.
        var transform = geometry
            ? $",pad={Width + 4}:{Height + 4}:(ow-iw)/2:(oh-ih)/2:color=black@0," +
                (shaped ? MovingCorners(settings, finish.Offset + from, to - from) : $"perspective=sense=destination:eval=frame:{Corners()}") +
                $",crop={Width}:{Height}:2:2"
            : "";
        graph.Add($"[fg{i}]{placed},format=yuva420p{transform},setsar=1[f{i}]");
        if (SequenceCurves.HasShape(settings.Keys?.GetValueOrDefault("opacity")))
        {
            FadeByMask(graph, i, Composed(), $"({opacity})*({Table(Values(settings.Keys!["opacity"], 1, finish.Offset + from, to - from), "N", 0)})",
                to - from, settings.Background == "transparent", $"[layer{i}]");
            return;
        }
        var alpha = Set("opacity") ? $"({opacity})*({Value("opacity", $"N+{finish.Offset + from}")})" : opacity;
        Fade(graph, i, Composed(), alpha, to - from, fast, settings.Background == "transparent", $"[layer{i}]");

        string Composed() => $"[b{i}][f{i}]overlay=x=(W-w)/2:y=(H-h)/2:format=yuv420,format=yuva420p";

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

    /// <summary>FFmpeg form of <see cref="SequenceFraming.Window"/>: only the position of the crop changes along the segment.</summary>
    private string Framed(SourceFraming framing, bool fill, string clock, long start, long count)
    {
        string Size(string largest) => $"'max(2,round({largest}*{Num(framing.Size)}))'";
        // A flat sum, not nested ifs: every point adds one term and none adds depth to FFmpeg's expression stack.
        string Travel(Func<FramingPoint, double> centre, string source, string window)
        {
            string Corner(FramingPoint point) => $"clip({source}*{Num(centre(point))}-{window}/2,0,{source}-{window})";
            var points = framing.Points;
            var overshoots = false;
            // How much of the way was travelled on each frame: 0 before the interval and 1 after it.
            string Shape(FramingPoint from, FramingPoint to)
            {
                var curve = SequenceCurves.Shaped(from.Curve, to.Frame - from.Frame)!;
                overshoots |= curve.Min < 0 || curve.Max > 1;
                return Table(Frames(count, frame => curve.At((double)(start + frame - from.Frame) / (to.Frame - from.Frame))), "n", 0);
            }
            var travel = Corner(points[0]) + string.Concat(points.Zip(points.Skip(1), (from, to) =>
            {
                var ratio = $"clip(({clock}-{from.Frame})/{to.Frame - from.Frame},0,1)";
                return $"+({Corner(to)}-{Corner(from)})*({(from.Curve == "hold" ? $"gte({ratio},1)" : SequenceFinishing.Curves.Contains(from.Curve)
                    ? Curve(from.Curve, ratio) : Shape(from, to))})";
            }));
            return overshoots ? $"clip({travel},0,{source}-{window})" : travel;
        }

        // The enlarged size is fixed here instead of derived from the rounded crop, which could fall one or two pixels
        // short of the canvas and let the background show as a thin column.
        var byWidth = fill ? framing.Aspect <= Geometry.Aspect : framing.Aspect >= Geometry.Aspect;
        double Even(double value) => (fill ? Math.Ceiling(value / 2) : Math.Round(value / 2)) * 2;
        double width = byWidth ? Width : Even(Height * framing.Aspect);
        double height = byWidth ? Even(Width / framing.Aspect) : Height;
        // With 4:2:0 the crop only moves in steps of two source pixels, visible as stutter in a slow pan. 4:4:4 keeps the
        // luma untouched and lets it move one pixel at a time.
        return $"format=yuv444p,crop={Size($"min(iw,ih*{Num(framing.Aspect)})")}:{Size($"min(ih,iw/{Num(framing.Aspect)})")}:" +
            $"'{Travel(point => point.X, "iw", "ow")}':'{Travel(point => point.Y, "ih", "oh")}':exact=1," +
            $"scale={Num(width)}:{Num(height)}:flags=lanczos";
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
