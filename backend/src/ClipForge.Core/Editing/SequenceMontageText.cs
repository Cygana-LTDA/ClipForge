namespace ClipForge.Core.Editing;

// Captions by word and titles.
public static partial class SequenceMontage
{
    private sealed partial class Compiler
    {
        /// <param name="start">As asked, like <paramref name="end"/>: a seam that went to the frame grid did not change which words are of each side.</param>
        private int Speech(MontageSegment segment, string field, Guid id, decimal start, decimal end, AssemblySegment entry)
        {
            var own = segment.Captions;
            if (montage.Captions is not { } common)
            {
                if (own is not null) Problem($"{field}.captions", "Descreva a legenda em captions, no documento, antes de mudar um trecho.");
                return 0;
            }
            if (context.Transcript is not { } transcript)
            {
                if (montage.Transcript is null && !problems.Any(problem => problem.Field == "transcript"))
                    Problem("transcript", "A legenda exige a transcrição: o tempo de cada palavra vem dela.");
                return 0;
            }
            var spoken = transcript.Words.Where(word => SequenceSeams.Inside(entry, word) is not null).ToArray();
            if (own?.Enabled == false) return spoken.Length;
            // A cut through a word takes it out of the caption. A word the transcript only grazes says nothing worth a note.
            foreach (var word in transcript.Words.Where(word => word.StartSeconds < end && word.EndSeconds > end && end - word.StartSeconds >= .1m ||
                word.StartSeconds < start && word.EndSeconds > start && word.EndSeconds - start >= .1m))
                notes.Add(new("word-cut", field, FormattableString.Invariant(
                    $"O corte passa no meio de «{word.Text}» (palavra {word.Index}, de {word.StartSeconds} a {word.EndSeconds}), que fica sem legenda. ") +
                    "Mude o corte para incluir a palavra inteira, se ela deve aparecer."));
            if (spoken.Length == 0)
            {
                notes.Add(new("no-speech", field, "Não há palavras da transcrição neste trecho: ele fica sem legenda."));
                return 0;
            }
            var texts = spoken.Where(word => replacements.ContainsKey(word.Index)).Select(word => new CaptionWordText(word.Index, replacements[word.Index])).ToArray();
            usedReplacements.UnionWith(texts.Select(item => item.WordIndex));
            var breaks = spoken.Select(word => word.Index).Where(word => common.BreakBefore?.Contains(word) == true).ToArray();
            usedBreaks.UnionWith(breaks);
            transcripts[operations.Count] = transcript;
            Add($"{field}.captions", new WordCaptions(id, transcript.RevisionId, transcript.ContentHash, own?.MaxWords ?? common.MaxWords ?? 0,
                Position: own?.Position, Texts: texts.Length == 0 ? null : texts,
                EndAtSentence: common.EndAtSentence == true ? true : null, BreakBefore: breaks.Length == 0 ? null : breaks));
            var style = own?.Style ?? common.Style;
            var highlight = own?.Highlight ?? common.Highlight;
            if (style is not null || highlight is not null)
                Add($"{field}.captions", new SetTextFinish(id, new(CaptionStyle: style, Highlight: highlight)));
            return spoken.Length;
        }

        private void Captions(MontageCaptions? captions, string field)
        {
            if (captions is null) return;
            if (captions.MaxWords is null) Problem($"{field}.maxWords", $"Diga quantas palavras aparecem por vez, de 1 a {SequenceWordCaptions.MaxWordsPerBlock}.");
            Check(captions.MaxWords, captions.Style, captions.Highlight, field);
            for (var i = 0; i < (captions.BreakBefore?.Length ?? 0); i++)
                if (captions.BreakBefore![i] is not { } word || word < 0 || context.Transcript is { } transcript && word >= transcript.Words.Count)
                    Problem($"{field}.breakBefore[{i}]", "Informe o índice de uma palavra da transcrição.");
        }

