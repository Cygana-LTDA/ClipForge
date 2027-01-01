using System.Text.Json;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>The captions a segment had over its widest range, in the shortest form that gives them back: how to make them again from the
/// transcript, plus the ones that would not come out the same.</summary>
/// <param name="MaxWords">Words asked for in each block. Alone, in a segment that is at its widest, it is what its captions are too short to show.</param>
/// <param name="Texts">Words that somebody wrote differently.</param>
/// <param name="Cues">Times relative to the start of the widest range.</param>
/// <param name="Gone">Captions the transcript would make and that somebody deleted.</param>
/// <param name="All"><paramref name="Cues"/> is every caption, and none is made from the transcript.</param>
/// <param name="EndAtSentence">As asked (<see cref="WordCaptions.EndAtSentence"/>), for the words that come in later.</param>
/// <param name="BreakBefore">As asked (<see cref="WordCaptions.BreakBefore"/>).</param>
/// <param name="CountsText"><paramref name="MaxWords"/> counts the text that is shown. Without it, and with a word written as several, the blocks that
/// <paramref name="Cues"/> and <paramref name="Gone"/> name are those of when it counted the words themselves (before January 2027).</param>
public sealed record CaptionRest(
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? MaxWords = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionPosition? Position = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<CaptionWordText>? Texts = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SequenceCaption>? Cues = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<string>? Gone = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool All = false,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool EndAtSentence = false,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<int>? BreakBefore = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool CountsText = false);

/// <summary>What was asked for the captions of a segment, and that they alone may not say.</summary>
/// <param name="MaxWords">Words in a block, when more than the captions show; 0 otherwise.</param>
/// <param name="Seams">Of the segment: a word at a seam is of the side that was asked.</param>
internal readonly record struct CaptionAsk(int MaxWords, bool EndAtSentence = false, IReadOnlyList<int>? BreakBefore = null, IReadOnlyList<SegmentSeam>? Seams = null);

public static partial class SequenceWordCaptions
{
    /// <summary>A third of a second recurs in decimal, so two roads to the same instant differ far below any sample.</summary>
    private const int SameDigits = 12;
    private static readonly JsonSerializerOptions Near = new() { Converters = { new NearDecimal() } };

    internal static bool Same<T>(T one, T other) =>
        JsonSerializer.SerializeToUtf8Bytes(one, Near).AsSpan().SequenceEqual(JsonSerializer.SerializeToUtf8Bytes(other, Near));

    /// <summary>The captions between two instants of their own clock.</summary>
    internal static SequenceCaption[] Slice(IReadOnlyList<SequenceCaption> captions, decimal start, decimal end) =>
        // One that ends where the cut starts has nothing to show, and the last digit of a third of a second must not decide it.
        captions.Where(cue => end - cue.StartSeconds > 1e-12m && cue.EndSeconds - start > 1e-12m)
            .Select(cue => Intersect(cue, start, end)).OfType<SequenceCaption>().ToArray();

    /// <summary>The captions came straight from the transcript and nobody changed more than the text of a word. Those are made again whole when
    /// the segment changes size, so that they are the captions of a segment born with that size.</summary>
    internal static bool IsBorn(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked, decimal start, decimal end, AssemblyTranscript? transcript) =>
        Style(captions, asked) is { } style && transcript is not null && Same(TryMake(style, asked.Seams, start, end, transcript), captions);

