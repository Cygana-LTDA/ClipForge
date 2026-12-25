namespace ClipForge.Api.Services.VerticalAds;

/// <summary>
/// Keeps every file the vertical-ad module serves or writes inside the repository root. Paths come from documents
/// written by the Skill or by people (edit.json, stems.json, the catalog), so they are untrusted: a relative path may
/// climb with <c>..</c>, an absolute one may point anywhere, and a symbolic link or junction inside the repository may
/// redirect to another drive. Each check resolves the full path, requires it under the root, and follows every link
/// along the way to make sure its final target stays under the root as well.
/// </summary>
public sealed class RepositoryPathGuard(AppPaths paths)
{
    private static readonly StringComparison PathComparison =
        OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;

    public string Root { get; } = Path.TrimEndingDirectorySeparator(Path.GetFullPath(paths.RepositoryRoot));

    /// <summary>Absolute path for a value that is absolute or relative to <paramref name="baseDirectory"/> (default: repository root).</summary>
    public string Combine(string value, string? baseDirectory = null) => Path.GetFullPath(value, baseDirectory ?? Root);

    /// <summary>Resolves and verifies a path; throws 403 <c>path_outside_repository</c> when it escapes the root.</summary>
    public string Resolve(string value, string? baseDirectory = null)
    {
        if (TryResolve(value, out var full, baseDirectory)) return full;
        throw Outside();
    }

    public static VerticalAdRequestException Outside() => new(StatusCodes.Status403Forbidden, "path_outside_repository",
        "O caminho aponta para fora da raiz do repositório e não pode ser lido nem escrito pelo app.");

    public bool TryResolve(string value, out string fullPath, string? baseDirectory = null)
    {
        fullPath = "";
        if (string.IsNullOrWhiteSpace(value) || value.Contains('\0')) return false;
        string candidate;
        try { candidate = Path.GetFullPath(value, baseDirectory ?? Root); }
        catch (Exception error) when (error is ArgumentException or NotSupportedException or PathTooLongException) { return false; }
        if (!IsUnderRoot(candidate) || !LinksStayInside(candidate)) return false;
        fullPath = candidate;
        return true;
    }

    public bool IsUnderRoot(string fullPath)
    {
        var normalized = Path.TrimEndingDirectorySeparator(fullPath);
        return normalized.Equals(Root, PathComparison)
            || normalized.StartsWith(Root + Path.DirectorySeparatorChar, PathComparison);
    }

    /// <summary>Repository-relative path with forward slashes, for API responses and persisted rows.</summary>
    public string ToRelative(string fullPath) => Path.GetRelativePath(Root, fullPath).Replace('\\', '/');

    private bool LinksStayInside(string fullPath)
    {
        var relative = Path.GetRelativePath(Root, fullPath);
        if (relative == ".") return true;
        var current = Root;
        foreach (var segment in relative.Split(Path.DirectorySeparatorChar, StringSplitOptions.RemoveEmptyEntries))
        {
            current = Path.Combine(current, segment);
            FileSystemInfo info = Directory.Exists(current) ? new DirectoryInfo(current) : new FileInfo(current);
            if (!info.Exists) return true; // nothing below a missing segment can be a link
            // LinkTarget covers symbolic links and Windows junctions. Other reparse points (for example cloud
            // placeholders) are regular files for this purpose and do not redirect the path.
            if (info.LinkTarget is null) continue;
            FileSystemInfo? target;
            try { target = info.ResolveLinkTarget(returnFinalTarget: true); }
            catch (IOException) { return false; }
            if (target is null || !IsUnderRoot(Path.GetFullPath(target.FullName))) return false;
        }
        return true;
    }
}
