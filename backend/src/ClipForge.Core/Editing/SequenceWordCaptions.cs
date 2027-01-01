using System.Numerics;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Editing;

/// <summary>One transcribed word inside a caption (docs/index.html#legenda-por-palavra). <see cref="Text"/> is what the
/// transcript says and never changes; what the viewer reads is the caption's own text.</summary>
/// <param name="Shown">How many whitespace-separated pieces of the caption text belong to this word; null means one.
/// Zero is a word that is heard and not written: it keeps the previous word lit.</param>
public sealed record CaptionWord([property: JsonRequired] int Index, [property: JsonRequired] decimal StartSeconds,
    [property: JsonRequired] decimal EndSeconds, [property: JsonRequired] string Text,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Shown = null);

/// <summary>Colour and size of the word being spoken. Only captions with <see cref="SequenceCaption.Words"/> use it.</summary>
/// <param name="Box">Absent, the word only changes colour and size.</param>
public sealed record CaptionHighlight([property: JsonRequired] string Color, [property: JsonRequired] double Scale,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionWordBox? Box = null);

/// <summary>A box around the word being spoken, and how both come in (docs/index.html#legenda-caixa). It goes from word to word on
/// the clock of the transcript. Measures are in pixels of the finished video at the size of a word at rest.</summary>
/// <param name="MoveFrames">Length of the entrance, at 30 frames per second. Zero has no movement.</param>
/// <param name="Overshoot">How far past its final scale the word goes before it settles.</param>
/// <param name="Border">Thickness of a hollow box. Null is a filled one.</param>
/// <param name="EnterScale">Where a word that is alone on screen starts. Null is its size at rest, like every other word.</param>
public sealed record CaptionWordBox([property: JsonRequired] string Color, [property: JsonRequired] double Radius,
    [property: JsonRequired] double PaddingX, [property: JsonRequired] double PaddingY, [property: JsonRequired] int MoveFrames,
    [property: JsonRequired] double Overshoot,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? Border = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? EnterScale = null);

/// <summary>Builds captions from the words of a transcript revision. Without the two indexes, the whole segment.</summary>
/// <param name="MaxWords">Counted in what is shown: a word written as four takes the place of four. One that alone passes it has a block of its own.</param>
/// <param name="EndAtSentence">A sentence also closes the block. Absent, as always, it does not.</param>
/// <param name="BreakBefore">Words, by index, that start a block.</param>
public sealed record WordCaptions(Guid SegmentId, [property: JsonRequired] Guid TranscriptRevisionId,
    [property: JsonRequired] string ContentHash, [property: JsonRequired] int MaxWords,
    int? StartWordIndex = null, int? EndWordIndex = null, CaptionPosition? Position = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionWordText[]? Texts = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? EndAtSentence = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int[]? BreakBefore = null) : AssemblyOperation;

/// <summary>What the viewer reads instead of a transcribed word. Empty text is a word that is heard and not written.</summary>
public sealed record CaptionWordText([property: JsonRequired] int WordIndex, [property: JsonRequired] string Text);

/// <summary>The frames in which one word is lit, and the pieces of the caption text it owns.</summary>
public sealed record WordHighlight(int FirstPiece, int Pieces, long From, long To);

/// <summary>Captions whose words keep their own time. The clock always comes from the transcript's word indexes;
/// changing the displayed text only changes which pieces of text each word owns.</summary>
public static partial class SequenceWordCaptions
{
    public const int MaxWordsPerBlock = 12;
    public const double MaxScale = 1.5;
    public const double MaxBoxRadius = 80;
    public const double MaxBoxPadding = 60;
    public const double MaxBoxBorder = 20;
    public const int MaxMoveFrames = 15;
    public const double MaxOvershoot = .3;
    public const double MinEnterScale = .3;
    private const decimal Pause = .75m;
    // Whisper leaves a few hundredths between words of the same breath: without the bridge, the caption would blink.
    private const decimal Bridge = .1m;
    private const long HoldFrames = 3;

