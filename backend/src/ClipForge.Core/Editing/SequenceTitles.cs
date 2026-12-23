using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>A title that occupies frames <c>[StartFrame, EndFrame)</c> of the sequence instead of a whole segment.</summary>
/// <param name="LineColors">One RGB colour for each line of <paramref name="Text"/>; without it every line uses the style's.</param>
public sealed record TimedTitle(Guid Id, string Text, long StartFrame, long EndFrame, FinishType Style,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string[]? LineColors = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] int FadeInFrames = 0,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] int FadeOutFrames = 0)
{
    /// <summary>Opacity at a frame of the sequence, with the same ramps as the segment fades.</summary>
    public double OpacityAt(long frame) =>
        (FadeInFrames == 0 ? 1 : Math.Clamp((double)(frame - StartFrame) / FadeInFrames, 0, 1)) *
        (FadeOutFrames == 0 ? 1 : Math.Clamp((double)(EndFrame - frame) / FadeOutFrames, 0, 1));
}

/// <summary>The range and the style are required: a title never gets a duration or a look nobody chose.</summary>
public sealed record PutTitle([property: JsonRequired] Guid Id, [property: JsonRequired] string Text,
    [property: JsonRequired] long StartFrame, [property: JsonRequired] long EndFrame, [property: JsonRequired] FinishType Style,
    string[]? LineColors = null, int FadeInFrames = 0, int FadeOutFrames = 0) : AssemblyOperation;

public sealed record DeleteTitle([property: JsonRequired] Guid Id) : AssemblyOperation;

/// <summary>
/// Titles with their own time (docs/index.html#titulo-tempo-proprio). Like B-roll they live on the absolute output grid, so
/// they cross cuts and stay in place when a segment is split, trimmed or moved.
/// </summary>
public static class SequenceTitles
{
    public const string TrackId = "titles:timed";
    public const int MaxItems = 20;
    public const int MaxFade = 60;

    public static string ItemId(TimedTitle title) => $"title:{title.Id:N}";

    /// <summary>Lines as they are drawn; <see cref="TimedTitle.LineColors"/> follows this order.</summary>
    public static string[] Lines(string text) =>
        text.Replace("\r\n", "\n", StringComparison.Ordinal).Replace('\r', '\n').Split('\n');

    internal static SequenceTrack Track(IReadOnlyList<TimedTitle> titles) => new(TrackId, "titles", "frame",
        titles.Select(title => new SequenceItem(ItemId(title), title.Id, title.StartFrame, title.EndFrame, null, title.Text)).ToArray());

    internal static void Change(List<TimedTitle> titles, AssemblyOperation operation)
    {
        if (operation is DeleteTitle delete)
        {
            if (titles.RemoveAll(title => title.Id == delete.Id) == 0) throw new ArgumentException("Título não encontrado.");
            return;
        }
        var put = (PutTitle)operation;
        if (put.Id == Guid.Empty || put.Style is null) throw new ArgumentException("Informe um ID válido e o estilo do título.");
        var title = new TimedTitle(put.Id, put.Text, put.StartFrame, put.EndFrame, put.Style,
            put.LineColors is { Length: > 0 } ? put.LineColors : null, put.FadeInFrames, put.FadeOutFrames);
        var index = titles.FindIndex(existing => existing.Id == put.Id);
        if (index >= 0) titles[index] = title;
        else titles.Add(title);
    }

    internal static void Validate(IReadOnlyList<TimedTitle> titles, long duration)
    {
        if (titles.Count > MaxItems) throw new ArgumentException($"A sequência aceita até {MaxItems} títulos com tempo próprio.");
        foreach (var title in titles)
        {
            SequenceFinishing.ValidateTitle(title.Text);
            SequenceFinishing.Validate(title.Style);
            if (title.StartFrame < 0 || title.EndFrame <= title.StartFrame || title.EndFrame > duration)
                throw new ArgumentException("O título precisa caber na sequência, com início e fim exclusivo em quadros.");
            if (title.FadeInFrames is < 0 or > MaxFade || title.FadeOutFrames is < 0 or > MaxFade ||
                title.FadeInFrames + title.FadeOutFrames > title.EndFrame - title.StartFrame)
                throw new ArgumentException($"A entrada e a saída do título aceitam até {MaxFade} quadros cada e precisam caber no tempo dele.");
            if (title.LineColors is { } colors && (colors.Length != Lines(title.Text).Length || !colors.All(SequenceFinishing.IsColor)))
                throw new ArgumentException("Informe uma cor #RRGGBB para cada linha do título.");
        }
    }
}
