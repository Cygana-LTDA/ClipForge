using System.Globalization;
using System.Text.Json.Nodes;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Animation;

/// <summary>Document-level checks, the static lint warnings and the resolved composition.</summary>
internal sealed partial class AnimationDocumentValidation
{
    private AnimationComposition? Resolve()
    {
        // The total exists only when every scene has a duration.
        int? total = scenesUsable && scenes.All(scene => scene.DurationFrames is not null) ? cursor : null;
        if (total is { } frames)
        {
            CheckTotal(frames);
        }

        if (sink.ErrorCount > 0 || total is null)
        {
            return null;
        }

        // Warnings are computed only when there is no error, so they never describe a broken document.
        AddWarnings(total.Value);
        return BuildComposition(total.Value);
    }

    private void CheckTotal(int total)
    {
        if (total > format.MaxFrames)
        {
            sink.Error(AnimationIssueCodes.DocumentDurationExceeded, "/scenes",
                $"O documento tem {total} quadros ({Seconds(total)} s); o limite de {SizeText(format)} é {format.MaxFrames} quadros ({Seconds(format.MaxFrames)} s).",
                expected: new JsonObject { ["max"] = format.MaxFrames }, actual: JsonValue.Create(total),
                hint: "Encurte ou remova cenas.");
        }

        if (narrationState != NarrationState.Ok)
        {
            return;
        }

        var lastWordEnd = transcript!.Words.Max(AnimationTiming.WordEndFrame);
        if (lastWordEnd > total)
        {
            sink.Error(AnimationIssueCodes.NarrationWordsAfterEnd, "/audio/narration",
                $"A última palavra da narração termina no quadro {lastWordEnd}, depois do fim do documento ({total}).",
                expected: JsonValue.Create(lastWordEnd), actual: JsonValue.Create(total),
                hint: $"O documento precisa de pelo menos {lastWordEnd} quadros para não cortar a fala: alongue as cenas finais.");
        }

        CheckNarrationFits();
    }

    /// <summary>
    /// Frames a narration word may cross an interior cut by on its shorter side. Whisper word
    /// edges are approximate and floor/ceil make neighbouring words share a frame, so a word that
    /// only grazes a cut is not a split; the caption shows it in the scene holding most of it.
    /// Same value as NARRATION_CUT_TOLERANCE_FRAMES in animation/src/validate/document.ts.
    /// </summary>
    internal const int NarrationCutToleranceFrames = 3;

    /// <summary>
    /// "Narração não cabe na cena" (docs/index.html#animacao-lint, blocking): an interior cut (the
    /// end of every scene but the last; the document end is words_after_end) must not land inside
    /// a word with more than <see cref="NarrationCutToleranceFrames"/> of it on each side. Runs
    /// only when every scene has a duration. One error per scene, for the first such word in
    /// transcript order, at the timing that decides the scene end.
    /// </summary>
    private void CheckNarrationFits()
    {
        var cut = 0;
        for (var i = 0; i < scenes.Count; i++)
        {
            var scene = scenes[i];
            cut += scene.DurationFrames!.Value;
            if (i == scenes.Count - 1)
            {
                break;
            }

            foreach (var word in transcript!.Words)
            {
                var start = AnimationTiming.WordStartFrame(word);
                var end = AnimationTiming.WordEndFrame(word);
                if (start >= cut || cut >= end || Math.Min(cut - start, end - cut) <= NarrationCutToleranceFrames)
                {
                    continue;
                }

                var byWords = scene.Timing?.IsWordTimed == true;
                sink.Error(AnimationIssueCodes.SceneNarrationDoesNotFit,
                    byWords ? scene.Path + "/timing" : scene.Path + "/timing/durationFrames",
                    $"A cena termina no quadro {cut}, no meio da palavra {word.Index} (\"{word.Text}\", quadros {start}–{end}).",
                    expected: new JsonObject
                    {
                        ["word"] = word.Index,
                        ["startFrame"] = start,
                        ["endFrame"] = end,
                        ["toleranceFrames"] = NarrationCutToleranceFrames,
                    },
                    actual: JsonValue.Create(cut),
                    hint: byWords
                        ? scene.Timing!.TailFrames > 0
                            ? $"Diminua tailFrames para a cena terminar até o quadro {start}."
                            : $"Inclua a palavra {word.Index} no intervalo (wordEnd) ou termine a cena antes dela."
                        : $"Termine a cena até o quadro {start + NarrationCutToleranceFrames} ou a partir do {end - NarrationCutToleranceFrames} (ajuste durationFrames), ou use timing por palavras.");
                break;
            }
        }
    }