    public static string[] Pieces(string text) => text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);

    internal static void Validate(CaptionHighlight highlight)
    {
        if (!SequenceFinishing.IsColor(highlight.Color)) throw new ArgumentException("A cor do destaque deve ser RGB, como #FFD400.");
        SequenceFinishing.Range(highlight.Scale, 1, MaxScale, "Escala do destaque");
        if (highlight.Box is not { } box) return;
        if (!SequenceFinishing.IsColor(box.Color)) throw new ArgumentException("A cor da caixa deve ser RGB, como #FFD400.");
        SequenceFinishing.Range(box.Radius, 0, MaxBoxRadius, "Canto da caixa");
        SequenceFinishing.Range(box.PaddingX, 0, MaxBoxPadding, "Folga da caixa nos lados");
        SequenceFinishing.Range(box.PaddingY, 0, MaxBoxPadding, "Folga da caixa em cima e embaixo");
        SequenceFinishing.Range(box.MoveFrames, 0, MaxMoveFrames, "Duração do movimento");
        SequenceFinishing.Range(box.Overshoot, 0, MaxOvershoot, "Passada do movimento");
        if (box.Border is { } border) SequenceFinishing.Range(border, 2, MaxBoxBorder, "Espessura da caixa");
        if (box.EnterScale is { } enter) SequenceFinishing.Range(enter, MinEnterScale, 1, "Tamanho de entrada da palavra sozinha");
    }

    /// <summary>The scale of the word on each frame since it was lit: up fast, a little past the target, then it settles. The
    /// browser draws the preview with the same arithmetic (frontend/src/sequence/captions/sequenceWordBox.ts, fixture word-box.json).</summary>
    public static double EntranceScale(double from, double scale, double overshoot, int moveFrames, long frame)
    {
        if (frame >= moveFrames) return scale;
        const double rise = .6;
        // The first frame has already moved: waiting for the second one would light the word a frame late.
        var time = (Math.Max(0, frame) + 1d) / (moveFrames + 1);
        var peak = scale + overshoot;
        if (time < rise) return from + (peak - from) * (1 - Math.Pow(1 - time / rise, 3));
        var settling = (time - rise) / (1 - rise);
        return peak + (scale - peak) * settling * settling * (3 - 2 * settling);
    }

    internal static void ValidateText(string? text)
    {
        if (text is null || text.Length > 100 || text.Any(char.IsControl))
            throw new ArgumentException("O texto de uma palavra tem até 100 caracteres, sem quebra de linha. Texto vazio esconde a palavra.");
    }

    /// <param name="written">The captions that say how each word was corrected, when they are more than the ones on screen: a word that somebody wrote
    /// out of a caption has nothing on screen to say so, once the rest of that caption was cut.</param>
    /// <param name="byWords">Only to read a memory of before the text counted (<see cref="CaptionRest.CountsText"/>).</param>
    internal static AssemblySegment Generate(AssemblySegment entry, WordCaptions request, AssemblyTranscript transcript, IReadOnlyList<SequenceCaption>? written = null, bool byWords = false)
    {
        if (request.MaxWords is < 1 or > MaxWordsPerBlock)
            throw new ArgumentException($"Informe de 1 a {MaxWordsPerBlock} palavras por bloco.");
        var input = entry.Input;
        var words = request.StartWordIndex is int first
            ? transcript.Words.Skip(first).Take(request.EndWordIndex!.Value - first + 1).Select(word => SequenceSeams.Fit(entry, word)).ToArray()
            : transcript.Words.Select(word => SequenceSeams.Inside(entry, word)).OfType<AssemblyWord>().ToArray();
        if (words.Length == 0) throw new ArgumentException("A transcrição não tem palavras dentro deste trecho.");

        // A new block size must not throw away the text someone already corrected for these words.
        var corrected = new Dictionary<int, string[]>();
        foreach (var (word, shown) in (written ?? input.Captions).SelectMany(Read)) corrected[word.Index] = shown;

        foreach (var item in request.Texts ?? [])
        {
            if (item is null || Array.FindIndex(words, word => word.Index == item.WordIndex) < 0)
                throw new ArgumentException($"A palavra {item?.WordIndex} não está no intervalo legendado.");
            ValidateText(item.Text);
            corrected[item.WordIndex] = Pieces(item.Text);
        }

        foreach (var index in request.BreakBefore ?? [])
            if (Array.FindIndex(words, word => word.Index == index) < 0) throw new ArgumentException($"A palavra {index}, que começaria um bloco, não está no intervalo legendado.");

        var kept = request.StartWordIndex is null ? [] : Outside(input, words);
        var usedIds = kept.Select(cue => cue.Id).ToHashSet(StringComparer.Ordinal);
        var blocks = new List<List<AssemblyWord>>();
        var open = new OpenBlock(new(request.MaxWords, request.EndAtSentence == true, request.BreakBefore), byWords);
        foreach (var word in words)
        {
            if (open.Takes(word, Shown(word))) blocks.Add([]);
            blocks[^1].Add(word);
        }
        var starts = blocks.Select(block => block[0].StartSeconds).ToArray();
        Apart(starts, SequenceSeams.Frame, input.EndSeconds);
        var cues = new List<SequenceCaption>();
        for (var i = 0; i < blocks.Count; i++)
        {
            var block = blocks[i];
            var text = string.Join(' ', block.SelectMany(Shown));
            if (text.Length == 0) continue;
            var start = Math.Max(input.StartSeconds, starts[i]);
            // A word without duration still needs one frame on screen.
            var end = Math.Min(input.EndSeconds, Math.Max(block.Max(word => word.EndSeconds), start + 1m / 30));
            // Transcribed words can overlap by a few hundredths: the next block takes the screen, and two are never there together.
            if (i + 1 < blocks.Count && starts[i + 1] is var next && next > start && next - end <= Bridge) end = next;
            cues.Add(new(NewId(usedIds, block[0].Index), start - input.StartSeconds, end - input.StartSeconds, text, request.Position,
                block.Select(word => new CaptionWord(word.Index, word.StartSeconds - input.StartSeconds,
                    word.EndSeconds - input.StartSeconds, word.Text, Count(Shown(word).Length))).ToArray()));
        }
        cues.InsertRange(0, kept.SelectMany(cue => Beside(cue, cues)).ToArray());
        if (cues.Count > SequenceAssembler.MaxCues) throw new ArgumentException($"O segmento passaria de {SequenceAssembler.MaxCues} cues.");
        if (cues.Any(cue => cue.Text.Length > SequenceAssembler.MaxCueText))
            throw new ArgumentException($"Um bloco passaria de {SequenceAssembler.MaxCueText} caracteres. Use menos palavras por bloco.");
        return entry with { Input = input with { Captions = cues.OrderBy(cue => cue.StartSeconds).ToArray() } };

        string[] Shown(AssemblyWord word) => corrected.TryGetValue(word.Index, out var pieces) ? pieces : Pieces(word.Text);
    }

    /// <summary>The block that is being filled. The one rule of where a block closes: the captions that are made follow it, and the ones a segment remembers are
    /// those that it would not give back.</summary>
    private sealed class OpenBlock(CaptionAsk asked, bool byWords = false)
    {
        private AssemblyWord? last;
        private int taken;
        private string said = "";

        /// <summary>Takes the word, and says whether it started another block. What counts is the text it shows, and one that alone passes the limit has a block of its own.</summary>
        public bool Takes(AssemblyWord word, string[] shows)
        {
            var size = byWords ? Math.Min(shows.Length, 1) : shows.Length;
            var starts = last is null || word.StartSeconds - last.EndSeconds > Pause || asked.BreakBefore?.Contains(word.Index) == true ||
                shows.Length != 0 && taken != 0 && (taken + size > asked.MaxWords || asked.EndAtSentence && SentenceEnd.Is(said, shows[0]));
            if (starts) taken = 0;
            last = word;
            taken += size;
            if (shows.Length != 0) said = shows[^1];
            return starts;
        }
    }

    /// <summary>The words of a caption with the pieces of text that each one shows.</summary>
    private static IEnumerable<(CaptionWord Word, string[] Shown)> Read(SequenceCaption cue)
    {
        var pieces = Pieces(cue.Text);
        var at = 0;
        foreach (var word in cue.Words ?? [])
        {
            yield return (word, pieces.Skip(at).Take(word.Shown ?? 1).ToArray());
            at += word.Shown ?? 1;
        }
    }

    /// <summary>Gives each block a moment of its own, in order, before <paramref name="end"/>. A word without duration starts with the next one, and without
    /// this both would be on screen: the later one waits a <paramref name="step"/>, or the earlier one comes before when the segment ends there.</summary>
    /// <param name="starts">In order. Only the ones that collide, or that start where nothing is shown anymore, change.</param>
    internal static void Apart<T>(T[] starts, T step, T end) where T : INumber<T>
    {
        for (var i = 1; i < starts.Length; i++)
            if (starts[i] <= starts[i - 1]) starts[i] = starts[i - 1] + step;
        for (var i = starts.Length - 1; i >= 0 && starts[i] >= end; i--) starts[i] = end -= step;
    }

    /// <summary>Changes what is displayed and keeps every time: only the ownership of the text is redistributed.</summary>
    internal static SequenceCaption Retext(SequenceCaption cue, string text)
    {
        // The same text, as when only the time changes, keeps what each word shows, also what somebody corrected by hand.
        if (cue.Words is not { } words || text == cue.Text) return cue with { Text = text };
        var previous = Pieces(cue.Text);
        var at = 0;
        var current = words.Select(word => string.Join(' ', previous.Skip(at).Take(Advance(word)))).ToArray();
        var shown = Align(current, Pieces(text));
        return cue with { Text = text, Words = words.Select((word, i) => word with { Shown = Count(shown[i]) }).ToArray() };

        int Advance(CaptionWord word) { var count = word.Shown ?? 1; at += count; return count; }
    }

    /// <summary>How many pieces of the new text belong to each word. Words that stayed the same anchor the text; what
    /// changed between two anchors is spread, in order, over the words that were there.</summary>
    public static int[] Align(IReadOnlyList<string> words, IReadOnlyList<string> pieces)
    {
        var shown = new int[words.Count];
        if (words.Count == 0) return shown;
        var left = words.Select(Key).ToArray();
        var right = pieces.Select(Key).ToArray();
        // Longest common subsequence: a repeated word in the middle of a rewritten sentence still finds its own time.
        var common = new int[left.Length + 1, right.Length + 1];
        for (var i = left.Length - 1; i >= 0; i--)
            for (var j = right.Length - 1; j >= 0; j--)
                common[i, j] = Same(i, j) ? common[i + 1, j + 1] + 1 : Math.Max(common[i + 1, j], common[i, j + 1]);
        int word = 0, piece = 0, wordRun = 0, pieceRun = 0;
        while (word < left.Length && piece < right.Length)
        {
            if (Same(word, piece) && common[word, piece] == common[word + 1, piece + 1] + 1)
            {
                Spread(wordRun, word, pieceRun, piece);
                shown[word]++;
                (wordRun, pieceRun) = (++word, ++piece);
            }
            else if (common[word + 1, piece] >= common[word, piece + 1]) word++;
            else piece++;
        }
        Spread(wordRun, left.Length, pieceRun, right.Length);
        return shown;

        bool Same(int i, int j) => left[i].Length != 0 && left[i] == right[j];

        void Spread(int fromWord, int toWord, int fromPiece, int toPiece)
        {
            var slots = toWord - fromWord;
            var count = toPiece - fromPiece;
            if (count == 0) return;
            // Text inserted where nobody spoke another word belongs to the word before it, or to the first one.
            if (slots == 0) { shown[Math.Max(0, fromWord - 1)] += count; return; }
            for (var j = 0; j < count; j++) shown[fromWord + (int)((long)j * slots / count)]++;
        }
    }

    /// <summary>The part of a caption that survives a cut. Words left outside take their displayed text with them.</summary>
    internal static SequenceCaption? Intersect(SequenceCaption cue, decimal start, decimal end)
    {
        var from = Math.Max(cue.StartSeconds, start) - start;
        var to = Math.Min(cue.EndSeconds, end) - start;
        if (cue.Words is not { } words) return cue with { StartSeconds = from, EndSeconds = to };
        var kept = Keep(cue, word => word.StartSeconds < end && word.EndSeconds > start ||
            word.StartSeconds == word.EndSeconds && word.StartSeconds >= start && word.StartSeconds < end);
        return kept is null ? null : kept with
        {
            StartSeconds = from, EndSeconds = to,
            Words = kept.Words!.Select(word => word with
            {
                StartSeconds = Math.Max(word.StartSeconds, start) - start, EndSeconds = Math.Min(word.EndSeconds, end) - start
            }).ToArray()
        };
    }

    /// <summary>At most one word per frame, in order, inside [from, to). Times are relative to the segment.</summary>
    public static IReadOnlyList<WordHighlight> Highlights(SequenceCaption cue, long from, long to)
    {
        var result = new List<WordHighlight>();
        var piece = 0;
        foreach (var word in cue.Words ?? [])
        {
            var count = word.Shown ?? 1;
            var start = Math.Clamp(Floor(word.StartSeconds), from, to);
            var end = Math.Clamp(Math.Max(Ceiling(word.EndSeconds), start + 1), from, to);
            if (result.Count != 0)
            {
                var last = result[^1];
                // Transcribed words can touch or overlap by a few hundredths: the next one always takes the frame.
                start = Math.Max(start, last.From);
                if (count == 0) { result[^1] = last with { To = Math.Max(last.To, end) }; continue; }
                result[^1] = last with { To = last.To > start || start - last.To <= HoldFrames ? start : last.To };
            }
            if (count != 0) result.Add(new(piece, count, start, end));
            piece += count;
        }
        if (result.Count != 0 && to - result[^1].To <= HoldFrames) result[^1] = result[^1] with { To = to };
        return result.Where(item => item.From < item.To).ToArray();
    }

    internal static void RequireWordsInside(SequenceCaption cue, long from, long to)
    {
        if (cue.Words is { } words && (Floor(words.Min(word => word.StartSeconds)) < from || Ceiling(words.Max(word => word.EndSeconds)) > to))
            throw new ArgumentException("As novas bordas deixariam palavras deste cue de fora. Troque só o texto ou refaça a legenda por palavra no intervalo.");
    }

    // The captions outside the requested words. A caption of words is divided; one without words has no safe place to cut.
    private static List<SequenceCaption> Outside(SequenceSegmentInput input, AssemblyWord[] words)
    {
        var first = words[0].Index;
        var last = words[^1].Index;
        var start = words[0].StartSeconds - input.StartSeconds;
        var end = words[^1].EndSeconds - input.StartSeconds;
        var kept = new List<SequenceCaption>();
        var ids = input.Captions.Select(cue => cue.Id).ToHashSet(StringComparer.Ordinal);
        foreach (var cue in input.Captions)
        {
            if (cue.Words is not null)
            {
                var before = Keep(cue, word => word.Index < first);
                var after = Keep(cue, word => word.Index > last);
                if (before is not null && before.Words!.Count == cue.Words.Count || after is not null && after.Words!.Count == cue.Words.Count)
                {
                    kept.Add(cue);
                    continue;
                }
                if (before is not null) kept.Add(before with { EndSeconds = Math.Min(cue.EndSeconds, before.Words!.Max(word => word.EndSeconds)) });
                if (after is not null)
                    kept.Add(after with { Id = before is null ? cue.Id : NewId(ids, after.Words![0].Index), StartSeconds = after.Words![0].StartSeconds });
            }
            else if (cue.EndSeconds <= start || cue.StartSeconds >= end) kept.Add(cue);
            else if (cue.StartSeconds < start || cue.EndSeconds > end)
                throw new ArgumentException($"O cue {cue.Id} atravessa a borda do intervalo. Remova-o antes ou escolha palavras que o cubram inteiro.");
        }
        return kept;
    }

    private static SequenceCaption? Keep(SequenceCaption cue, Func<CaptionWord, bool> keep)
    {
        // Each match is a piece with the space before it, so manual line breaks survive between the words that stay.
        var pieces = Piece().Matches(cue.Text).Select(match => match.Value).ToArray();
        var words = new List<CaptionWord>();
        var text = new System.Text.StringBuilder();
        var at = 0;
        foreach (var word in cue.Words!)
        {
            var count = word.Shown ?? 1;
            if (keep(word))
            {
                words.Add(word);
                foreach (var piece in pieces.Skip(at).Take(count)) text.Append(piece);
            }
            at += count;
        }
        if (words.Count == cue.Words.Count) return cue;
        var remaining = text.ToString().Trim();
        return remaining.Length == 0 ? null : cue with { Text = remaining, Words = words };
    }

    private static string NewId(HashSet<string> used, int index)
    {
        var id = $"w{index}";
        for (var suffix = 2; !used.Add(id); suffix++) id = $"w{index}-{suffix}";
        return id;
    }

    private static int? Count(int shown) => shown == 1 ? null : shown;
    private static string Key(string text) => NotWord().Replace(text, "").ToLowerInvariant();
    private static long Floor(decimal seconds) => SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, seconds, floor: true);
    private static long Ceiling(decimal seconds) => SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, seconds);

    [GeneratedRegex(@"\s*\S+")] private static partial Regex Piece();
    [GeneratedRegex(@"[^\p{L}\p{N}]")] private static partial Regex NotWord();
}
