using System.Globalization;
using System.Text;
using ClipForge.Core.Animation;

namespace ClipForge.Core.Transcripts;

/// <summary>A paragraph of the approved script and the stretch of the audio where it is spoken.</summary>
public sealed record SpokenParagraph(Guid Id, string Text, double StartSeconds, double EndSeconds);

/// <summary>What the caption should write for one word of the transcript; <see cref="Text"/> null takes the word away.</summary>
public sealed record SpellingFix(int Word, string? Text);

/// <summary>A stretch where something else may have been said: a person listens and decides.</summary>
/// <param name="FirstWord">First word of the transcript there, or null when it has none for <paramref name="Script"/>.</param>
/// <param name="Heard">What was heard: by the pass without a hint, when it is the one that differs.</param>
public sealed record SpellingDifference(Guid ParagraphId, int? FirstWord, int? LastWord, string Heard, string Script);

/// <param name="DifferentBefore">Words that differ from the script (changed, missing or extra) as heard, and with the fixes.</param>
public sealed record ScriptSpellingResult(
    IReadOnlyList<SpellingFix> Fixes, IReadOnlyList<SpellingDifference> Left, int ScriptWords, int DifferentBefore, int DifferentAfter);

/// <summary>
/// Proposes the spelling of the approved script for the words of a narration transcript (docs/index.html#animacao-legendas).
/// It never touches the transcript nor a time: the result says only what to write for a word index.
/// <para>
/// Script and transcript are aligned in order, and a word may only meet a paragraph spoken at that moment. Between two
/// words that are the same, a stretch is fixed whole or not at all, and only when it sounds alike: a caption that writes
/// the script over something else that was said would hide a voice mistake, so that stretch goes to <c>Left</c>.
/// </para>
/// <para>
/// A transcript made with the script as a hint may write the script over a voice mistake by itself. Only a pass without
/// the hint says what the voice said, so where that one differs no word is changed, and the stretch goes to <c>Left</c> too.
/// The case, the accent and the punctuation of a word that is already the one of the script are never in doubt.
/// </para>
/// </summary>
public static class ScriptSpelling
{
    /// <summary>How far outside its paragraph Whisper may put a word.</summary>
    private const double TimeSlackSeconds = 0.4;
    /// <summary>Two different words of a stretch, letter by letter, from which they are the same word misheard.</summary>
    private const double AlikeLetters = 0.5;
    /// <summary>Joining or splitting words needs more evidence than changing one.</summary>
    private const double AlikeJoined = 0.6;
    private const double GapCost = 0.6;
    private const double JoinCost = 0.1;
    private const int MaxJoined = 3;

    /// <summary>The spelling of a transcript made without a hint, which is its own check.</summary>
    public static ScriptSpellingResult Propose(IReadOnlyList<SpokenParagraph> paragraphs, IReadOnlyList<TranscriptWordSnapshot> words) =>
        Propose(paragraphs, words, words);

    /// <param name="spoken">What a pass without a hint heard in the same audio, or null when there is none: then no word is changed.</param>
    public static ScriptSpellingResult Propose(IReadOnlyList<SpokenParagraph> paragraphs, IReadOnlyList<TranscriptWordSnapshot> words,
        IReadOnlyList<TranscriptWordSnapshot>? spoken)
    {
        var script = paragraphs.SelectMany((paragraph, owner) => Tokens(paragraph.Text).Select(text => new Token(owner, text, Key(text))))
            .Where(token => token.Key.Length > 0).ToArray();
        var heard = HeardWords(words);
        var fixes = new SortedDictionary<int, string?>();
        var left = new List<(int At, SpellingDifference Difference)>();
        var steps = Align(paragraphs, script, heard);
        // The words of the script that nobody can say were spoken, because the pass without a hint heard something else.
        var doubted = new bool[script.Length];
        if (spoken is null) Array.Fill(doubted, true);
        else if (!ReferenceEquals(spoken, words))
        {
            var plain = HeardWords(spoken);
            foreach (var stretch in Stretches(Align(paragraphs, script, plain)).Where(stretch => !stretch.All(step => step.Alike)))
            {
                stretch.ForEach(step => doubted.AsSpan(step.Script).Fill(true));
                left.AddRange(Differences(stretch, plain, own: false));
            }
        }

        foreach (var stretch in Stretches(steps))
        {
            var doubts = stretch.SelectMany(step => doubted[step.Script]).ToArray();
            if (stretch[0].Same || stretch.All(step => step.Alike) && !doubts.Contains(true)) stretch.ForEach(Write);
            // A stretch the other pass already pointed out, whole, is not told twice.
            else if (spoken is null || (doubts.Length == 0 ? !Told(stretch) : doubts.Contains(false))) left.AddRange(Differences(stretch, heard, own: true));
        }

        var shown = words.Select(word => fixes.TryGetValue(word.Index, out var text) ? text : word.Text);
        var wanted = script.Select(token => Shown(token.Text)).ToArray();
        return new([.. fixes.Select(fix => new SpellingFix(fix.Key, fix.Value))], [.. left.OrderBy(item => item.At).Select(item => item.Difference)], script.Length,
            Distance<string>(wanted, [.. words.Select(word => Shown(word.Text)).Where(HasText)]),
            Distance<string>(wanted, [.. shown.SelectMany(text => Tokens(text ?? "")).Select(Shown).Where(HasText)]));

        void Write(Step step)
        {
            var text = string.Join(' ', script[step.Script].Select(token => token.Text));
            var own = heard[step.Heard];
            // The longest of the joined words keeps the text: the shorter ones are its loose syllables.
            var keeper = own.MaxBy(item => item.Word.EndSeconds - item.Word.StartSeconds)!.Word;
            foreach (var item in own)
            {
                var written = item.Word == keeper ? text : null;
                if (written != item.Word.Text.Trim()) fixes[item.Word.Index] = written;
            }
        }

        bool Told(List<Step> extra) => extra.SelectMany(step => heard[step.Heard]).All(item =>
            left.Any(told => told.Difference.FirstWord <= item.Word.Index && told.Difference.LastWord >= item.Word.Index));

        // The indexes are always of the transcript: those of the other pass mean nothing to a caption.
        IEnumerable<(int, SpellingDifference)> Differences(List<Step> stretch, Heard[] pass, bool own) => stretch
            .GroupBy(step => step.Owner).Select(group =>
            {
                var said = group.SelectMany(step => pass[step.Heard]).ToArray();
                // Words that are not in the script are found by their moment.
                var there = own ? said : [.. steps.Where(step => group.Any(other => Overlap(step.Script, other.Script))
                    || step.Script.Start.Value == step.Script.End.Value && heard[step.Heard].Any(item => said.Any(other => SameMoment(item.Word, other.Word)))).SelectMany(step => heard[step.Heard])];
                return (group.First().Script.Start.Value, new SpellingDifference(paragraphs[group.Key].Id, there.FirstOrDefault()?.Word.Index,
                    there.LastOrDefault()?.Word.Index, string.Join(' ', said.Select(item => item.Word.Text)),
                    string.Join(' ', group.SelectMany(step => script[step.Script]).Select(token => token.Text))));
            });
    }

