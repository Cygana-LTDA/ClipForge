using System.Text.Json.Serialization;

namespace ClipForge.Core.Timeline;

/// <summary>Editorial choices pinned to approved sources. Actual scene lengths are derived from narration PCM.</summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TimelineDocument(string Contract, int Version, Guid NarrationRevisionId, TimelineScene[] Scenes,
    TimelineMusic? Music = null)
{
    public const string ContractName = "clipforge.timeline-document";
    public const int CurrentVersion = 1;
    public const int Width = 1920;
    public const int Height = 1080;
    public const int FramesPerSecond = 30;
    public const int NarrationSampleRate = 24000;
    public const int MaximumScenes = 200;
    public const int MaximumSceneFrames = FramesPerSecond * 60 * 20;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TimelineScene(Guid ParagraphId, Guid VisualSelectionId, Guid VisualAssetId, string ImageMotion,
    [property: JsonRequired] int SourceInMilliseconds, TimelineCrop? Crop, TimelineKeyframe[] Keyframes, string Transition,
    [property: JsonRequired] int TransitionFrames);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TimelineCrop([property: JsonRequired] decimal X, [property: JsonRequired] decimal Y,
    decimal Width, decimal Height);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TimelineKeyframe([property: JsonRequired] int Frame, [property: JsonRequired] decimal X,
    [property: JsonRequired] decimal Y, decimal Scale);

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record TimelineMusic(Guid AssetId, decimal Volume);

public static class TimelineValidation
{
    public static string? Validate(TimelineDocument? doc)
    {
        if (doc is null || doc.Contract != TimelineDocument.ContractName || doc.Version != TimelineDocument.CurrentVersion)
            return "Use o contrato clipforge.timeline-document v1.";
        if (doc.NarrationRevisionId == Guid.Empty || doc.Scenes is not { Length: > 0 and <= TimelineDocument.MaximumScenes })
            return "Informe a revisão de narração e de 1 a 200 cenas.";
        if (doc.Music is { } music && (music.AssetId == Guid.Empty || music.Volume is < 0.01m or > 0.35m))
            return "Informe um ID de música licenciada e volume de 0,01 a 0,35.";

        HashSet<Guid> paragraphs = [];
        foreach (var scene in doc.Scenes)
        {
            if (scene is null || scene.ParagraphId == Guid.Empty || !paragraphs.Add(scene.ParagraphId)
                || scene.VisualSelectionId == Guid.Empty || scene.VisualAssetId == Guid.Empty)
                return "As cenas precisam de parágrafos únicos, seleção visual e asset.";
            if (scene.ImageMotion is not ("none" or "zoom-in" or "zoom-out" or "pan-left" or "pan-right")
                || scene.SourceInMilliseconds is < 0 or > 86_400_000)
                return "A cena contém movimento ou ponto de entrada inválido.";
            if (scene.Crop is { } crop && (crop.X is < 0 or >= 1 || crop.Y is < 0 or >= 1
                || crop.Width is < 0.05m or > 1 || crop.Height is < 0.05m or > 1 || crop.X + crop.Width > 1 || crop.Y + crop.Height > 1))
                return "O recorte normalizado deve caber na mídia e ocupar ao menos 5% de cada dimensão.";
            if (scene.Transition is not ("cut" or "dip") || scene.Transition == "cut" && scene.TransitionFrames != 0
                || scene.Transition == "dip" && scene.TransitionFrames is < 2 or > 15)
                return "Use corte sem frames de transição ou dip de 2 a 15 frames.";
            if (scene.Keyframes is null || scene.Keyframes.Length > 12 || scene.Keyframes.Length > 0 && scene.Keyframes[0]?.Frame != 0)
                return "Use até 12 keyframes ordenados, começando no frame zero.";
            var previous = -1;
            foreach (var keyframe in scene.Keyframes)
            {
                if (keyframe is null || keyframe.Frame <= previous || keyframe.Frame >= TimelineDocument.MaximumSceneFrames
                    || keyframe.X is < 0 or > 1 || keyframe.Y is < 0 or > 1 || keyframe.Scale is < 1 or > 3)
                    return "O keyframe deve ter frame crescente, posição normalizada e escala de 1 a 3.";
                previous = keyframe.Frame;
            }
        }
        return null;
    }

    public static int SceneFrames(long narrationFrames, int pauseMilliseconds)
    {
        const int samplesPerFrame = TimelineDocument.NarrationSampleRate / TimelineDocument.FramesPerSecond;
        if (narrationFrames < 1 || narrationFrames > (long)TimelineDocument.MaximumSceneFrames * samplesPerFrame
            || pauseMilliseconds is < 0 or > 10000)
            throw new ArgumentOutOfRangeException(nameof(narrationFrames), "Narração ou pausa fora dos limites da cena.");
        // Round up each paragraph so the last spoken sample is never truncated by a frame boundary.
        return checked((int)((narrationFrames + pauseMilliseconds * 24L + samplesPerFrame - 1) / samplesPerFrame));
    }
}
