using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Transcripts;

namespace ClipForge.Core.Animation;

/// <summary>
/// One entry of <c>audio.narration.captionFixes</c> (v2): what the caption writes for one word of the transcript, by its
/// index. <see cref="Text"/> null means the word is not written. The transcript revision, the index and the time of the word
/// never change (docs/index.html#animacao-legendas).
/// </summary>
public sealed record AnimationCaptionFix(int Word, string? Text)
{
    /// <summary>Every word of a 20 min narration, with room.</summary>
    public const int MaxFixes = 6000;
    public const int MaxTextLength = CaptionText.MaxLength;
}

/// <summary>Reads and resolves the caption fixes. Twin of animation/src/validate/caption-fixes.ts.</summary>
internal sealed partial class AnimationDocumentValidation
{
    private static readonly string[] CaptionFixFields = ["word", "text", "hide"];

    private readonly List<(string Path, AnimationCaptionFix Fix)> captionFixes = [];

    private void ReadCaptionFixes(JsonElement narration, string narrationPath)
    {
        if (!narration.TryGetProperty("captionFixes", out var list))
        {
            return;
        }

        var path = narrationPath + "/captionFixes";
        if (!reader.RequireArray(list, path, "captionFixes"))
        {
            return;
        }

        var count = list.GetArrayLength();
        if (count > AnimationCaptionFix.MaxFixes)
        {
            sink.Error(AnimationIssueCodes.SchemaArrayLength, path,
                $"captionFixes tem {count} correções; o máximo é {AnimationCaptionFix.MaxFixes}.",
                expected: AnimationFieldReader.Range(0, AnimationCaptionFix.MaxFixes), actual: JsonValue.Create(count));
            return;
        }

        var seen = new HashSet<int>();
        var index = 0;
        foreach (var item in list.EnumerateArray())
        {
            var itemPath = AnimationJsonPointer.Append(path, index++);
            if (ReadCaptionFix(item, itemPath) is not { } fix)
            {
                continue;
            }

            if (!seen.Add(fix.Word))
            {
                sink.Error(AnimationIssueCodes.SchemaDuplicate, itemPath + "/word", $"A palavra {fix.Word} já tem uma correção.",
                    actual: JsonValue.Create(fix.Word), hint: "Deixe uma correção por palavra.");
            }

            captionFixes.Add((itemPath, fix));
        }
    }

    private AnimationCaptionFix? ReadCaptionFix(JsonElement item, string path)
    {
        if (!reader.RequireObject(item, path, "A correção da legenda"))
        {
            return null;
        }

        var errors = sink.ErrorCount;
        reader.CheckUnknown(item, path, CaptionFixFields);
        var word = 0;
        if (reader.TryGetRequired(item, "word", path, out var wordElement, hint: "Use o índice da palavra na transcrição."))
        {
            reader.TryInteger(wordElement, path + "/word", 0, int.MaxValue, out word);
        }

        string? text = null;
        var hasText = item.TryGetProperty("text", out var textElement);
        if (hasText && reader.TryText(textElement, path + "/text", 1, AnimationCaptionFix.MaxTextLength, out var written))
        {
            // One line of visible text: a caption word made of spaces or with a line break would break the block it is in.
            if (written.Any(char.IsControl) || IsSpace(written[0]) || IsSpace(written[^1]))
            {
                sink.Error(AnimationIssueCodes.SchemaFormat, path + "/text", "O texto da legenda é uma linha, sem espaço nas pontas.",
                    actual: JsonValue.Create(written), hint: "Para tirar a palavra da legenda, use \"hide\": true.");
            }

            text = written;
        }

        var hides = false;
        var hasHide = item.TryGetProperty("hide", out var hideElement);
        var hideRead = hasHide && reader.TryBoolean(hideElement, path + "/hide", out hides);
        if (hasText == hasHide || hideRead && !hides)
        {
            sink.Error(AnimationIssueCodes.NarrationCaptionFixAmbiguous, path, "Uma correção traz text ou hide: true, um dos dois.",
                hint: "{ \"word\": 12, \"text\": \"backup\" } troca o que aparece; { \"word\": 12, \"hide\": true } tira da legenda.");
        }

        return sink.ErrorCount == errors ? new(word, text) : null;
    }

    /// <summary>The words of the transcript exist only after the lookups, so the range is checked last.</summary>
    private void CheckCaptionFixRange()
    {
        var last = transcript!.Words.Count - 1;
        foreach (var (path, fix) in captionFixes.Where(item => item.Fix.Word > last))
        {
            sink.Error(AnimationIssueCodes.NarrationCaptionFixOutOfRange, path + "/word",
                $"A transcrição não tem a palavra {fix.Word}.", expected: AnimationFieldReader.Range(0, last), actual: JsonValue.Create(fix.Word),
                hint: "Os índices valem para esta revisão da transcrição. Narração nova pede correções novas.");
        }
    }

    /// <summary>What the captions write for each word: heard, fixed, or nothing (an empty text) when it is hidden.</summary>
    private string CaptionText(int index, string heard) =>
        captionTexts.TryGetValue(index, out var written) ? written ?? "" : heard;

    /// <summary>What JavaScript's trim takes away, so that the two validators refuse the same texts.</summary>
    private static bool IsSpace(char value) => char.IsWhiteSpace(value) || value == '\uFEFF';

    private Dictionary<int, string?> captionTexts => field ??= captionFixes.ToDictionary(item => item.Fix.Word, item => item.Fix.Text);
}
