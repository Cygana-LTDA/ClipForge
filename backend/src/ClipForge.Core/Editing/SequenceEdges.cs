using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>Brings back the recording around a segment (docs/index.html#esticar-trecho): the opposite of <see cref="TrimSegment"/>. It is an operation of
/// its own, and not a wider trim, because whoever sends a trim past the edge by mistake is refused today and has to go on being refused.</summary>
/// <param name="StartFrames">How many frames come in before the segment; <paramref name="EndFrames"/>, after it.</param>
/// <param name="Placement"><c>ripple</c> moves what comes after away; <c>gap</c> only takes the free space around.</param>
public sealed record ExtendSegment(Guid SegmentId, [property: JsonRequired] long StartFrames, [property: JsonRequired] long EndFrames,
    [property: JsonRequired] string Placement) : AssemblyOperation;

/// <summary>What a segment has beyond its edges. Written only when the recording and the transcript alone would not give it back, so a
/// document that was never cut this way stays byte for byte the same, and whoever does not know the field loses nothing that is on screen.</summary>
/// <remarks>The range is the widest one the segment had, and the other fields are how it was then.</remarks>
/// <param name="Steps">Ranges it went through on its way out, and how it was at each one.</param>
/// <param name="Forgot">Parts of the recording, past the edges, where what somebody changed in the captions did not stay with this piece of a split.
/// Each goes when the piece shows it again: whoever stretches it has to say so.</param>
public sealed record SegmentRest(decimal StartSeconds, decimal EndSeconds,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] AssemblyFade? Video = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] AssemblyFade? Audio = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] FinishTransition? Transition = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] WordRange? WordSelection = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionRest? Captions = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SegmentStep>? Steps = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<ForgottenPart>? Forgot = null);

public sealed record ForgottenPart(decimal StartSeconds, decimal EndSeconds);

/// <param name="Born">The captions came straight from the transcript (<see cref="SequenceWordCaptions.IsBorn"/>) over the widest range of then.</param>
/// <param name="Rest">What it had beyond its edges then, without the captions.</param>
public sealed record SegmentStep(decimal StartSeconds, decimal EndSeconds,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] AssemblyFade? Video = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] AssemblyFade? Audio = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] FinishTransition? Transition = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] WordRange? WordSelection = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Born = false,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SegmentRest? Rest = null);

public static partial class SequenceAssembler
{
    /// <summary>Each step is a drag of the edge outwards. Past this many, the oldest ones are the ones nobody goes back to.</summary>
    private const int MaxSteps = 12;
    private const decimal Near = 1e-9m;
    /// <summary>How far past the cut a piece of a split remembers what somebody wrote in the captions (docs/index.html#esticar-trecho).</summary>
    private const decimal CaptionReach = 10;
    /// <summary>Parts it forgot, on each side. Past this many the closest ones become one: it may warn where nothing was changed, and never stays quiet.</summary>
    private const int MaxForgotten = 20;
    private const decimal Frame = 1m / 30;

    private readonly record struct Span(decimal Start, decimal End)
    {
        public bool Is(Span other) => Close(Start, other.Start) && Close(End, other.End);
        public Span With(Span other) => new(Math.Min(Start, other.Start), Math.Max(End, other.End));
        public long Length => Frames(End - Start);
    }

    /// <summary>What depends on where the edges are, besides the captions.</summary>
    private sealed record Edges(AssemblyFade? Video, AssemblyFade? Audio, FinishTransition? Transition, WordRange? WordSelection);

    /// <summary>What a segment can take more of.</summary>
    /// <param name="Seconds">How long it is; null when nobody said.</param>
    private readonly record struct Recording(AssemblyTranscript? Words, decimal? Seconds);

