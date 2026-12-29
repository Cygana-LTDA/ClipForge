namespace ClipForge.Api.Services;

/// <summary>Which files a project takes, and which stretch of a recording may be a cut.</summary>
public static class ProjectValidation
{
    public static readonly HashSet<string> AllowedExtensions = new(StringComparer.OrdinalIgnoreCase) { ".mp4", ".mov", ".mkv" };
    public static string? ValidateInterval(double start, double end, double duration)
    {
        if (double.IsNaN(start) || double.IsInfinity(start) || start < 0) return "O início deve ser zero ou maior.";
        if (double.IsNaN(end) || double.IsInfinity(end) || end <= start) return "O fim deve ser maior que o início.";
        if (end > duration + 0.05) return "O intervalo ultrapassa a duração do vídeo.";
        if (end - start > 180) return "O corte pode ter no máximo 3 minutos.";
        return null;
    }
}