    internal static CaptionRest? Pack(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked, decimal start, decimal end, AssemblyTranscript? transcript)
    {
        if (captions.Count == 0) return null;
        var style = Style(captions, asked);
        var whole = new CaptionRest(style?.MaxWords, Cues: captions, All: true, EndAtSentence: asked.EndAtSentence, BreakBefore: asked.BreakBefore);
        if (transcript is null || style is null) return whole;
        style = style with { Texts = InStep(captions, asked with { MaxWords = style.MaxWords!.Value }, transcript) };
        // Written only where the two ways to count differ, so that every other document is the one it always was.
        style = style with { CountsText = style.Texts?.Any(text => Pieces(text.Text).Length > 1) == true || transcript.Words.Any(word => Pieces(word.Text).Length > 1) };
        if (TryMake(style, asked.Seams, start, end, transcript) is not { } made) return whole;
        if (Same(made, captions)) return style;
        var known = made.ToDictionary(cue => cue.Id, StringComparer.Ordinal);
        var ids = captions.Select(cue => cue.Id).ToHashSet(StringComparer.Ordinal);
        var packed = style with
        {
            Cues = captions.Where(cue => !Same(known.GetValueOrDefault(cue.Id), cue)).ToArray(),
            Gone = made.Where(cue => !ids.Contains(cue.Id)).Select(cue => cue.Id).ToArray()
        };
        return packed.Cues.Count < captions.Count && Same(Unpack(packed, asked.Seams, start, end, transcript), captions) ? packed : whole;
    }

    /// <summary>The corrections that leave the blocks after them where they are. A caption corrected with fewer words is as short as it was, but the
    /// request would complete it with the words of the next one, and so on to the next pause: that one is remembered whole, and the others are made.</summary>
    private static CaptionWordText[]? InStep(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked, AssemblyTranscript transcript)
    {
        var texts = new List<CaptionWordText>();
        var places = transcript.Words.Index().ToDictionary(item => item.Item.Index, item => item.Index);
        for (var i = 0; i < captions.Count; i++)
            if (Changed(captions[i]).ToArray() is { Length: > 0 } changed && changed.All(Asks) && Closes(i)) texts.AddRange(changed);
        return texts.Count == 0 ? null : [.. texts];

        // The request would give this very block: none of its words starts another, and the one after it does.
        bool Closes(int index)
        {
            var open = new OpenBlock(asked);
            var first = true;
            var last = -1;
            foreach (var (word, shown) in Read(captions[index]))
            {
                if (!places.TryGetValue(word.Index, out last)) return true;
                if (open.Takes(transcript.Words[last], shown) && !first) return false;
                first = false;
            }
            if (last + 1 >= transcript.Words.Count) return true;
            var next = transcript.Words[last + 1];
            var follows = index + 1 < captions.Count ? Read(captions[index + 1]).FirstOrDefault(item => item.Word.Index == next.Index).Shown : null;
            return open.Takes(next, follows ?? Pieces(next.Text));
        }
    }

    /// <summary>Null when they cannot be made without the transcript.</summary>
    internal static IReadOnlyList<SequenceCaption>? Unpack(CaptionRest? rest, IReadOnlyList<SegmentSeam>? seams, decimal start, decimal end, AssemblyTranscript? transcript)
    {
        if (rest is null) return [];
        if (rest.All) return rest.Cues ?? [];
        if (transcript is null) return null;
        var made = Make(rest, seams, start, end, transcript, byWords: !rest.CountsText);
        if (rest.Cues is null && rest.Gone is null) return made;
        var other = (rest.Cues ?? []).Select(cue => cue.Id).Concat(rest.Gone ?? []).ToHashSet(StringComparer.Ordinal);
        return made.Where(cue => !other.Contains(cue.Id)).Concat(rest.Cues ?? []).OrderBy(cue => cue.StartSeconds).ToArray();
    }

    /// <summary>The captions when a segment comes to show more of the recording: the ones it had, and the words that come in, from the same transcript.
    /// A segment without captions of words gets none, because nobody asked for them.</summary>
    /// <param name="captions">Of <c>[start, end)</c>.</param>
    internal static IReadOnlyList<SequenceCaption> Grow(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked, decimal start, decimal end,
        decimal newStart, decimal newEnd, AssemblyTranscript? transcript)
    {
        var lead = start - newStart;
        var moved = lead == 0 ? captions : captions.Select(cue => Move(cue, lead)).ToArray();
        if (transcript is null || Style(captions, asked) is not { } style) return moved;
        if (IsBorn(captions, asked, start, end, transcript)) return Make(style, asked.Seams, newStart, newEnd, transcript);
        // Somebody arranged these captions: they stay as they are, and only the words that come in get new ones.
        return Fill(moved, asked, start, end, newStart, newEnd, transcript);
    }

