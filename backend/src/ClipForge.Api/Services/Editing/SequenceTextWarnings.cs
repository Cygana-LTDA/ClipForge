using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>Something the text of a sequence asks for and will not get. It never blocks the edit.</summary>
public sealed record SequenceTextWarning(string Code, string Message, string TrackId, string? ItemId = null, Guid? SegmentId = null);

internal static class SequenceTextWarnings
{
    internal static SequenceTextWarning[] Find(SequenceDocument document, IReadOnlyDictionary<Guid, EditDocument> edits)
    {
        var plan = new SequenceRenderPlan(document, edits, new SequenceFonts());
        var warnings = new List<SequenceTextWarning>();
        var captioned = document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items)
            .Select(item => item.SegmentId).ToHashSet();
        var lying = SequenceHorizontal.Is(document.Format);
        var assembly = (document.Assembly?.Segments ?? []).ToDictionary(segment => segment.Input.Id);
        foreach (var segment in document.Segments)
        {
            var id = segment.Id;
            var entry = assembly.GetValueOrDefault(id);
            var text = entry?.TextFinish?.Settings;
            if (captioned.Contains(id))
            {
                if (text?.CaptionStyle is { } style) Font(plan.Fonts!.Resolve(style).Warning, "captions", segment: id);
                else if (segment.EditRevisionId is Guid cut)
                {
                    Font(MissingFont(edits[cut]), "captions", segment: id);
                    if (lying) warnings.Add(new("caption-from-vertical-cut", "A legenda deste trecho vem de um corte feito para a tela em pé. " +
                        $"No vídeo deitado ela mantém a letra e as cores do corte, com {plan.Geometry.TextPresets["clean-caption"].Size} px e no lugar padrão da tela deitada. Para escolher, informe captionStyle em finish-text.",
                        "captions", SegmentId: id));
                }
                Place(text?.CaptionStyle, "captions", segment: id);
            }
            if (text?.Highlight is not null && captioned.Contains(id) && entry!.Input.Captions.All(cue => cue.Words is null))
                warnings.Add(new("highlight-without-words",
                    "O destaque não aparece: as legendas deste trecho não têm o tempo de cada palavra. Gere a legenda por palavra (word-captions).",
                    "captions", SegmentId: id));
            if (captioned.Contains(id) && SequenceCaptionContrast.Colors(text, plan.DeliveredCaptionStyle(segment),
                    entry?.Input.Captions.Any(cue => cue.Words is not null) == true) is { } colors && CaptionContrast.Inside(colors) is { } weak)
                warnings.Add(new(SequenceCaptionContrast.Code, CaptionContrast.Message(weak), "captions", SegmentId: id));
            if (text?.Title is not null) Place(text.TitleStyle, SequenceAssembler.TitleTrackId, $"{id:N}:title", id);
            if (text?.Title is not null)
                Font(plan.Fonts!.Resolve(text.TitleStyle ?? plan.Geometry.TextPresets["safe-title"]).Warning,
                    SequenceAssembler.TitleTrackId, $"{id:N}:title", id);
        }
        foreach (var title in document.Assembly?.Titles ?? [])
        {
            Font(plan.Fonts!.Resolve(title.Style).Warning, SequenceTitles.TrackId, SequenceTitles.ItemId(title));
            if (title.Keys?.ContainsKey("x") != true) Place(title.Style, SequenceTitles.TrackId, SequenceTitles.ItemId(title));
        }
        return warnings.ToArray();

        void Font(string? message, string track, string? item = null, Guid? segment = null)
        {
            if (message is not null) warnings.Add(new("font-missing", message, track, item, segment));
        }

        // A style that leaves x out is read as the middle of the vertical screen, and here nobody can tell it from a chosen 540. The
        // place is kept as it was read, and said: moving it would be guessing.
        void Place(FinishType? style, string track, string? item = null, Guid? segment = null)
        {
            if (lying && style?.X == SequenceGeometry.Vertical.Width / 2d)
                warnings.Add(new("x-of-vertical", $"O texto está em x 540, o meio da tela em pé e o valor de quem não informa x. No vídeo deitado o meio é {SequenceGeometry.Horizontal.Width / 2}. Informe x se este não é o lugar escolhido.",
                    track, item, segment));
        }
    }

    /// <summary>A cut with its own font hands the name straight to libass, which replaces an unknown one without a word.
    /// Arial is what every style starts from, never a request.</summary>
    internal static string? MissingFont(EditDocument cut)
    {
        if (cut.Captions is not { Enabled: true, Style: { } style } || CaptionStyles.Normalize(style) != CaptionStyles.Custom) return null;
        var family = CaptionStyles.Resolve(style, cut.Captions.StyleOptions).FontName;
        return family == "Arial" || InstalledFonts.Has(family) ? null :
            $"A fonte «{family}» não existe nesta máquina. O vídeo sai com outra fonte, escolhida pelo sistema.";
    }
}
