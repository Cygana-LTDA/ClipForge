using System.Globalization;
using ClipForge.Api.Services.Timeline;
using static ClipForge.Api.Services.Publication.PublicationEditorial;

namespace ClipForge.Api.Services.Publication;

/// <summary>Resolves editorial chapters against the approved video, the only authority for their times.</summary>
internal static class PublicationChapters
{
    // YouTube shows no chapter at all when one of these fails (support.google.com/youtube/answer/9884579). Another destination
    // may accept the list, so they are warnings and never block an approval.
    private const int YouTubeMinimumCount = 3;
    private const int YouTubeMinimumSeconds = 10;

    internal static IReadOnlyList<PublicationTimedChapter> Resolve(TimelineApprovedOutput output, PublicationEditorialDocument document)
    {
        if (document.Chapters is not { Count: > 0 } chapters)
            return [];
        return chapters.Select(chapter =>
        {
            var span = output.SceneSpans.SingleOrDefault(scene => scene.ParagraphId == chapter.ParagraphId);
            if (span is null || span.StartFrame < 0 || span.StartFrame >= output.DurationFrames || output.FramesPerSecond < 1)
                throw Conflict("publication_chapter_scene_missing", $"O capítulo “{chapter.Title}” precisa apontar para uma cena do vídeo aprovado.");
            return new PublicationTimedChapter(chapter.ParagraphId, chapter.Title, span.StartFrame, Timestamp(span.StartFrame / output.FramesPerSecond));
        }).ToArray();
    }

    internal static string Text(IReadOnlyList<PublicationTimedChapter> chapters) =>
        string.Join('\n', chapters.Select(chapter => $"{chapter.Timestamp} {chapter.Title}"));

    internal static IReadOnlyList<string> Warnings(TimelineApprovedOutput output, PublicationEditorialDocument document,
        IReadOnlyList<PublicationTimedChapter> chapters)
    {
        if (chapters.Count == 0)
            return [];
        var warnings = new List<string>();
        if (chapters.Count < YouTubeMinimumCount)
            warnings.Add($"O YouTube só mostra capítulos a partir de {YouTubeMinimumCount}; esta revisão tem {chapters.Count}.");
        if (chapters[0].StartFrame != 0)
            warnings.Add("O YouTube só mostra capítulos quando o primeiro começa em 0:00.");
        for (var index = 0; index < chapters.Count; index++)
        {
            var end = index + 1 < chapters.Count ? chapters[index + 1].StartFrame : output.DurationFrames;
            if (end - chapters[index].StartFrame < YouTubeMinimumSeconds * output.FramesPerSecond)
                warnings.Add($"O capítulo “{chapters[index].Title}” dura menos de {YouTubeMinimumSeconds} segundos; com ele, o YouTube não mostra nenhum capítulo.");
        }
        if (document.Descriptions[document.SelectedDescription].Length + 2 + Text(chapters).Length > MaximumDescription)
            warnings.Add($"A descrição escolhida com a lista de capítulos passa de {MaximumDescription} caracteres, o limite do YouTube.");
        return warnings;
    }

    private static string Timestamp(int seconds) => TimeSpan.FromSeconds(seconds)
        .ToString(seconds >= 3600 ? @"h\:mm\:ss" : @"m\:ss", CultureInfo.InvariantCulture);
}