    /// <summary>Captions for the words outside <c>[start, end)</c> that have none yet.</summary>
    /// <param name="captions">Relative to <paramref name="newStart"/>.</param>
    internal static IReadOnlyList<SequenceCaption> Fill(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked, decimal start, decimal end,
        decimal newStart, decimal newEnd, AssemblyTranscript transcript)
    {
        if (Style(captions, asked) is not { } style) return captions;
        var known = captions.SelectMany(cue => cue.Words ?? []).Select(word => word.Index).ToHashSet();
        var runs = new List<List<AssemblyWord>>();
        AssemblyWord? before = null;
        foreach (var word in transcript.Words)
        {
            if (!SequenceSeams.Holds(newStart, newEnd, asked.Seams, word) || SequenceSeams.Holds(start, end, asked.Seams, word) || known.Contains(word.Index) ||
                captions.Any(cue => Within(Middle(word) - newStart, cue))) { before = null; continue; }
            // A block of words from both sides of a caption that is already there would be on screen together with it.
            if (before is null || before.StartSeconds < start != word.StartSeconds < start ||
                captions.Any(cue => cue.StartSeconds < Middle(word) - newStart && cue.EndSeconds > Middle(before) - newStart)) runs.Add([]);
            runs[^1].Add(before = word);
        }
        if (runs.Count == 0) return captions;
        var ids = captions.Select(cue => cue.Id).ToHashSet(StringComparer.Ordinal);
        var fresh = new List<SequenceCaption>();
        foreach (var run in runs)
        {
            var (from, to) = run[0].StartSeconds < start ? (newStart, start) : (end, newEnd);
            fresh.AddRange(Make(style, asked.Seams, newStart, newEnd, transcript with { Words = run })
                .Select(cue => cue with { StartSeconds = Math.Max(cue.StartSeconds, from - newStart), EndSeconds = Math.Min(cue.EndSeconds, to - newStart) })
                .Where(cue => cue.EndSeconds > cue.StartSeconds).SelectMany(cue => Beside(cue, captions)).Select(cue => cue with { Id = Rename(ids, cue) }));
        }
        var all = captions.Concat(fresh).OrderBy(cue => cue.StartSeconds).ToArray();
        return all.Length <= SequenceAssembler.MaxCues ? all : throw new ArgumentException($"O segmento passaria de {SequenceAssembler.MaxCues} cues.");
    }

    /// <summary>Brings into the captions of the widest range what somebody changed in the part that is on screen.</summary>
    /// <param name="wide">Of the widest range.</param>
    /// <param name="shown">What the segment would have on screen from <paramref name="wide"/>.</param>
    /// <param name="now">What it has.</param>
    /// <param name="lead">Seconds between the start of the widest range and that of the segment.</param>
    internal static IReadOnlyList<SequenceCaption> Merge(IReadOnlyList<SequenceCaption> wide, IReadOnlyList<SequenceCaption> shown,
        IReadOnlyList<SequenceCaption> now, decimal lead)
    {
        if (Same(shown, now)) return wide;
        var before = shown.ToDictionary(cue => cue.Id, StringComparer.Ordinal);
        var current = now.ToDictionary(cue => cue.Id, StringComparer.Ordinal);
        var ids = now.Select(cue => cue.Id).ToHashSet(StringComparer.Ordinal);
        var merged = new List<SequenceCaption>();
        var hidden = new List<SequenceCaption>();
        foreach (var cue in wide)
        {
            if (!before.TryGetValue(cue.Id, out var seen)) { hidden.Add(cue); continue; }
            var (first, last) = (Hidden(cue, seen, after: false), Hidden(cue, seen, after: true));
            // The same id over other words is another block: captions made again are named after their first word. And one that no longer ends where
            // the cut was does not go on past it.
            if (current.TryGetValue(cue.Id, out var kept) && Indexes(seen).SequenceEqual(Indexes(kept)) &&
                (first is null || Same(kept.StartSeconds, seen.StartSeconds)) && (last is null || Same(kept.EndSeconds, seen.EndSeconds)))
            {
                merged.Add(Same(seen, kept) ? cue : Join(cue, seen, kept, first, last, lead));
                current.Remove(cue.Id);
                continue;
            }
            // Deleted, or made again in other blocks. The words of it that were off screen were not.
            if (first is not null) hidden.Add(first);
            if (last is not null) hidden.Add(last);
        }
        merged.AddRange(current.Values.Select(cue => Move(cue, lead)));
        merged.Sort((one, other) => one.StartSeconds.CompareTo(other.StartSeconds));
        // A caption can reach into the screen with nothing to show there, when the words of that part were written out of it.
        var around = hidden.SelectMany(cue => Beside(cue, merged)).Select(cue => cue with { Id = Rename(ids, cue) }).ToArray();
        return merged.Concat(around).OrderBy(cue => cue.StartSeconds).ToArray();

        static IEnumerable<int> Indexes(SequenceCaption cue) => cue.Words?.Select(word => word.Index) ?? [];
    }

