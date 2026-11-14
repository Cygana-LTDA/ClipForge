namespace ClipForge.Api.Services;

public sealed class DownloadedVideoStorage
{
    public string Root { get; }

    public DownloadedVideoStorage(AppPaths paths, IConfiguration configuration)
    {
        var configured = configuration["Youtube:DownloadDirectory"];
        Root = Path.GetFullPath(string.IsNullOrWhiteSpace(configured)
            ? Path.Combine(paths.RepositoryRoot, "videos")
            : Path.IsPathRooted(configured)
                ? configured
                : Path.Combine(paths.RepositoryRoot, configured));
        Directory.CreateDirectory(Root);
    }

    public string PathFor(string videoId)
    {
        videoId = videoId.Trim();
        if (string.IsNullOrWhiteSpace(videoId) || videoId.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
            videoId is "." or ".." || videoId.Contains(Path.DirectorySeparatorChar) || videoId.Contains(Path.AltDirectorySeparatorChar))
            throw new InvalidOperationException("Identificador de vídeo inválido.");
        var path = Path.GetFullPath(Path.Combine(Root, videoId + ".mp4"));
        if (!Contains(path)) throw new InvalidOperationException("Destino do vídeo fora da pasta configurada.");
        return path;
    }

    public bool Contains(string path)
    {
        var full = Path.GetFullPath(path);
        var prefix = Root.TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        return full.StartsWith(prefix, StringComparison.OrdinalIgnoreCase);
    }

    public bool DeleteIfManaged(string path)
    {
        if (string.IsNullOrWhiteSpace(path) || !Contains(path)) return false;
        var removed = false;
        if (File.Exists(path)) { File.Delete(path); removed = true; }
        var infoPath = Path.ChangeExtension(path, ".info.json");
        if (File.Exists(infoPath)) File.Delete(infoPath);
        return removed;
    }
}