    /// <summary>How many words were changed, missed or added, whatever the case, the accent and the punctuation.</summary>
    public static int DifferentWords(IReadOnlyList<SpokenParagraph> paragraphs, IReadOnlyList<TranscriptWordSnapshot> words) =>
        Distance<string>([.. paragraphs.SelectMany(paragraph => Tokens(paragraph.Text)).Select(Key).Where(HasText)], [.. HeardWords(words).Select(word => word.Key)]);

    // A word of signs alone («—») is no word of the script: it neither matches nor counts.
    private static Heard[] HeardWords(IReadOnlyList<TranscriptWordSnapshot> words) =>
        [.. words.Select(word => new Heard(word, Key(word.Text))).Where(item => item.Key.Length > 0)];

    /// <summary>Each equal word by itself, and what is between two of them together: it is fixed whole or not at all.</summary>
    private static IEnumerable<List<Step>> Stretches(List<Step> steps)
    {
        for (var at = 0; at < steps.Count;)
        {
            var end = at + 1;
            while (!steps[at].Same && end < steps.Count && !steps[end].Same) end++;
            yield return steps.GetRange(at, end - at);
            at = end;
        }
    }

    private static bool SameMoment(TranscriptWordSnapshot a, TranscriptWordSnapshot b) => a.StartSeconds < b.EndSeconds && b.StartSeconds < a.EndSeconds;

    private static bool Overlap(Range a, Range b) => a.Start.Value < b.End.Value && b.Start.Value < a.End.Value;