    /// <summary>What a caption keeps next to others that are already in place: the words that they do not have, for the time that they leave.</summary>
    /// <param name="others">In order, none over another.</param>
    private static IEnumerable<SequenceCaption> Beside(SequenceCaption cue, IReadOnlyList<SequenceCaption> others)
    {
        const decimal crumb = 1e-12m;
        foreach (var other in others)
        {
            if (cue.EndSeconds - other.StartSeconds <= crumb || other.EndSeconds - cue.StartSeconds <= crumb) continue;
            var taken = other.Words?.Select(word => word.Index).ToHashSet() ?? [];
            var first = Part(word => Middle(word) < other.StartSeconds, cue.StartSeconds, other.StartSeconds);
            var last = Part(word => Middle(word) >= other.EndSeconds, other.EndSeconds, cue.EndSeconds);
            if (first is not null) yield return first;
            // Text without words cannot be divided, and twice on screen it would be another caption.
            if (last is null || first is not null && cue.Words is null) yield break;
            cue = last;

            SequenceCaption? Part(Func<CaptionWord, bool> there, decimal from, decimal to)
            {
                var part = cue.Words is null ? cue : Keep(cue, word => !taken.Contains(word.Index) && there(word));
                if (part is null) return null;
                if (part.Words is { } words && words.Count != cue.Words!.Count) (from, to) = (Math.Max(from, words.Min(word => word.StartSeconds)), Math.Min(to, words.Max(word => word.EndSeconds)));
                return to - from > crumb ? part with { StartSeconds = from, EndSeconds = to } : null;
            }
        }
        yield return cue;
    }

    private static decimal Middle(AssemblyWord word) => (word.StartSeconds + word.EndSeconds) / 2;
    private static decimal Middle(CaptionWord word) => (word.StartSeconds + word.EndSeconds) / 2;
    private static bool Within(decimal instant, SequenceCaption cue) => cue.StartSeconds <= instant && instant < cue.EndSeconds;

    /// <summary>The captions that a piece of a split remembers: those between two instants, and beyond them the ones that the transcript gives.
    /// Each piece with all that somebody wrote in the others would make the document grow with the pieces times the captions.</summary>
    /// <param name="captions">Of <c>[start, end)</c>; <paramref name="from"/> and <paramref name="to"/> are on their clock.</param>
    internal static IReadOnlyList<SequenceCaption> Nearby(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked, decimal start, decimal end,
        decimal from, decimal to, AssemblyTranscript? transcript)
    {
        var style = Style(captions, asked);
        // Without the transcript of these words, what is forgotten here would never come back.
        if (from <= 0 && to >= end - start || style is not null && transcript is null) return captions;
        var near = captions.Where(cue => cue.EndSeconds > from && cue.StartSeconds < to).ToArray();
        if (transcript is null || style is null || TryMake(style with { Texts = null }, asked.Seams, start, end, transcript) is not { } made) return near;
        foreach (var cue in near) (from, to) = (Math.Min(from, cue.StartSeconds), Math.Max(to, cue.EndSeconds));
        // What was deleted here stays so: no word of this stretch comes from the transcript.
        SequenceCaption[] here = [new("", from, to, "", Words: near.SelectMany(cue => cue.Words ?? []).ToArray())];
        var ids = near.Select(cue => cue.Id).ToHashSet(StringComparer.Ordinal);
        return near.Concat(made.SelectMany(cue => Beside(cue, here)).Select(cue => cue with { Id = Rename(ids, cue) })).OrderBy(cue => cue.StartSeconds).ToArray();
    }

