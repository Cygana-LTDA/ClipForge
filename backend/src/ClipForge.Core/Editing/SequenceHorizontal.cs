namespace ClipForge.Core.Editing;

/// <summary>What only the horizontal screen has in Edição (docs/index.html#formato-sequencia).</summary>
public static class SequenceHorizontal
{
    public static bool Is(string? format) => FrameFormat.Get(format) == FrameFormat.Horizontal;

    /// <summary>Why a finished video of this length is not accepted, or null. The vertical never had a limit here, and saved
    /// projects may pass three minutes.</summary>
    public static string? TooLong(string? format, long frames) => Is(format) && frames > FrameFormat.Horizontal.MaxFrames
        ? $"O vídeo deitado tem no máximo {FrameFormat.Horizontal.MaxFrames / 30 / 60} minutos, e este tem {frames / 30 / 60} min {frames / 30 % 60} s. Corte a sequência antes." : null;
}
