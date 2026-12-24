using System.Text;
using System.Text.Json;
using ClipForge.Core.VerticalAds;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services.VerticalAds;

/// <summary>
/// A Skill workspace: <c>&lt;root&gt;/&lt;slug&gt;/edit.json</c>. <see cref="WorkFolder"/> is where the build writes
/// (<c>timing.js</c>, <c>review/</c>, <c>stems/</c>): <c>&lt;slug&gt;/build</c> when it has <c>timing.js</c>, otherwise
/// the slug folder itself (layout of the IRISAC pilot).
/// </summary>
public sealed record VerticalAdWorkspace(string Slug, string Folder, string EditPath, string WorkFolder)
{
    public string ReviewFolder => Path.Combine(WorkFolder, "review");
    public string ListenPath => Path.Combine(ReviewFolder, "listen.json");
    public string DecisionsPath => Path.Combine(ReviewFolder, "listen-decisions.json");
    public string PreviewPath => Path.Combine(ReviewFolder, "preview.png");
    public string StemsPath => Path.Combine(WorkFolder, "stems", "stems.json");
    public string TimingPath => Path.Combine(WorkFolder, "timing.js");
}

/// <summary><see cref="Verified"/> = false means the app deliberately did not probe the path (see CheckSource).</summary>
public sealed record VerticalAdSourceCheck(bool Exists, bool Verified, string? UnverifiedReason);

public sealed record VerticalAdSpeakerMapLocation(string Id, string Path, string Folder, DateTimeOffset ModifiedAt);

public sealed record VerticalAdLoadedEdit(VerticalAdWorkspace Workspace, VerticalAdEdit Edit)
{
    public string EditFolder => Path.GetDirectoryName(Workspace.EditPath)!;
}

public sealed record VerticalAdListeningState(
    bool Available,
    ListeningQueue? Queue,
    ListeningDecisions? Decisions,
    string? Error);

/// <summary>Discovers workspaces and reads their documents. All reads validate with <c>ClipForge.Core</c> first.</summary>
public sealed class VerticalAdWorkspaceStore(RepositoryPathGuard guard, IOptions<VerticalAdOptions> options)
{
    public RepositoryPathGuard Guard => guard;

    public string WorkspaceRoot => guard.Resolve(options.Value.WorkspaceRoot);

    public string ProgramRoot => guard.Resolve(options.Value.ProgramRoot);

    public string BrandsRoot => guard.Resolve(options.Value.BrandsRoot);

    public IReadOnlyList<VerticalAdWorkspace> Discover()
    {
        var root = WorkspaceRoot;
        if (!Directory.Exists(root)) return [];
        var workspaces = new List<VerticalAdWorkspace>();
        foreach (var folder in Directory.EnumerateDirectories(root))
        {
            var slug = Path.GetFileName(folder);
            // Folders starting with "_" hold raw takes, batches, scripts and regression outputs, never a video.
            if (slug.StartsWith('_') || !VerticalAdNames.IsWorkspaceSlug(slug)) continue;
            var edit = Path.Combine(folder, "edit.json");
            if (!File.Exists(edit) || !guard.TryResolve(edit, out _)) continue;
            workspaces.Add(Create(slug, folder, edit));
        }
        return workspaces.OrderBy(workspace => workspace.Slug, StringComparer.OrdinalIgnoreCase).ToArray();
    }