    /// <summary>The captions that only one of the two has as they are.</summary>
    internal static IEnumerable<SequenceCaption> Different(IReadOnlyList<SequenceCaption> one, IReadOnlyList<SequenceCaption> other)
    {
        return ReferenceEquals(one, other) ? [] : Missing(one, other).Concat(Missing(other, one));

        static IEnumerable<SequenceCaption> Missing(IReadOnlyList<SequenceCaption> from, IReadOnlyList<SequenceCaption> to)
        {
            var known = to.ToDictionary(cue => cue.Id, StringComparer.Ordinal);
            return from.Where(cue => !known.TryGetValue(cue.Id, out var same) || !ReferenceEquals(cue, same) && !Same(cue, same));
        }
    }

    private static SequenceCaption Join(SequenceCaption cue, SequenceCaption seen, SequenceCaption now, SequenceCaption? first, SequenceCaption? last, decimal lead)
    {
        var placed = Move(now, lead) with { StartSeconds = 0, EndSeconds = 0 };
        placed = placed with
        {
            StartSeconds = now.StartSeconds == seen.StartSeconds ? cue.StartSeconds : now.StartSeconds + lead,
            EndSeconds = now.EndSeconds == seen.EndSeconds ? cue.EndSeconds : now.EndSeconds + lead
        };
        if (cue.Words is null || placed.Words is null) return placed;
        var full = cue.Words.ToDictionary(word => word.Index);
        return placed with
        {
            Text = string.Join(' ', new[] { first?.Text, now.Text, last?.Text }.Where(text => text is not null)),
            Words = [.. first?.Words ?? [], .. placed.Words.Select(word => full.TryGetValue(word.Index, out var whole)
                ? whole with { Shown = word.Shown } : word), .. last?.Words ?? []]
        };
    }

    private static SequenceCaption? Hidden(SequenceCaption cue, SequenceCaption seen, bool after)
    {
        if (cue.Words is null || seen.Words is not { Count: > 0 } words) return null;
        var kept = Keep(cue, word => after ? word.Index > words[^1].Index : word.Index < words[0].Index);
        // Never past the caption itself: a word can end a few hundredths after the next one began.
        return kept is null ? null : kept with { StartSeconds = Math.Max(cue.StartSeconds, kept.Words!.Min(word => word.StartSeconds)),
            EndSeconds = Math.Min(cue.EndSeconds, kept.Words!.Max(word => word.EndSeconds)) };
    }

    /// <summary>What a segment at its widest has to remember of <paramref name="asked"/>: nothing, when its captions show it.</summary>
    internal static CaptionRest? Hint(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked) =>
        Style(captions, default) is { } style && (style.MaxWords < asked.MaxWords || asked.EndAtSentence || asked.BreakBefore is not null)
            ? new(Math.Max(style.MaxWords!.Value, asked.MaxWords), EndAtSentence: asked.EndAtSentence, BreakBefore: asked.BreakBefore) : null;

    /// <summary>The same, with the words in a block that the captions show now: from here on they may be too few to show it.</summary>
    internal static CaptionAsk Asked(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked) => asked with { MaxWords = Style(captions, asked)?.MaxWords ?? 0 };

    /// <summary>How the captions of words were asked for. Null when there is none.</summary>
    private static CaptionRest? Style(IReadOnlyList<SequenceCaption> captions, CaptionAsk asked)
    {
        var spoken = captions.Where(cue => cue.Words is not null).ToArray();
        if (spoken.Length == 0) return null;
        // Words and not pieces of text, as a block is made: the words of a block are never more than what was asked, and the pieces may be, in a word written as
        // many, in a caption corrected by hand and in those of before the pieces counted. Where the words say less than was asked, Hint keeps it.
        var most = Math.Max(1, spoken.Max(cue => cue.Words!.Count(word => word.Shown != 0)));
        var texts = spoken.SelectMany(Changed).Where(Asks).ToArray();
        // One caption with a place of its own does not say where the others go.
        return new(Math.Min(Math.Max(most, asked.MaxWords), MaxWordsPerBlock), spoken.GroupBy(cue => cue.Position).MaxBy(group => group.Count())!.Key, texts.Length == 0 ? null : texts,
            EndAtSentence: asked.EndAtSentence, BreakBefore: asked.BreakBefore);
    }