    /// <summary>The cheapest way to read the script over the transcript, in order.</summary>
    private static List<Step> Align(IReadOnlyList<SpokenParagraph> paragraphs, Token[] script, Heard[] heard)
    {
        var cost = new float[script.Length + 1, heard.Length + 1];
        var from = new (byte Script, byte Heard)[script.Length + 1, heard.Length + 1];
        for (var i = 0; i <= script.Length; i++)
        {
            for (var j = 0; j <= heard.Length; j++)
            {
                if (i == 0 && j == 0) continue;
                var best = float.MaxValue;
                (byte, byte) step = default;
                void Try(int a, int b, double extra)
                {
                    var total = cost[i - a, j - b] + (float)extra;
                    if (total < best) (best, step) = (total, ((byte)a, (byte)b));
                }

                if (i > 0 && j > 0 && Near(i - 1, j - 1))
                {
                    Try(1, 1, 1 - Alike(script[i - 1].Key, heard[j - 1].Key));
                    for (var k = 2; k <= MaxJoined; k++)
                    {
                        if (j >= k && Near(i - 1, j - k) && AlikeWhenJoined(script[i - 1].Key, [.. heard[(j - k)..j].Select(item => item.Key)]) is { } split)
                            Try(1, k, 1 - split + JoinCost);
                        if (i >= k && script[i - k].Owner == script[i - 1].Owner
                            && AlikeWhenJoined(heard[j - 1].Key, [.. script[(i - k)..i].Select(item => item.Key)]) is { } joined)
                            Try(k, 1, 1 - joined + JoinCost);
                    }
                }
                if (i > 0) Try(1, 0, GapCost);
                if (j > 0) Try(0, 1, GapCost);
                (cost[i, j], from[i, j]) = (best, step);
            }
        }

        var steps = new List<Step>();
        for (var (i, j) = (script.Length, heard.Length); i > 0 || j > 0;)
        {
            var (a, b) = from[i, j];
            var alike = a == 0 || b == 0 ? 0 : Alike(string.Concat(script[(i - a)..i].Select(item => item.Key)), string.Concat(heard[(j - b)..j].Select(item => item.Key)));
            var owner = script.Length == 0 ? 0 : script[Math.Clamp(i - 1, 0, script.Length - 1)].Owner;
            var fits = string.Join(' ', script[(i - a)..i].Select(item => item.Text)).Length <= AnimationCaptionFix.MaxTextLength;
            steps.Add(new(new(i - a, i), new(j - b, j), owner, a == 1 && b == 1 && alike >= 1 && fits, alike >= AlikeLetters && fits));
            (i, j) = (i - a, j - b);
        }
        steps.Reverse();
        return paragraphs.Count == 0 ? [] : steps;

        bool Near(int token, int word)
        {
            var paragraph = paragraphs[script[token].Owner];
            var middle = (heard[word].Word.StartSeconds + heard[word].Word.EndSeconds) / 2;
            return middle >= paragraph.StartSeconds - TimeSlackSeconds && middle <= paragraph.EndSeconds + TimeSlackSeconds;
        }
    }

    private static string[] Tokens(string text) => text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);

    /// <summary>The numbers in words of both languages, by <see cref="Key"/>: many look like another one («seis» and «sete», «sixty» and «sixteen»).</summary>
    private static readonly HashSet<string> Numbers =
    [
        "dois", "duas", "tres", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze", "treze", "catorze", "quatorze", "quinze",
        "dezesseis", "dezessete", "dezoito", "dezenove", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa",
        "cem", "cento", "duzentos", "duzentas", "trezentos", "trezentas", "quatrocentos", "quatrocentas", "quinhentos", "quinhentas", "seiscentos",
        "seiscentas", "setecentos", "setecentas", "oitocentos", "oitocentas", "novecentos", "novecentas", "mil", "milhao", "milhoes", "bilhao", "bilhoes",
        "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
        "seventeen", "eighteen", "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred", "thousand",
        "million", "billion",
    ];

    /// <summary>How alike two words are, 0–1, by letters. Numbers are exact or nothing: 2024 and 2025 are not a spelling.</summary>
    private static double Alike(string a, string b)
    {
        if (a == b) return 1;
        if (a.Any(char.IsDigit) || b.Any(char.IsDigit) || Numbers.Contains(a) && Numbers.Contains(b)) return 0;
        var longest = Math.Max(a.Length, b.Length);
        // The difference in length alone already rules most pairs out.
        return Math.Abs(a.Length - b.Length) > longest / 2 ? 0 : 1 - Distance(a.AsSpan(), b.AsSpan()) / (double)longest;
    }

    /// <summary>Null when a part alone is as good: the others are then words of their own, that joining would swallow.</summary>
    private static double? AlikeWhenJoined(string whole, string[] parts) =>
        Alike(whole, string.Concat(parts)) is >= AlikeJoined and var alike && parts.All(part => Alike(whole, part) < alike) ? alike : null;

    /// <summary>Letters and digits, without case or accent.</summary>
    private static string Key(string text)
    {
        var key = new StringBuilder(text.Length);
        foreach (var letter in text.Normalize(NormalizationForm.FormD))
        {
            if (char.IsLetterOrDigit(letter)) key.Append(char.ToLowerInvariant(letter));
        }
        return key.ToString();
    }

    /// <summary>As a caption draws it: without the punctuation the caption takes away (displayWord of chunks.ts).</summary>
    private static string Shown(string text) => text.Trim().Trim(',', '.', ';', ':', '…');

    private static bool HasText(string text) => text.Any(char.IsLetterOrDigit);

    private static int Distance<T>(ReadOnlySpan<T> a, ReadOnlySpan<T> b) where T : IEquatable<T>
    {
        var row = new int[b.Length + 1];
        for (var j = 0; j <= b.Length; j++) row[j] = j;
        for (var i = 1; i <= a.Length; i++)
        {
            var diagonal = row[0];
            row[0] = i;
            for (var j = 1; j <= b.Length; j++)
            {
                var above = row[j];
                row[j] = Math.Min(Math.Min(above, row[j - 1]) + 1, diagonal + (a[i - 1].Equals(b[j - 1]) ? 0 : 1));
                diagonal = above;
            }
        }
        return row[b.Length];
    }

    private sealed record Token(int Owner, string Text, string Key);
    private sealed record Heard(TranscriptWordSnapshot Word, string Key);
    /// <param name="Same">The same letters, whatever the case, the accent or the punctuation.</param>
    private sealed record Step(Range Script, Range Heard, int Owner, bool Same, bool Alike);
}