    public VerticalAdWorkspace Find(string slug)
    {
        if (string.IsNullOrEmpty(slug) || slug.StartsWith('_'))
            throw NotFound();
        if (!VerticalAdNames.IsWorkspaceSlug(slug))
            throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_slug",
                "O identificador do anúncio deve ser o nome de uma pasta do workspace (letras, dígitos, ., _ ou -).");
        var root = WorkspaceRoot;
        var folder = guard.Resolve(Path.Combine(root, slug));
        if (!string.Equals(Path.GetDirectoryName(folder), Path.TrimEndingDirectorySeparator(root), StringComparison.OrdinalIgnoreCase))
            throw NotFound();
        var edit = Path.Combine(folder, "edit.json");
        if (!Directory.Exists(folder) || !File.Exists(edit)) throw NotFound();
        guard.Resolve(edit);
        // On Windows the lookup is case-insensitive; answer with the folder's real name.
        var actual = new DirectoryInfo(folder).Name;
        return Create(actual, folder, edit);
    }

    /// <summary>Parses edit.json and, when it overrides colors, checks the keys against the brand kit.</summary>
    public async Task<(VerticalAdEdit? Edit, IReadOnlyList<VerticalAdContractError> Errors)> ParseEditAsync(
        VerticalAdWorkspace workspace, CancellationToken ct)
    {
        var (text, readError) = await TryReadTextAsync(workspace.EditPath, VerticalAdEditContract.MaximumCharacters, ct);
        if (text is null) return (null, [readError!]);
        var result = VerticalAdEditContract.Parse(text);
        if (!result.IsValid) return (null, result.Errors);
        var edit = result.Value!;
        if (edit.Colors.Count == 0) return await ValidateLogoAsync(edit, ct);
        var kit = await ReadBrandColorKeysAsync(edit.Brand, ct);
        if (kit is null)
            return (null, [new("brand_kit_unavailable", "$.brand", $"O kit da marca \"{edit.Brand}\" não foi encontrado para validar colors.")]);
        var colorErrors = VerticalAdEditContract.ValidateColorKeys(edit, kit);
        return colorErrors.Count == 0 ? await ValidateLogoAsync(edit, ct) : (null, colorErrors);
    }

    /// <summary><c>logo</c> must name a logo of the brand kit (build.overlay_logo_key); edits without it skip the kit.</summary>
    private async Task<(VerticalAdEdit? Edit, IReadOnlyList<VerticalAdContractError> Errors)> ValidateLogoAsync(
        VerticalAdEdit edit, CancellationToken ct)
    {
        if (edit.Logo is null) return (edit, []);
        var logos = await ReadBrandLogoKeysAsync(edit.Brand, ct);
        if (logos is null)
            return (null, [new("brand_kit_unavailable", "$.brand", $"O kit da marca \"{edit.Brand}\" não foi encontrado para validar logo.")]);
        var logoErrors = VerticalAdEditContract.ValidateLogo(edit, logos);
        return logoErrors.Count == 0 ? (edit, []) : (null, logoErrors);
    }

    /// <summary>Loads and validates the edit; an invalid document is a 422 with every contract error.</summary>
    public async Task<VerticalAdLoadedEdit> LoadEditAsync(VerticalAdWorkspace workspace, CancellationToken ct)
    {
        var (edit, errors) = await ParseEditAsync(workspace, ct);
        if (edit is null)
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "invalid_edit",
                $"O edit.json de \"{workspace.Slug}\" não segue o contrato clipforge.vertical-ad-edit.", errors);
        return new(workspace, edit);
    }

    public async Task<VerticalAdListeningState> LoadListeningAsync(VerticalAdWorkspace workspace, CancellationToken ct)
    {
        if (!File.Exists(workspace.ListenPath)) return new(false, null, null, null);
        var (text, readError) = await TryReadTextAsync(workspace.ListenPath, ListeningContracts.MaximumCharacters, ct);
        if (text is null) return new(true, null, null, Describe("listen.json", [readError!]));
        var queue = ListeningContracts.ParseQueue(text);
        if (!queue.IsValid) return new(true, null, null, Describe("listen.json", queue.Errors));
        var decisions = await LoadDecisionsAsync(workspace, ct);
        return decisions.Error is null
            ? new(true, queue.Value, decisions.Value, null)
            : new(true, queue.Value, null, decisions.Error);
    }

    public async Task<(ListeningDecisions? Value, string? Error, IReadOnlyList<VerticalAdContractError> Errors)> LoadDecisionsAsync(
        VerticalAdWorkspace workspace, CancellationToken ct)
    {
        if (!File.Exists(workspace.DecisionsPath)) return (null, null, []);
        // An unreadable history is reported like an invalid one (and DecideAsync refuses to append to it).
        var (text, readError) = await TryReadTextAsync(workspace.DecisionsPath, ListeningContracts.MaximumCharacters, ct);
        if (text is null) return (null, Describe("listen-decisions.json", [readError!]), [readError!]);
        var result = ListeningContracts.ParseDecisions(text);
        return result.IsValid ? (result.Value, null, []) : (null, Describe("listen-decisions.json", result.Errors), result.Errors);
    }

    public async Task<(VerticalAdStems? Value, string? Error)> LoadStemsAsync(VerticalAdWorkspace workspace, CancellationToken ct)
    {
        if (!File.Exists(workspace.StemsPath)) return (null, null);
        var (text, readError) = await TryReadTextAsync(workspace.StemsPath, VerticalAdStemsContract.MaximumCharacters, ct);
        if (text is null) return (null, Describe("stems.json", [readError!]));
        var result = VerticalAdStemsContract.Parse(text);
        return result.IsValid ? (result.Value, null) : (null, Describe("stems.json", result.Errors));
    }

    /// <summary>
    /// speakers.py writes <c>speakers.json</c> into its <c>--work</c> folder, which the batch of 2026-11-30 pointed at
    /// per-raw subfolders (<c>atomx/spk-0013/</c>, <c>cygana/spk2/IMG_0031/</c>, <c>pixel/vozes/IMG_0016/</c>). Maps are
    /// therefore looked up in the work folder, the slug folder and up to two levels of subfolders, newest first.
    /// The id is the folder relative to the slug folder ("." for the slug folder itself).
    /// </summary>
    public IReadOnlyList<VerticalAdSpeakerMapLocation> FindSpeakerMaps(VerticalAdWorkspace workspace)
    {
        var folders = new List<string> { workspace.WorkFolder, workspace.Folder };
        foreach (var first in SafeSubfolders(workspace.Folder))
        {
            folders.Add(first);
            folders.AddRange(SafeSubfolders(first));
        }
        var maps = new List<VerticalAdSpeakerMapLocation>();
        foreach (var folder in folders.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            var candidate = Path.Combine(folder, "speakers.json");
            if (!File.Exists(candidate) || !guard.TryResolve(candidate, out var resolved)) continue;
            var relative = Path.GetRelativePath(workspace.Folder, folder).Replace('\\', '/');
            maps.Add(new(relative, resolved, folder, new DateTimeOffset(File.GetLastWriteTimeUtc(resolved), TimeSpan.Zero)));
        }
        return maps.OrderByDescending(map => map.ModifiedAt).ThenBy(map => map.Id, StringComparer.Ordinal).ToArray();
    }

    private static IEnumerable<string> SafeSubfolders(string folder)
    {
        try
        {
            // Hidden and "_" folders are tool output (caches, regression), and links are never followed here.
            return Directory.EnumerateDirectories(folder).Where(path =>
            {
                var name = Path.GetFileName(path);
                return !name.StartsWith('.') && !name.StartsWith('_') && new DirectoryInfo(path).LinkTarget is null;
            }).ToArray();
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return []; }
    }

    /// <summary>
    /// Existence of a source for display. Sources are relative to the edit.json folder and, unlike everything the app
    /// serves or writes, may legitimately live outside the repository (raw takes in <c>C:/Users/.../Downloads</c>), so
    /// local paths are checked wherever they are. UNC (<c>\\host\share</c>, <c>//host/share</c>) and device paths
    /// (<c>\\?\</c>, <c>\\.\</c>, <c>\??\</c>) are never touched: probing one would contact a network host (Windows
    /// sends the user's credentials to it) or a device just to render a page. They are reported as not verified.
    /// </summary>
    public VerticalAdSourceCheck CheckSource(VerticalAdLoadedEdit loaded, string value)
    {
        if (IsRemoteOrDevicePath(value))
            return new(false, false, "Caminho de rede ou de dispositivo: a existência não é verificada pelo app.");
        string full;
        try { full = Path.GetFullPath(value, loaded.EditFolder); }
        catch (Exception error) when (error is ArgumentException or NotSupportedException or PathTooLongException)
        {
            return new(false, false, "Caminho inválido: a existência não pôde ser verificada.");
        }
        if (IsRemoteOrDevicePath(full))
            return new(false, false, "Caminho de rede ou de dispositivo: a existência não é verificada pelo app.");
        return new(File.Exists(full), true, null);
    }

    /// <summary>Two leading separators (any mix of / and \) start a UNC or device path; so does the NT prefix \??\.</summary>
    internal static bool IsRemoteOrDevicePath(string value) =>
        value.Length >= 2 && IsSeparator(value[0]) && IsSeparator(value[1])
        || value.StartsWith(@"\??\", StringComparison.Ordinal) || value.StartsWith("/??/", StringComparison.Ordinal);

    private static bool IsSeparator(char value) => value is '/' or '\\';

    /// <summary>
    /// Delivered MP4 of the edit, like build.delivered_path: a relative <c>output</c> starts at the edit.json folder.
    /// Until 24/12/2026 it started at the repository root, so a delivery that only exists there is still the one of
    /// this edit. False when the path leaves the repository.
    /// </summary>
    public bool TryResolveOutput(VerticalAdWorkspace workspace, VerticalAdEdit edit, out string path)
    {
        var inside = guard.TryResolve(edit.Output, out path, Path.GetDirectoryName(workspace.EditPath));
        if (inside && File.Exists(path) || !guard.TryResolve(edit.Output, out var old) || !File.Exists(old)) return inside;
        path = old;
        return true;
    }

    /// <summary>The delivery for display: a relative <c>output</c> is shown from the repository root, where the file really is.</summary>
    public VerticalAdOutputDto DescribeOutput(VerticalAdWorkspace workspace, VerticalAdEdit edit)
    {
        var inside = TryResolveOutput(workspace, edit, out var path);
        return new(inside && !Path.IsPathRooted(edit.Output) ? guard.ToRelative(path) : edit.Output, inside && File.Exists(path));
    }

    /// <summary>
    /// Reads a document while allowing the Skill to replace it concurrently. Python's os.replace fails on Windows when
    /// the target is open without delete sharing, so the reader must never block a writer's atomic rename.
    /// </summary>
    public static async Task<string> ReadTextAsync(string path, int maximumCharacters, CancellationToken ct)
    {
        await using var stream = new FileStream(path, new FileStreamOptions
        {
            Mode = FileMode.Open,
            Access = FileAccess.Read,
            Share = FileShare.ReadWrite | FileShare.Delete,
            Options = FileOptions.Asynchronous | FileOptions.SequentialScan,
        });
        // UTF-8 bytes per character are at least one, so the byte length bounds the character count from above.
        if (stream.Length > (long)maximumCharacters * 4)
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "document_too_large",
                $"{Path.GetFileName(path)} excede o tamanho permitido.");
        using var reader = new StreamReader(stream, new UTF8Encoding(false, throwOnInvalidBytes: true), detectEncodingFromByteOrderMarks: true);
        try { return await reader.ReadToEndAsync(ct); }
        catch (DecoderFallbackException)
        {
            throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "invalid_encoding",
                $"{Path.GetFileName(path)} não está em UTF-8.");
        }
    }

    /// <summary>
    /// <see cref="ReadTextAsync"/> for projections that must survive one unreadable file (list, detail, speaker maps):
    /// encoding and size failures and IO races (file deleted, replaced or locked between discovery and read) become a
    /// contract error of that document instead of failing the whole response.
    /// </summary>
    public static async Task<(string? Text, VerticalAdContractError? Error)> TryReadTextAsync(string path, int maximumCharacters,
        CancellationToken ct)
    {
        try { return (await ReadTextAsync(path, maximumCharacters, ct), null); }
        catch (VerticalAdRequestException error) { return (null, new(error.Code, "$", error.Message)); }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
            return (null, new("unreadable_file", "$", $"{Path.GetFileName(path)} não pôde ser lido ({error.Message})."));
        }
    }

    /// <summary>Keys of the kit's <c>logos</c> that name a file (every key but <c>onDark</c>, which names one of them).</summary>
    private async Task<IReadOnlyCollection<string>?> ReadBrandLogoKeysAsync(string brand, CancellationToken ct)
    {
        if (!guard.TryResolve(Path.Combine(BrandsRoot, brand, "brand.json"), out var path) || !File.Exists(path)) return null;
        var (text, _) = await TryReadTextAsync(path, 1024 * 1024, ct);
        if (text is null) return null; // reported as brand_kit_unavailable by the caller
        try
        {
            using var document = JsonDocument.Parse(text);
            if (!document.RootElement.TryGetProperty("logos", out var logos) || logos.ValueKind != JsonValueKind.Object) return null;
            return logos.EnumerateObject().Where(logo => logo.Name != "onDark").Select(logo => logo.Name).ToHashSet(StringComparer.Ordinal);
        }
        catch (JsonException) { return null; }
    }

    private async Task<IReadOnlyCollection<string>?> ReadBrandColorKeysAsync(string brand, CancellationToken ct)
    {
        if (!guard.TryResolve(Path.Combine(BrandsRoot, brand, "brand.json"), out var path) || !File.Exists(path)) return null;
        var (text, _) = await TryReadTextAsync(path, 1024 * 1024, ct);
        if (text is null) return null; // reported as brand_kit_unavailable by the caller
        try
        {
            using var document = JsonDocument.Parse(text);
            if (!document.RootElement.TryGetProperty("colors", out var colors) || colors.ValueKind != JsonValueKind.Object) return null;
            return colors.EnumerateObject().Select(color => color.Name).ToHashSet(StringComparer.Ordinal);
        }
        catch (JsonException) { return null; }
    }

    private VerticalAdWorkspace Create(string slug, string folder, string edit)
    {
        var build = Path.Combine(folder, "build");
        var work = File.Exists(Path.Combine(build, "timing.js")) && guard.TryResolve(build, out _) ? build : folder;
        return new(slug, folder, edit, work);
    }

    public static string Describe(string document, IReadOnlyList<VerticalAdContractError> errors) =>
        errors.Count == 0 ? $"{document} inválido." : $"{document} inválido: {errors[0].Path} {errors[0].Message}"
            + (errors.Count > 1 ? $" (+{errors.Count - 1} erro(s))" : "");

    private static VerticalAdRequestException NotFound() =>
        new(StatusCodes.Status404NotFound, "workspace_not_found", "Anúncio vertical não encontrado.");
}