    /// <summary>The words of a caption that say something else than the transcript.</summary>
    private static IEnumerable<CaptionWordText> Changed(SequenceCaption cue)
    {
        foreach (var (word, shown) in Read(cue))
            if (string.Join(' ', shown) is var text && text != string.Join(' ', Pieces(word.Text))) yield return new(word.Index, text);
    }

    /// <summary>A sentence written over one word is more than the request takes for it: that caption is kept as it is.</summary>
    private static bool Asks(CaptionWordText text) => text.Text.Length <= 100 && !text.Text.Any(char.IsControl);

    /// <summary>Null when the request would be refused, which only says that the captions did not come from it.</summary>
    private static IReadOnlyList<SequenceCaption>? TryMake(CaptionRest style, IReadOnlyList<SegmentSeam>? seams, decimal start, decimal end, AssemblyTranscript transcript)
    {
        try { return Make(style, seams, start, end, transcript); }
        catch (ArgumentException) { return null; }
    }

    /// <summary>The text somebody wrote, or a caption of theirs, that is not on screen now.</summary>
    internal static bool HasOwn(IReadOnlyList<SequenceCaption> captions, decimal start, decimal end) =>
        captions.Where(cue => cue.StartSeconds < start || cue.EndSeconds > end).ToArray() is { Length: > 0 } outside &&
        outside.Any(cue => cue.Words is null || Changed(cue).Any());

    private static IReadOnlyList<SequenceCaption> Make(CaptionRest style, IReadOnlyList<SegmentSeam>? seams, decimal start, decimal end, AssemblyTranscript transcript, bool byWords = false)
    {
        var words = transcript.Words.Where(word => SequenceSeams.Holds(start, end, seams, word)).ToArray();
        if (words.Length == 0) return [];
        var inside = words.Select(word => word.Index).ToHashSet();
        var breaks = style.BreakBefore?.Where(inside.Contains).ToArray();
        return Generate(new(new(Guid.Empty, null, null, "", start, end, null, []), 0, null, null, true, Seams: seams),
            new(Guid.Empty, transcript.RevisionId, transcript.ContentHash, style.MaxWords!.Value, Position: style.Position,
                Texts: style.Texts?.Where(text => inside.Contains(text.WordIndex)).ToArray(), EndAtSentence: style.EndAtSentence, BreakBefore: breaks),
            transcript with { Words = words }, byWords: byWords).Input.Captions;
    }

    private static string Rename(HashSet<string> used, SequenceCaption cue) => used.Add(cue.Id) ? cue.Id : NewId(used, cue.Words?[0].Index ?? 0);

    private static SequenceCaption Move(SequenceCaption cue, decimal by) => by == 0 ? cue : cue with
    {
        StartSeconds = Clean(cue.StartSeconds + by), EndSeconds = Clean(cue.EndSeconds + by),
        Words = cue.Words?.Select(word => word with { StartSeconds = Clean(word.StartSeconds + by), EndSeconds = Clean(word.EndSeconds + by) }).ToArray()
    };

    /// <summary>Going away by thirds of a second and coming back leaves a crumb in the last digit, which would be stored.</summary>
    internal static decimal Clean(decimal seconds) => decimal.Round(seconds, 9) is var tidy && Math.Abs(seconds - tidy) < 1e-20m ? tidy : seconds;

    private sealed class NearDecimal : JsonConverter<decimal>
    {
        public override decimal Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) => reader.GetDecimal();
        public override void Write(Utf8JsonWriter writer, decimal value, JsonSerializerOptions options)
        {
            var near = decimal.Round(value, SameDigits);
            // The same number written with more zeros is the same number.
            writer.WriteNumberValue(near == 0 ? 0 : near / 1.0000000000000000000000000000m);
        }
    }
}