    private void AddWarnings(int total)
    {
        foreach (var (path, track) in tracks)
        {
            foreach (var warning in track.Warnings())
            {
                sink.Warning(warning.Code, path + warning.Path, warning.Message);
            }
        }

        foreach (var twin in MotionWobble.Same(wobbles))
        {
            sink.Warning(twin.Code, twin.Path, twin.Message);
        }

        if (format == FrameFormat.Vertical && total > AnimationComposition.ReelsDurationFrames)
        {
            sink.Warning(AnimationIssueCodes.DocumentDurationOverReels, "/scenes",
                $"O documento tem {Seconds(total)} s, acima de 90 s (limite do Reels do Facebook).",
                expected: new JsonObject { ["max"] = AnimationComposition.ReelsDurationFrames }, actual: JsonValue.Create(total),
                hint: "Vale para Shorts e TikTok; para o Reels do Facebook, mantenha até 2700 quadros.");
        }

        if (narrationState == NarrationState.Ok && AnimationTiming.ExtendsPast(narrationRevision!.DurationSeconds, total))
        {
            sink.Warning(AnimationIssueCodes.NarrationTrailingCut, "/audio/narration",
                $"O áudio da narração tem {AnimationFieldReader.Num(narrationRevision.DurationSeconds)} s e passa do fim do documento ({Seconds(total)} s); só silêncio será cortado.",
                actual: JsonValue.Create(narrationRevision.DurationSeconds),
                hint: "Nenhuma palavra é cortada. Alongue a última cena se quiser manter o silêncio final.");
        }

        AddAudioWarnings(total);

        foreach (var (path, id, _) in dataSeries)
        {
            if (id is not null && !environment.ReferencedData.Contains(id))
            {
                sink.Warning(AnimationIssueCodes.DataUnused, path, $"A série \"{id}\" não é usada por nenhum dataRef.",
                    hint: "Referencie a série numa prop dataRef ou remova-a do documento.");
            }
        }

        // Text of the previous scene (all its props, or all its layers) is already on screen at the cut: identical
        // values do not count again (AnimationPropValidator.CountNewWords). Same order and rule as the TS validator.
        var previousTexts = new HashSet<string>(StringComparer.Ordinal);
        foreach (var scene in scenes)
        {
            var sceneTexts = new HashSet<string>(StringComparer.Ordinal);
            if (scene.Template is { } template && scene.Props is { } props)
            {
                var texts = AnimationPropValidator.VisibleTexts(props, template.Props);
                sceneTexts.UnionWith(texts);
                CheckReadingSpeed(AnimationPropValidator.CountNewWords(texts, previousTexts), scene.DurationFrames!.Value, scene.Path + "/props");
            }

            foreach (var layer in scene.Layers)
            {
                if (layer.Element is { } element && layer.Props is { } layerProps)
                {
                    var texts = AnimationPropValidator.VisibleTexts(layerProps, element.Props);
                    sceneTexts.UnionWith(texts);
                    CheckReadingSpeed(AnimationPropValidator.CountNewWords(texts, previousTexts),
                        layer.EndFrame!.Value - layer.StartFrame!.Value, layer.Path + "/props");
                }
            }

            previousTexts = sceneTexts;
        }
    }

    /// <summary>Warns above 10 visible words per second; integer comparison to avoid float drift.</summary>
    private void CheckReadingSpeed(int words, int frames, string path)
    {
        if (words * AnimationTiming.Fps <= AnimationDocumentValidator.MaxReadingWordsPerSecond * frames)
        {
            return;
        }

        var rate = Math.Round(words * (double)AnimationTiming.Fps / frames, 2);
        sink.Warning(AnimationIssueCodes.TextReadingSpeed, path,
            $"{words} palavras em {Seconds(frames)} s dão {rate.ToString(CultureInfo.InvariantCulture)} palavras por segundo; o máximo confortável é 10.",
            expected: new JsonObject { ["maxWordsPerSecond"] = AnimationDocumentValidator.MaxReadingWordsPerSecond },
            actual: JsonValue.Create(rate),
            hint: $"Encurte o texto ou dê pelo menos {(words * AnimationTiming.Fps + 9) / 10} quadros a este trecho.");
    }

    private AnimationComposition BuildComposition(int total)
    {
        var words = narrationState == NarrationState.Ok
            ? transcript!.Words
                .Select((word, index) => new AnimationCompositionWord(index, CaptionText(index, word.Text),
                    AnimationTiming.WordStartFrame(word), AnimationTiming.WordEndFrame(word)))
                .ToArray()
            : null;

        var compositionScenes = scenes.Select(scene =>
        {
            var isTemplate = scene.Kind == AnimationCompositionScene.TemplateKind;
            return new AnimationCompositionScene(
                scene.Id!,
                scene.Name!,
                scene.Kind!,
                scene.StartFrame!.Value,
                scene.EndFrame!.Value,
                scene.DurationFrames!.Value,
                scene.Timing!,
                scene.Transition,
                isTemplate ? scene.TemplateReference : null,
                isTemplate ? scene.Props : null,
                isTemplate && scene.Layers.Count == 0
                    ? null
                    : scene.Layers.Select(layer => new AnimationCompositionLayer(
                        layer.Id!, layer.ElementReference!, layer.StartFrame!.Value, layer.EndFrame!.Value, layer.Z!.Value, layer.Props!)).ToArray());
        }).ToArray();

        return new AnimationComposition(
            AnimationComposition.ContractName,
            documentVersion,
            context.RevisionId,
            context.DocumentSha256 ?? documentSha256,
            context.ManifestSha256 ?? context.Manifest.Sha256,
            format.Width,
            format.Height,
            format.Fps,
            total,
            brandId!,
            narrationReference,
            words,
            dataSeries.Select(item => item.Series!).ToArray(),
            compositionScenes,
            music,
            sonify,
            destination);
    }

    private static string Seconds(int frames) =>
        (frames / (double)AnimationTiming.Fps).ToString("0.##", CultureInfo.InvariantCulture);
}