    private static long Frames(decimal seconds, bool floor = false) => SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, seconds, floor);
    private static Span Range(AssemblySegment entry) => new(entry.Input.StartSeconds, entry.Input.EndSeconds);
    private static Edges EdgesOf(AssemblySegment entry) => new(entry.Video?.Fade, entry.Audio?.Fade, entry.VideoFinish?.Settings.Transition, entry.WordSelection);

    private static long Extend(List<AssemblySegment> segments, ExtendSegment extend, Recording recording, long duration,
        SequenceGeometry geometry)
    {
        var entry = Find(segments, extend.SegmentId);
        if (extend.StartFrames is < 0 or > MaxFrame || extend.EndFrames is < 0 or > MaxFrame || extend.StartFrames + extend.EndFrames == 0)
            throw Invalid("Informe quantos quadros entram no começo (startFrames) e no fim (endFrames) do trecho, a partir de 0 e ao menos um no total.");
        if (extend.Placement is not ("ripple" or "gap")) throw Invalid("Informe placement como gap ou ripple.");
        if (recording.Seconds is not { } end) throw Invalid("A duração da gravação original não está disponível.");
        var now = Range(entry);
        var wide = entry.Rest is { } rest ? new Span(rest.StartSeconds, rest.EndSeconds).With(now) : now;
        var wanted = new Span(Reach(now.Start, wide.Start, extend.StartFrames, back: true), Reach(now.Start, wide.End, entry.Length + extend.EndFrames, back: false));
        wanted = Known(entry, wanted) ?? wanted;
        // The last frame of a recording may be a piece of one, as in a segment that was inserted whole.
        if (wanted.End > end && Frames(end - now.Start) >= entry.Length + extend.EndFrames) wanted = wanted with { End = end };
        if (wanted.Start < 0)
            throw Invalid($"A gravação começa antes do que o gesto pede: antes deste trecho há {Frames(now.Start, floor: true)} quadros, e foram pedidos {extend.StartFrames}.");
        if (wanted.End > end)
            throw Invalid($"A gravação acaba antes do que o gesto pede: depois deste trecho há {Math.Max(0, Frames(end - now.Start) - entry.Length)} quadros, e foram pedidos {extend.EndFrames}.");
        if (recording.Words is null && (entry.Rest?.Captions?.MaxWords is not null || entry.Input.Captions.Any(cue => cue.Words is not null)))
            throw Invalid("A legenda deste trecho vem da transcrição, e a revisão dela não está disponível para as palavras que entram.");

        var grown = Resize(entry, wanted, recording);
        var added = grown.Length - entry.Length;
        if (extend.Placement == "ripple")
        {
            if (segments.Any(s => s.Input.Id != entry.Input.Id && s.StartFrame < entry.EndFrame && s.EndFrame > entry.StartFrame))
                throw Invalid("Afastar os trechos seguintes exige que nenhuma outra faixa tenha segmentos sobrepostos ao trecho.");
            Shift(segments, entry.EndFrame, added);
            duration += added;
        }
        else grown = grown with { StartFrame = entry.StartFrame - extend.StartFrames };
        if (grown.StartFrame < 0) throw Invalid("Não há espaço livre na sequência antes deste trecho.");
        RequireFinish(grown, geometry);
        Replace(segments, grown);
        return duration;

        // Straight to where the segment already was, when that is what so many frames mean: a saved cut may end between two frames.
        decimal Reach(decimal from, decimal known, long frames, bool back)
        {
            if (!back && frames == entry.Length) return now.End;
            if (back && frames == 0) return from;
            if (Frames(back ? from - known : known - from) == frames) return known;
            return SequenceWordCaptions.Clean(from + (back ? -1 : 1) * SequenceProjection.FrameRate.SecondsFor(frames));
        }
    }

    /// <summary>More of the recording can take a finish past what one segment may animate.</summary>
    private static void RequireFinish(AssemblySegment entry, SequenceGeometry geometry)
    {
        if (entry.VideoFinish is { } video) SequenceFinishing.Validate(video.Settings, entry.Length, video.Offset, video.Settings, geometry);
        if (entry.AudioFinish is { } audio) SequenceFinishing.Validate(audio.Settings, entry.Length, audio.Offset, audio.Settings);
        if (entry.TextFinish is { } text) SequenceFinishing.Validate(text.Settings, entry.Length, geometry);
    }

    /// <summary>
    /// The segment with other edges on the same recording, at the same place of the sequence. Going to a range and back gives the same document:
    /// what the other range had, and this one cannot hold, goes to <see cref="AssemblySegment.Rest"/>.
    /// </summary>
    private static AssemblySegment Resize(AssemblySegment entry, Span to, Recording recording)
    {
        var from = Range(entry);
        if (to.Is(from)) return entry;
        var next = Resize(entry, to, recording, out _);
        var wide = WideRange(entry);
        // Without the transcript nothing can be compared, and what was known stays as it was.
        var back = Resize(next, from, recording, out var known);
        // An edge between two frames cannot be asked for in frames, so it has to be known, too.
        var far = WideRange(next);
        var reached = (Close(from.Start, far.Start) || Whole(from.Start - to.Start)) &&
            (Close(from.End, far.End) || Close(from.End, to.End) || from.End == recording.Seconds || Whole(from.End - to.Start));
        if (known && !(reached && SameState(back, entry)))
        {
            var born = SequenceWordCaptions.IsBorn(WideCaptions(entry, recording.Words) ?? [], Asked(entry), wide.Start, wide.End, recording.Words);
            var step = new SegmentStep(from.Start, from.End, entry.Video?.Fade, entry.Audio?.Fade, entry.VideoFinish?.Settings.Transition, entry.WordSelection, born,
                wide.Is(from) ? null : entry.Rest! with { Captions = null, Steps = null, Forgot = null });
            var steps = (next.Rest?.Steps ?? []).Append(step).TakeLast(MaxSteps).ToArray();
            next = next with { Rest = (next.Rest ?? new(to.Start, to.End)) with { Steps = steps } };
        }
        return next;
    }

    /// <param name="near">Where the captions are remembered as they are; null is everywhere.</param>
    private static AssemblySegment Resize(AssemblySegment entry, Span to, Recording recording, out bool known, Span? near = null)
    {
        var transcript = recording.Words;
        var from = Range(entry);
        var wide = WideRange(entry);
        var held = entry.Rest is { } rest && !wide.Is(from) ? new Edges(rest.Video, rest.Audio, rest.Transition, rest.WordSelection) : EdgesOf(entry);
        var captions = WideCaptions(entry, transcript);
        var asked = captions is null ? Asked(entry) : SequenceWordCaptions.Asked(captions, Asked(entry));
        known = captions is not null;
        var steps = entry.Rest?.Steps?.Where(step => !new Span(step.StartSeconds, step.EndSeconds).Is(to)).ToArray() ?? [];
        var passed = entry.Rest?.Steps?.LastOrDefault(step => new Span(step.StartSeconds, step.EndSeconds).Is(to));

        Span newWide;
        Edges edges, newHeld;
        if (passed is not null)
        {
            newWide = passed.Rest is { } then ? new(then.StartSeconds, then.EndSeconds) : new(passed.StartSeconds, passed.EndSeconds);
            edges = new(passed.Video, passed.Audio, passed.Transition, passed.WordSelection);
            newHeld = passed.Rest is { } beyond ? new(beyond.Video, beyond.Audio, beyond.Transition, beyond.WordSelection) : edges;
            if (captions is not null)
                captions = passed.Born && SequenceWordCaptions.IsBorn(captions, asked, wide.Start, wide.End, transcript)
                    ? SequenceWordCaptions.Grow(captions, asked, wide.Start, wide.End, newWide.Start, newWide.End, transcript)
                    : newWide.With(wide).Is(wide) ? SequenceWordCaptions.Slice(captions, newWide.Start - wide.Start, newWide.End - wide.Start)
                    : SequenceWordCaptions.Grow(captions, asked, wide.Start, wide.End, newWide.Start, newWide.End, transcript);
        }
        else
        {
            newWide = wide.With(to);
            var own = EdgesOf(entry);
            // A fade that came from a step belongs to that place, and does not follow the edge away from it.
            foreach (var step in steps)
            {
                var (into, outOf) = (Close(from.Start, step.StartSeconds) && !Close(from.Start, wide.Start), Close(from.End, step.EndSeconds) && !Close(from.End, wide.End));
                own = own with { Video = Without(own.Video, step.Video, into, outOf), Audio = Without(own.Audio, step.Audio, into, outOf) };
            }
            (edges, newHeld) = Moved(own, held, from, wide, to);
            // Only one of the edges is back where it had a fade of its own.
            foreach (var step in steps)
            {
                var (into, outOf) = (Close(step.StartSeconds, to.Start), Close(step.EndSeconds, to.End));
                if (into || outOf) edges = edges with { Video = Again(edges.Video, step.Video, into, outOf, to.Length), Audio = Again(edges.Audio, step.Audio, into, outOf, to.Length) };
            }
            if (captions is not null && !newWide.Is(wide))
                captions = SequenceWordCaptions.Grow(captions, asked, wide.Start, wide.End, newWide.Start, newWide.End, transcript);
        }

        // Advance the animation on the output frame grid. Keep original knots so a nonlinear interval crossing the edge retains its original slope and
        // endpoints. Stretched, the clock starts before zero: everything stays at its instant of the recording, the draw of a tremble too.
        var advance = to.Start >= from.Start ? Frames(to.Start - from.Start, floor: true) : -Frames(from.Start - to.Start, floor: true);
        var video = Advance(entry.VideoFinish, advance);
        if (video is not null && video.Settings.Transition != edges.Transition) video = video with { Settings = video.Settings with { Transition = edges.Transition } };
        var shown = captions is null ? SequenceWordCaptions.Slice(entry.Input.Captions, to.Start - from.Start, to.End - from.Start)
            : to.Is(newWide) ? captions : SequenceWordCaptions.Slice(captions, to.Start - newWide.Start, to.End - newWide.Start);
        var bare = entry with
        {
            Input = entry.Input with { StartSeconds = to.Start, EndSeconds = to.End, Captions = shown },
            Video = entry.Video is null ? null : entry.Video with { Fade = edges.Video },
            Audio = entry.Audio is null ? null : entry.Audio with { Fade = edges.Audio },
            WordSelection = edges.WordSelection,
            VideoFinish = video, AudioFinish = Advance(entry.AudioFinish, advance), TextFinish = Advance(entry.TextFinish, advance), Rest = null
        };
        List<ForgottenPart> forgot = [.. entry.Rest?.Forgot ?? []];
        if (near is { } kept && captions is not null)
        {
            var nearby = SequenceWordCaptions.Nearby(captions, asked, newWide.Start, newWide.End, kept.Start - newWide.Start, kept.End - newWide.Start, transcript);
            foreach (var cue in SequenceWordCaptions.Different(captions, nearby))
            {
                var part = new ForgottenPart(SequenceWordCaptions.Clean(cue.StartSeconds + newWide.Start), SequenceWordCaptions.Clean(cue.EndSeconds + newWide.Start));
                if (part.StartSeconds >= to.End || part.EndSeconds <= to.Start) forgot.Add(part);
            }
            captions = nearby;
        }
        SegmentRest? left = null;
        if (!to.Is(newWide))
            left = new(newWide.Start, newWide.End, entry.Video is null ? null : newHeld.Video, entry.Audio is null ? null : newHeld.Audio,
                entry.VideoFinish is null ? null : newHeld.Transition, newHeld.WordSelection,
                captions is null ? entry.Rest?.Captions : SequenceWordCaptions.Pack(captions, asked, newWide.Start, newWide.End, transcript));
        else if (SequenceWordCaptions.Hint(shown, asked) is { } hint) left = new(to.Start, to.End, Captions: hint);
        if (steps.Length != 0) left = (left ?? new(to.Start, to.End)) with { Steps = steps };
        // Shown again, that part is what the segment has now, and there is nothing left to say. What is further still is.
        if (StillForgotten(forgot, to) is { Count: > 0 } still) left = (left ?? new(to.Start, to.End)) with { Forgot = still };
        return Tidy(bare with { Rest = left }, recording);
    }

    private static IReadOnlyList<ForgottenPart> StillForgotten(IReadOnlyList<ForgottenPart> parts, Span shown)
    {
        return [.. Few(parts.Select(part => part with { EndSeconds = Math.Min(part.EndSeconds, shown.Start) })),
            .. Few(parts.Select(part => part with { StartSeconds = Math.Max(part.StartSeconds, shown.End) }))];

        static List<ForgottenPart> Few(IEnumerable<ForgottenPart> side)
        {
            var few = new List<ForgottenPart>();
            foreach (var part in side.Where(part => part.EndSeconds - part.StartSeconds > Near).OrderBy(part => part.StartSeconds))
                if (few.Count > 0 && part.StartSeconds <= few[^1].EndSeconds + Near) few[^1] = few[^1] with { EndSeconds = Math.Max(few[^1].EndSeconds, part.EndSeconds) };
                else few.Add(part);
            while (few.Count > MaxForgotten)
            {
                var next = Enumerable.Range(1, few.Count - 1).MinBy(at => few[at].StartSeconds - few[at - 1].EndSeconds);
                few[next - 1] = few[next - 1] with { EndSeconds = few[next].EndSeconds };
                few.RemoveAt(next);
            }
            return few;
        }
    }

    private static AssemblyFade? Again(AssemblyFade? now, AssemblyFade? then, bool into, bool outOf, long length)
    {
        if (now is null || then is null) return now;
        var first = into && now.InFrames == 0 ? Math.Min(length - now.OutFrames, then.InFrames) : now.InFrames;
        return new(first, outOf && now.OutFrames == 0 ? Math.Min(length - first, then.OutFrames) : now.OutFrames);
    }

    private static AssemblyFade? Without(AssemblyFade? now, AssemblyFade? then, bool into, bool outOf) => now is null || then is null ? now :
        new(into && now.InFrames == then.InFrames ? 0 : now.InFrames, outOf && now.OutFrames == then.OutFrames ? 0 : now.OutFrames);

    private static bool Close(decimal one, decimal other) => Math.Abs(one - other) < Near;
    private static bool Whole(decimal seconds) => Frames(Math.Abs(seconds)) == Frames(Math.Abs(seconds), floor: true);
    private static bool Silent(AssemblyFade? fade) => fade is null or { InFrames: 0, OutFrames: 0 };

    private static CaptionAsk Asked(AssemblySegment entry) => entry.Rest?.Captions is { } captions
        ? new(captions.MaxWords ?? 0, captions.EndAtSentence, captions.BreakBefore, entry.Seams) : new(0, Seams: entry.Seams);

    private static Span WideRange(AssemblySegment entry) => entry.Rest is { } rest ? new Span(rest.StartSeconds, rest.EndSeconds) : Range(entry);

    /// <summary>The captions of the widest range, with what changed on screen since. Null when they need a transcript that is not here.</summary>
    private static IReadOnlyList<SequenceCaption>? WideCaptions(AssemblySegment entry, AssemblyTranscript? transcript)
    {
        var (now, wide) = (Range(entry), WideRange(entry));
        if (wide.Is(now)) return entry.Input.Captions;
        if (SequenceWordCaptions.Unpack(entry.Rest!.Captions, entry.Seams, wide.Start, wide.End, transcript) is not { } captions) return null;
        var lead = now.Start - wide.Start;
        return SequenceWordCaptions.Merge(captions, SequenceWordCaptions.Slice(captions, lead, now.End - wide.Start), entry.Input.Captions, lead);
    }

    /// <summary>After somebody changed the captions of a segment, the ones it keeps beyond its edges have to say the same.</summary>
    /// <param name="again">The request, when the captions of the segment were made again, all of them: what is beyond the edges follows.</param>
    private static void KeepCaptions(List<AssemblySegment> segments, Guid id, Recording recording, WordCaptions? again = null)
    {
        var (entry, transcript) = (Find(segments, id), recording.Words);
        var (now, wide) = (Range(entry), WideRange(entry));
        if (entry.Rest is null && again is null || WideCaptions(entry, transcript) is not { } captions) return;
        var rest = entry.Rest ?? new(now.Start, now.End);
        var asked = again is null ? Asked(entry) : new(again.MaxWords, again.EndAtSentence == true, again.BreakBefore, entry.Seams);
        var lead = now.Start - wide.Start;
        // Captions made again from nothing that is hidden: the segment is as one born with this size.
        if (again is not null && Silent(rest.Video) && Silent(rest.Audio) && rest.Transition is null && !SequenceWordCaptions.HasOwn(captions, lead, now.End - wide.Start))
            (rest, wide, captions) = (new(now.Start, now.End, Steps: wide.Is(now) ? rest.Steps : null, Forgot: rest.Forgot), now, entry.Input.Captions);
        else if (again is not null && transcript is not null) captions = SequenceWordCaptions.Fill(captions, asked, now.Start, now.End, wide.Start, wide.End, transcript);
        Replace(segments, Tidy(entry with { Rest = rest with { Captions = wide.Is(now) ? SequenceWordCaptions.Hint(captions, asked)
            : SequenceWordCaptions.Pack(captions, asked, wide.Start, wide.End, transcript) } }, recording));
    }

    /// <summary>Without what the recording alone gives back.</summary>
    private static AssemblySegment Tidy(AssemblySegment entry, Recording recording)
    {
        if (entry.Rest is not { Captions: null, Transition: null, WordSelection: null, Forgot: null } rest || !Silent(rest.Video) || !Silent(rest.Audio)) return entry;
        var (now, wide) = (Range(entry), WideRange(entry));
        if (!Whole(wide.Start - now.Start) || !Close(wide.End, now.End) && !Whole(wide.End - now.Start) && wide.End != recording.Seconds) return entry;
        return entry with { Rest = rest.Steps is { Count: > 0 } steps ? new(now.Start, now.End, Steps: steps) : null };
    }

    /// <summary>One of the pieces of a split. It never gets back the fades of the other end: they belong to the other piece.</summary>
    private static AssemblySegment Half(AssemblySegment entry, Span to, bool left, Recording recording)
    {
        if (entry.Rest is { } rest)
            entry = entry with { Rest = rest with { Steps = null, WordSelection = null, Transition = left ? rest.Transition : null, Video = Own(rest.Video), Audio = Own(rest.Audio) } };
        entry = entry with { WordSelection = null, Video = Routed(entry.Video), Audio = Routed(entry.Audio) };
        if (!left && entry.VideoFinish is { Settings.Transition: not null } video)
            entry = entry with { VideoFinish = video with { Settings = video.Settings with { Transition = null } } };
        var wide = WideRange(entry);
        return Resize(entry, to, recording, out _, left ? new(wide.Start, to.End + CaptionReach) : new(to.Start - CaptionReach, wide.End));

        AssemblyRoute? Routed(AssemblyRoute? route) => route is null ? null : route with { Fade = Own(route.Fade) };
        AssemblyFade? Own(AssemblyFade? fade) => fade is null ? null : left ? fade with { OutFrames = 0 } : fade with { InFrames = 0 };
    }

    /// <summary>A range the segment already went through, when it is what so many frames mean: its edges may fall between two of them.</summary>
    private static Span? Known(AssemblySegment entry, Span to)
    {
        var from = entry.Input.StartSeconds;
        foreach (var step in entry.Rest?.Steps ?? [])
            if (Math.Abs(step.StartSeconds - to.Start) < Frame && Frames(step.StartSeconds - from) == Frames(to.Start - from) && Frames(step.EndSeconds - step.StartSeconds) == to.Length)
                return new(step.StartSeconds, step.EndSeconds);
        return null;
    }

    /// <summary>
    /// Fades and transition live on an edge. Trimmed away, they go with it, as always; stretched, they follow it; and at the widest range they
    /// are again the ones it had, unless somebody chose others meanwhile.
    /// </summary>
    private static (Edges At, Edges Wide) Moved(Edges now, Edges held, Span from, Span wide, Span to)
    {
        var (video, wideVideo) = Fade(now.Video, held.Video);
        var (audio, wideAudio) = Fade(now.Audio, held.Audio);
        var (atStart, atWide) = (Close(from.Start, wide.Start), wide.Start - to.Start > -Near);
        var length = to.Length;
        var seen = atStart ? Fit(held.Transition, from.Length) : null;
        var untouched = now.Transition == seen;
        var transition = atWide && untouched ? held.Transition : Close(to.Start, from.Start) || to.Start < from.Start ? now.Transition : null;
        var grown = !wide.With(to).Is(wide);
        var selection = to.Is(wide) ? held.WordSelection : null;
        return (new(video, audio, Fit(transition, length), selection),
            new(wideVideo, wideAudio, untouched || !atStart && !(to.Start < wide.Start - Near) ? held.Transition : now.Transition, grown ? null : held.WordSelection));

        static FinishTransition? Fit(FinishTransition? transition, long length) =>
            transition is null || length < 2 ? null : transition with { Frames = (int)Math.Min(length, transition.Frames) };

        (AssemblyFade?, AssemblyFade?) Fade(AssemblyFade? now, AssemblyFade? held)
        {
            if (now is null && held is null) return (null, null);
            var (current, kept) = (now ?? new(0, 0), held ?? new(0, 0));
            var shownIn = Close(from.Start, wide.Start) ? Math.Min(from.Length, kept.InFrames) : 0;
            var shownOut = Close(from.End, wide.End) ? Math.Min(from.Length - shownIn, kept.OutFrames) : 0;
            var (into, wideIn) = Edge(current.InFrames, shownIn, kept.InFrames, Close(from.Start, wide.Start), wide.Start - to.Start, to.Start - from.Start);
            var (outOf, wideOut) = Edge(current.OutFrames, shownOut, kept.OutFrames, Close(from.End, wide.End), to.End - wide.End, from.End - to.End);
            into = Math.Min(to.Length, into);
            return (new(into, Math.Min(to.Length - into, outOf)), new(wideIn, wideOut));
        }

        // beyond: how far the new edge is outside the widest range. inwards: how much this edge is trimmed.
        static (long At, long Wide) Edge(long now, long shown, long kept, bool wasWide, decimal beyond, decimal inwards)
        {
            var untouched = now == shown;
            var at = beyond > -Near && untouched ? kept : inwards < Near ? now : 0;
            return (at, untouched ? kept : wasWide || beyond > Near ? now : kept);
        }
    }

    private static bool SameState(AssemblySegment one, AssemblySegment other) => SequenceWordCaptions.Same(Bare(one), Bare(other));

    private static AssemblySegment Bare(AssemblySegment entry) => entry with
    {
        VideoFinish = entry.VideoFinish is { } video ? new(new VideoFinish(Transition: video.Settings.Transition), video.Offset) : null,
        AudioFinish = null, TextFinish = null,
        Rest = entry.Rest is null || WideRange(entry).Is(Range(entry)) && entry.Rest.Captions is null ? null : entry.Rest with { Steps = null, Forgot = null }
    };
}