        private void Captions(MontageSegmentCaptions? captions, string field)
        {
            if (captions is null) return;
            Check(captions.MaxWords, captions.Style, captions.Highlight, field);
            if (captions.Position is { } position && (!(position.X >= 0 && position.X <= geometry.Width) || !(position.Y >= 0 && position.Y <= geometry.Height)))
                Problem($"{field}.position", $"A posição fica no quadro de {geometry.Size}.");
        }

        private void Check(int? maxWords, FinishType? style, CaptionHighlight? highlight, string field)
        {
            if (maxWords is < 1 or > SequenceWordCaptions.MaxWordsPerBlock)
                Problem($"{field}.maxWords", $"Use de 1 a {SequenceWordCaptions.MaxWordsPerBlock} palavras por vez.");
            if (style is not null) Holds($"{field}.style", () => SequenceFinishing.Validate(style, geometry));
            if (highlight is not null) Holds($"{field}.highlight", () => SequenceWordCaptions.Validate(highlight));
        }

        private void ReadReplacements()
        {
            for (var i = 0; i < (montage.Captions?.Replace?.Length ?? 0); i++)
            {
                var field = $"captions.replace[{i}]";
                if (montage.Captions!.Replace![i] is not { Word: { } word, Text: { } text }) { Problem(field, "Informe word, o índice na transcrição, e text."); continue; }
                if (context.Transcript is { } transcript && (word < 0 || word >= transcript.Words.Count))
                    Problem($"{field}.word", $"A transcrição tem palavras de 0 a {transcript.Words.Count - 1}.");
                else if (!Holds($"{field}.text", () => SequenceWordCaptions.ValidateText(text))) continue;
                else if (!replacements.TryAdd(word, text)) Problem($"{field}.word", "Esta palavra já foi trocada em outro item.");
            }
        }

        private void Titles(long length)
        {
            for (var i = 0; i < (montage.Titles?.Length ?? 0); i++)
            {
                var field = $"titles[{i}]";
                if (montage.Titles![i] is not { Text: { } text, StartSeconds: { } start, EndSeconds: { } end, Style: { } style } title)
                {
                    Problem(field, "Informe text, startSeconds, endSeconds e style.");
                    continue;
                }
                var from = Frame(start);
                var to = Frame(end);
                if (from < 0 || to <= from || to > length)
                {
                    Problem(field, FormattableString.Invariant($"O título precisa caber no clipe pronto, que dura {length / 30d:0.###} s, com o fim depois do início."));
                    continue;
                }
                if (Keys(title.Keys, $"{field}.keys", from, to) is not { } keys) continue;
                Add(field, new PutTitle(TitleId(requestId, i), text, from, to, style, title.LineColors,
                    title.FadeInFrames ?? 0, title.FadeOutFrames ?? 0, keys.Count == 0 ? null : keys));
            }

            // Null when a point has a problem, already noted.
            Dictionary<string, FinishKey[]>? Keys(IReadOnlyDictionary<string, MontageKey?[]?>? keys, string field, long from, long to)
            {
                var result = new Dictionary<string, FinishKey[]>();
                var sound = problems.Count;
                foreach (var (name, points) in keys ?? new Dictionary<string, MontageKey?[]?>())
                {
                    var read = new List<FinishKey>();
                    for (var i = 0; i < (points?.Length ?? 0); i++)
                    {
                        if (points![i] is not { Seconds: { } seconds, Value: { } value } point) { Problem($"{field}.{name}[{i}]", "Informe seconds e value."); continue; }
                        // The exact end of the title counts as its last frame, as it does for a window.
                        var frame = Frame(seconds) is var at && at == to ? to - 1 : at;
                        if (frame < from || frame >= to) { Problem($"{field}.{name}[{i}].seconds", FormattableString.Invariant($"O ponto precisa ficar no tempo do título: de {from / 30d:0.###} a {to / 30d:0.###} s do clipe pronto.")); continue; }
                        read.Add(new(frame - from, value, point.Curve ?? "linear"));
                    }
                    result[name] = read.ToArray();
                }
                return problems.Count == sound ? result : null;
            }

        }
    }
}
