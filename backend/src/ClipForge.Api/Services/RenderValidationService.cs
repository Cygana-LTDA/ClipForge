using System.Globalization;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public sealed record RenderValidationResult(
    long FileSizeBytes,
    double DurationSeconds,
    int Width,
    int Height,
    double Fps,
    string VideoCodec,
    string? AudioCodec,
    bool CaptionsValidated,
    string CaptionStyle);

public sealed class RenderValidationService(MediaService media)
{
    public async Task<RenderValidationResult> ValidateAsync(
        string output,
        double expectedDuration,
        bool expectAudio,
        bool expectCaptions,
        string assPath,
        string captionStyle,
        CaptionStyleOptions? captionStyleOptions,
        CancellationToken ct,
        ClipAppearance? appearance = null)
    {
        if (!File.Exists(output)) throw new InvalidOperationException("O render não gerou o MP4 esperado.");
        var size = new FileInfo(output).Length;
        if (size < 1024) throw new InvalidOperationException("O MP4 gerado está vazio ou incompleto.");

        var inspection = await media.InspectAsync(output, ct);
        if (!inspection.HasVideo) throw new InvalidOperationException("O MP4 gerado não contém vídeo legível.");
        if (inspection.Width != 1080 || inspection.Height != 1920)
            throw new InvalidOperationException($"Resolução/orientação inválida: {inspection.Width}x{inspection.Height}; esperado 1080x1920.");
        if (!string.Equals(inspection.VideoCodec, "h264", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException($"Codec de vídeo inválido: {inspection.VideoCodec}; esperado H.264.");
        if (inspection.Fps < 59 || inspection.Fps > 61)
            throw new InvalidOperationException($"FPS inválido: {inspection.Fps.ToString("0.###", CultureInfo.InvariantCulture)}; esperado 60.");
        if (expectAudio && (!inspection.HasAudio || !string.Equals(inspection.AudioCodec, "aac", StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException("O MP4 gerado não contém a trilha AAC esperada.");
        var tolerance = Math.Max(.75, expectedDuration * .03);
        if (Math.Abs(inspection.DurationSeconds - expectedDuration) > tolerance)
            throw new InvalidOperationException($"Duração incompatível: {inspection.DurationSeconds:0.###}s; esperado {expectedDuration:0.###}s.");

        ValidateCaptionArtifact(assPath, expectCaptions, captionStyle, captionStyleOptions, appearance);
        await media.VerifyDecodableAsync(output, ct);
        return new(size, inspection.DurationSeconds, inspection.Width, inspection.Height, inspection.Fps,
            inspection.VideoCodec!, inspection.AudioCodec, expectCaptions, CaptionStyles.Normalize(captionStyle));
    }

    internal static void ValidateCaptionArtifact(
        string assPath,
        bool expectCaptions,
        string captionStyle,
        CaptionStyleOptions? captionStyleOptions,
        ClipAppearance? appearance = null)
    {
        appearance ??= ClipAppearance.Classic;
        if (!File.Exists(assPath)) throw new InvalidOperationException("O artefato de legendas/motion graphics não foi gerado.");
        var content = File.ReadAllText(assPath);
        if (!content.Contains("PlayResX: 1080", StringComparison.Ordinal) ||
            !content.Contains("PlayResY: 1920", StringComparison.Ordinal) ||
            // The layers of CreateAnimatedClipAssAsync: 1 progress, 2 title, 3 and 4 number.
            HasLayer(1) != appearance.ShowProgress || HasLayer(2) != appearance.ShowTitle ||
            HasLayer(3) != appearance.ShowNumber || HasLayer(4) != appearance.ShowNumber)
            throw new InvalidOperationException("O artefato ASS não contém exatamente os elementos visuais escolhidos.");

        var captionDialogues = content.Split('\n').Where(line => line.StartsWith("Dialogue:", StringComparison.Ordinal) &&
            line.Contains(",Caption,", StringComparison.Ordinal)).ToArray();
        if (expectCaptions && captionDialogues.Length == 0)
            throw new InvalidOperationException("As legendas solicitadas não foram materializadas no ASS.");
        if (!expectCaptions && captionDialogues.Length != 0)
            throw new InvalidOperationException("O ASS contém legendas faladas apesar de elas estarem desativadas.");
        if (!expectCaptions) return;

        var style = CaptionStyles.Resolve(captionStyle, captionStyleOptions);
        var expectedStylePrefix = $"Style: Caption,{style.FontName},{style.FontSize},";
        if (!content.Contains(expectedStylePrefix, StringComparison.Ordinal) ||
            !content.Contains(CaptionStyles.ToAssColor(style.HighlightColor), StringComparison.Ordinal) ||
            !content.Contains(CaptionStyles.ToAssColor(style.TextColor), StringComparison.Ordinal) ||
            captionDialogues.Any(line => !line.Contains($"\\pos(540,{style.PositionY})", StringComparison.Ordinal)))
            throw new InvalidOperationException($"O ASS não corresponde ao caption style solicitado ({CaptionStyles.Normalize(captionStyle)}).");

        bool HasLayer(int layer) => content.Contains($"\nDialogue: {layer},", StringComparison.Ordinal);
    }
}
