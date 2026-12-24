namespace ClipForge.Core.Animation;

/// <summary>
/// Admission rules of the overlay mode (F5): which frames of a validated revision may be rendered with alpha and composed
/// by FFmpeg over a sequence (<c>docs/index.html#animacao-overlay</c>). Pure: the API passes the composition and the
/// manifest it already loaded.
/// </summary>
/// <remarks>
/// <para>Timing authority: the overlay holds the animation's own frames <c>[startFrame, endFrame)</c> one for one; the
/// sequence only chooses where they start. There is no time stretch, so the composition must run at the sequence grid
/// (30 fps).</para>
/// <para>Audio: an overlay is silent (docs/index.html#animacao-overlay) and the sequence keeps its own mix. A revision with narration,
/// music or Sonify is refused instead of silently dropping its audio, because its captions and timing were built for
/// that audio. This is the conservative choice; allowing audio would need a sequence mix change.</para>
/// <para>Alpha: every template or element visible in the range must declare <c>constraints.alpha: true</c> in the
/// manifest. An entry that paints an opaque full frame would hide the video, so the manifest flag is the authority.</para>
/// </remarks>
public static class AnimationOverlay
{
    /// <summary>The sequence frame grid the overlay is composed on.</summary>
    public const int SequenceFps = 30;

    public const string RangeInvalid = "overlay.range_invalid";
    public const string FpsMismatch = "overlay.fps_mismatch";
    public const string SizeUnsupported = "overlay.size_unsupported";
    public const string AudioNotAllowed = "overlay.audio_not_allowed";
    public const string AlphaUnsupported = "overlay.alpha_unsupported";

    /// <summary>Errors that refuse the overlay render of <c>[startFrame, endFrame)</c>; empty when it may be rendered.</summary>
    public static IReadOnlyList<AnimationIssue> Check(AnimationComposition composition, AnimationManifest manifest, int startFrame, int endFrame)
    {
        var issues = new List<AnimationIssue>();
        if (startFrame < 0 || endFrame <= startFrame || endFrame > composition.DurationFrames)
        {
            issues.Add(Error(RangeInvalid, "",
                $"O trecho do overlay precisa ser [início, fim) com 0 ≤ início < fim ≤ {composition.DurationFrames}; recebido [{startFrame}, {endFrame}).",
                "Escolha quadros da própria animação; o fim é exclusivo."));
        }

        if (composition.Fps != SequenceFps)
        {
            issues.Add(Error(FpsMismatch, "/fps",
                $"A animação roda a {composition.Fps} fps e a sequência a {SequenceFps} fps; o overlay não reamostra o tempo.",
                "Use uma revisão a 30 fps."));
        }

        // The sequence does not compare the size of an overlay with its own yet, and a lying overlay over a vertical video
        // would come out cropped. Open this when it does (docs/index.html#animacao-overlay).
        if (composition.GetFormat() != FrameFormat.Vertical)
        {
            issues.Add(Error(SizeUnsupported, "/width",
                $"O overlay ainda só existe na vertical; esta animação é {composition.Width} × {composition.Height}.",
                "Use uma revisão em 1080 × 1920, ou renderize a animação horizontal como vídeo."));
        }

        if (composition.Narration is not null || composition.Music is not null || composition.Sonify is not null)
        {
            issues.Add(Error(AudioNotAllowed, "/audio",
                "O overlay não leva áudio: a revisão tem narração, música ou Sonify, que ficariam fora da mixagem da sequência.",
                "Salve uma revisão sem audio para usar como overlay; o som continua sendo o da sequência."));
        }

        if (issues.Any(issue => issue.Code == RangeInvalid)) return issues;
        // A range that starts inside a transition also draws the last frame of the scene before it.
        var drawn = AnimationVideoFrames.WithHeldFrames(composition, [(startFrame, endFrame)]);
        bool IsDrawn(int start, int end) => drawn.Any(window => start < window.End && end > window.Start);
        for (var index = 0; index < composition.Scenes.Count; index++)
        {
            var scene = composition.Scenes[index];
            if (!IsDrawn(scene.StartFrame, scene.EndFrame)) continue;
            if (scene.Template is { } template)
            {
                if (!SupportsAlpha(manifest.Templates, template))
                    issues.Add(AlphaError($"/scenes/{index}/template", "template", template));
                continue;
            }

            var layers = scene.Layers ?? [];
            for (var layerIndex = 0; layerIndex < layers.Count; layerIndex++)
            {
                var layer = layers[layerIndex];
                // Only layers drawn inside the range matter: a solid background before the overlay starts is harmless.
                if (!IsDrawn(scene.StartFrame + layer.StartFrame, scene.StartFrame + layer.EndFrame)) continue;
                if (!SupportsAlpha(manifest.Elements, layer.Element))
                    issues.Add(AlphaError($"/scenes/{index}/layers/{layerIndex}/element", "elemento", layer.Element));
            }
        }

        return issues;
    }

    private static bool SupportsAlpha(IReadOnlyList<AnimationCatalogEntry> entries, AnimationEntryReference reference) =>
        entries.FirstOrDefault(entry => entry.Id == reference.Id && entry.Version == reference.Version)?.Constraints.Alpha == true;

    private static AnimationIssue AlphaError(string path, string kind, AnimationEntryReference reference) =>
        Error(AlphaUnsupported, path,
            $"O {kind} {reference.Id}@{reference.Version} não aceita o modo overlay (constraints.alpha é false no manifesto).",
            "Use só elementos e templates com alpha: true no trecho do overlay.");

    private static AnimationIssue Error(string code, string path, string message, string hint) =>
        new(AnimationIssue.ErrorSeverity, code, path, message, Hint: hint);
}
