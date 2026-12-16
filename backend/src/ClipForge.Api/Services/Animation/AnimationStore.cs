using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Services.Animation;

public sealed record AnimationProject(Guid Id, string Name, Guid? CurrentRevisionId, int RevisionCount,
    DateTimeOffset CreatedAt, DateTimeOffset UpdatedAt);

/// <summary>
/// Metadata of an immutable revision. The document itself is stored as the exact bytes received
/// (<c>document.json</c>) and identified by <see cref="DocumentSha256"/>; <see cref="ManifestSha256"/>,
/// <see cref="DurationFrames"/> and <see cref="Warnings"/> record the validation that admitted it.
/// </summary>
public sealed record AnimationRevision(Guid Id, Guid ProjectId, int Number, string DocumentSha256, long DocumentBytes,
    string ManifestSha256, int DurationFrames, int SceneCount, IReadOnlyList<AnimationIssue> Warnings, DateTimeOffset CreatedAt);

public sealed record AnimationProjectDetail(AnimationProject Project, IReadOnlyList<AnimationRevision> Revisions);

/// <summary>
/// Receipt of an applied <c>clipforge.animation-import</c>: the SHA-256 of the import file as received and the revision it
/// produced (or found). Stored under <c>projects/{id}/imports/</c>; it makes a repeated import return the same revision.
/// </summary>
public sealed record AnimationImportReceipt(string ImportSha256, Guid ProjectId, Guid RevisionId, string DocumentSha256, DateTimeOffset CreatedAt);

/// <summary>
/// Outcome of <see cref="AnimationStore.SaveImportAsync"/>. <see cref="Replayed"/>: the same file was applied before.
/// <see cref="Composition"/> is null only on a replay (the revision was validated when it was created).
/// </summary>
public sealed record AnimationImportSaveResult(AnimationProject Project, AnimationRevision Revision, bool Created, bool Replayed,
    AnimationComposition? Composition);

public sealed record AnimationSaveResult(AnimationProject Project, AnimationRevision Revision, bool Created, AnimationComposition Composition);

/// <summary>A stored revision validated again against the current manifest, ready to render.</summary>
public sealed record AnimationValidatedRevision(AnimationProject Project, AnimationRevision Revision, AnimationComposition Composition,
    AnimationBuiltContext Context);

/// <summary>The document did not pass the Core validation; <see cref="Issues"/> is the Core list, unchanged.</summary>
public sealed class AnimationValidationFailedException(string message, IReadOnlyList<AnimationIssue> issues) : Exception(message)
{
    public IReadOnlyList<AnimationIssue> Issues { get; } = issues;
}

public sealed class AnimationConflictException(string message, Guid? expected, Guid? actual) : Exception(message)
{
    public Guid? Expected { get; } = expected;
    public Guid? Actual { get; } = actual;
}

/// <summary>
/// Animation projects with immutable document revisions under <c>data/animation</c>, following the file layout of
/// <c>MotionStore</c> (no SQLite tables: only render jobs live in the database).
/// </summary>
/// <remarks>
/// Layout: <c>projects/{id}/project.json</c> (name and the current pointer),
/// <c>projects/{id}/revisions/{revision}/document.json</c> (bytes as received, never rewritten) and
/// <c>revision.json</c>; <c>projects/{id}/imports/{sha256}.json</c> are the receipts of applied imports (F6);
/// <c>projects/{id}/assets/</c> belongs to <see cref="AnimationAssetStore"/>. A revision is written
/// completely before the pointer moves, so a reader never sees a pointer to a partial revision; a crash in between leaves only an unreferenced, complete revision. Saving never repairs a
/// document: an invalid one is refused with the Core issues and nothing is written.
/// </remarks>
public sealed class AnimationStore(AppPaths paths, AnimationContextBuilder contexts)
{
    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    /// <summary>Request bodies above this are refused before validation; the contract limit (2 MiB) is checked by the Core.</summary>
    public const int MaxRequestBytes = 4 * 1024 * 1024;
    public const int MaxNameLength = 100;

    private readonly string _root = paths.SafeUnderRoot(Path.Combine(paths.Root, "animation"));
    private readonly SemaphoreSlim _writes = new(1, 1);

    private string ProjectPath(Guid id) => Path.Combine(_root, "projects", id.ToString("N"));
    private string ProjectFile(Guid id) => Path.Combine(ProjectPath(id), "project.json");
    private string RevisionPath(Guid id, Guid revision) => Path.Combine(ProjectPath(id), "revisions", revision.ToString("N"));
    private string DocumentFile(Guid id, Guid revision) => Path.Combine(RevisionPath(id, revision), "document.json");
    private string RevisionFile(Guid id, Guid revision) => Path.Combine(RevisionPath(id, revision), "revision.json");
    private string ImportReceiptFile(Guid id, string importSha256) => Path.Combine(ProjectPath(id), "imports", importSha256 + ".json");

    internal string RenderPath(Guid jobId) => Path.Combine(_root, "renders", jobId.ToString("N"));
    internal string RenderPointer(Guid id, Guid revision, string profile) =>
        Path.Combine(ProjectPath(id), "renders", $"{revision:N}-{profile}.json");
    /// <summary>Preview PNGs are keyed by the runtime and manifest hashes: the same revision renders differently after a rebuild.</summary>
    internal string PreviewPath(Guid id, Guid revision, string environmentKey) =>
        Path.Combine(ProjectPath(id), "previews", revision.ToString("N"), environmentKey);
    /// <summary>
    /// A short, fresh folder for a frame render. The renderer keeps the Chromium profiles inside its work folder, and
    /// Chromium fails to start ("Target closed") when the profile paths pass the Windows 260-character limit, which the
    /// nested preview folders did.
    /// </summary>
    internal string ScratchPath() => Path.Combine(_root, "scratch", Guid.NewGuid().ToString("N")[..12]);

    public async Task<IReadOnlyList<AnimationProject>> ListAsync(CancellationToken ct)
    {
        var root = Path.Combine(_root, "projects");
        if (!Directory.Exists(root)) return [];
        var projects = new List<AnimationProject>();
        foreach (var folder in Directory.EnumerateDirectories(root))
            if (await ReadAsync<AnimationProject>(Path.Combine(folder, "project.json"), ct) is { } project) projects.Add(project);
        return projects.OrderByDescending(project => project.UpdatedAt).ToArray();
    }

    public async Task<AnimationProject> CreateAsync(string? name, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(name) || name.Trim().Length > MaxNameLength)
            throw new ArgumentException($"Informe um nome de 1 a {MaxNameLength} caracteres.");
        var now = DateTimeOffset.UtcNow;
        var project = new AnimationProject(Guid.NewGuid(), name.Trim(), null, 0, now, now);
        await WriteAsync(ProjectFile(project.Id), project, ct);
        return project;
    }

    public async Task<AnimationProjectDetail> GetAsync(Guid id, CancellationToken ct)
    {
        var project = await RequireProjectAsync(id, ct);
        return new(project, await RevisionsAsync(id, ct));
    }

    public async Task<IReadOnlyList<AnimationRevision>> RevisionsAsync(Guid id, CancellationToken ct)
    {
        var folder = Path.Combine(ProjectPath(id), "revisions");
        if (!Directory.Exists(folder)) return [];
        var revisions = new List<AnimationRevision>();
        foreach (var path in Directory.EnumerateDirectories(folder))
            if (await ReadAsync<AnimationRevision>(Path.Combine(path, "revision.json"), ct) is { } revision) revisions.Add(revision);
        return revisions.OrderBy(revision => revision.Number).ToArray();
    }

    public async Task<AnimationProject> RequireProjectAsync(Guid id, CancellationToken ct) =>
        await ReadAsync<AnimationProject>(ProjectFile(id), ct) ?? throw new KeyNotFoundException("Projeto de animação não encontrado.");

    public async Task<AnimationRevision> RequireRevisionAsync(Guid id, Guid revision, CancellationToken ct) =>
        await ReadAsync<AnimationRevision>(RevisionFile(id, revision), ct) is { ProjectId: var owner } found && owner == id
            ? found
            : throw new KeyNotFoundException("Revisão de animação não encontrada neste projeto.");

    /// <summary>The stored bytes, checked against the hash recorded when the revision was saved.</summary>
    public async Task<byte[]> ReadDocumentAsync(Guid id, Guid revision, CancellationToken ct)
    {
        var metadata = await RequireRevisionAsync(id, revision, ct);
        var bytes = await File.ReadAllBytesAsync(DocumentFile(id, revision), ct);
        if (Convert.ToHexStringLower(SHA256.HashData(bytes)) != metadata.DocumentSha256)
            throw new InvalidDataException("O documento gravado da revisão não corresponde ao SHA-256 registrado.");
        return bytes;
    }

    /// <summary>Validates a document without persisting anything.</summary>
    public Task<(AnimationValidationResult Result, AnimationBuiltContext Context)> ValidateAsync(byte[] document, CancellationToken ct) =>
        ValidateAsync(document, null, ct);

    /// <summary>
    /// Validates a document without persisting anything; with <paramref name="projectId"/> (which must exist) its asset
    /// props are checked against that project's asset store, as saving would.
    /// </summary>
    public async Task<(AnimationValidationResult Result, AnimationBuiltContext Context)> ValidateAsync(byte[] document, Guid? projectId,
        CancellationToken ct)
    {
        if (projectId is { } project) await RequireProjectAsync(project, ct);
        var built = await contexts.BuildAsync(document, null, projectId, ct);
        return (AnimationDocumentValidator.Validate(document, built.Context), built);
    }

    /// <summary>
    /// Saves a new immutable revision and makes it current. <paramref name="expectCurrent"/> set means
    /// <paramref name="expectedCurrent"/> must equal the current pointer (null: no revision yet), otherwise 409.
    /// Sending again the bytes of the current revision returns it without a new revision (idempotent retry).
    /// </summary>
    public async Task<AnimationSaveResult> SaveRevisionAsync(Guid id, byte[] document, bool expectCurrent, Guid? expectedCurrent,
        CancellationToken ct)
    {
        await RequireProjectAsync(id, ct);
        var revisionId = Guid.NewGuid();
        // The project's assets are part of the context: an asset prop must name one of them, of an accepted kind.
        var built = await contexts.BuildAsync(document, revisionId, id, ct);
        var result = AnimationDocumentValidator.Validate(document, built.Context);
        if (!result.Valid || result.Composition is null)
            throw new AnimationValidationFailedException("O documento não passou na validação; nada foi gravado.", result.Issues);

        await _writes.WaitAsync(ct);
        try
        {
            var project = await RequireProjectAsync(id, ct);
            if (expectCurrent && project.CurrentRevisionId != expectedCurrent)
                throw new AnimationConflictException("A revisão atual do projeto mudou. Releia o projeto e envie de novo.",
                    expectedCurrent, project.CurrentRevisionId);
            if (project.CurrentRevisionId is { } currentId)
            {
                var current = await RequireRevisionAsync(id, currentId, ct);
                if (current.DocumentSha256 == built.DocumentSha256 && current.ManifestSha256 == built.Manifest.Sha256)
                    return new(project, current, false, result.Composition.WithRevisionId(current.Id));
            }

            var revision = await WriteRevisionLockedAsync(project, revisionId, document, built, result, ct);
            return new(revision.Project, revision.Revision, true, result.Composition);
        }
        finally { _writes.Release(); }
    }

    /// <summary>
    /// Writes a validated document as the next revision and moves the pointer. Caller holds <see cref="_writes"/>.
    /// Order: document bytes, revision metadata, then the pointer, so readers only ever see complete revisions.
    /// </summary>
    private async Task<(AnimationProject Project, AnimationRevision Revision)> WriteRevisionLockedAsync(AnimationProject project, Guid revisionId,
        byte[] document, AnimationBuiltContext built, AnimationValidationResult result, CancellationToken ct)
    {
        var id = project.Id;
        var warnings = result.Issues.Where(issue => !issue.IsError).ToArray();
        var revision = new AnimationRevision(revisionId, id, project.RevisionCount + 1, built.DocumentSha256, document.Length,
            built.Manifest.Sha256, result.Composition!.DurationFrames, result.Composition.Scenes.Count, warnings, DateTimeOffset.UtcNow);
        await WriteBytesOnceAsync(DocumentFile(id, revisionId), document, ct);
        await WriteAsync(RevisionFile(id, revisionId), revision, ct);
        // The pointer is published last, so readers always see a complete immutable revision.
        var next = project with { CurrentRevisionId = revisionId, RevisionCount = revision.Number, UpdatedAt = revision.CreatedAt };
        await WriteAsync(ProjectFile(id), next, ct);
        return (next, revision);
    }

    /// <summary>The receipt of an applied <c>clipforge.animation-import</c>, or null when that file was never applied here.</summary>
    public async Task<AnimationImportReceipt?> FindImportAsync(Guid id, string importSha256, CancellationToken ct)
    {
        if (!AnimationFormats.IsSha256(importSha256)) return null;
        return await ReadAsync<AnimationImportReceipt>(ImportReceiptFile(id, importSha256), ct) is { ProjectId: var owner } receipt && owner == id
            ? receipt : null;
    }

    /// <summary>
    /// Saves the document of a validated import (<c>clipforge.animation-import</c>) as a new revision, idempotently.
    /// The caller validated <paramref name="document"/> with <paramref name="built"/> (built for <paramref name="revisionId"/>
    /// and this project) and checked the basis; this method re-checks what can race, under the write lock.
    /// </summary>
    /// <remarks>
    /// Idempotency is by content, like assets and <c>POST /revisions</c>: a receipt keyed by the SHA-256 of the import
    /// file (<c>imports/{sha}.json</c>) is written after the pointer moves. A repeated file returns the receipt's revision
    /// (<c>Replayed</c>); a crash between the pointer and the receipt leaves the same bytes as the current revision, which
    /// is returned without a new revision and gets its receipt then. A moved pointer is a conflict, never a merge.
    /// </remarks>
    public async Task<AnimationImportSaveResult> SaveImportAsync(Guid id, string importSha256, Guid? expectedCurrent, Guid revisionId,
        byte[] document, AnimationBuiltContext built, AnimationValidationResult result, CancellationToken ct)
    {
        if (!result.Valid || result.Composition is null)
            throw new AnimationValidationFailedException("O documento não passou na validação; nada foi gravado.", result.Issues);
        await _writes.WaitAsync(ct);
        try
        {
            var project = await RequireProjectAsync(id, ct);
            if (await FindImportAsync(id, importSha256, ct) is { } receipt)
                return new(project, await RequireRevisionAsync(id, receipt.RevisionId, ct), Created: false, Replayed: true, null);
            if (project.CurrentRevisionId is { } currentId)
            {
                var current = await RequireRevisionAsync(id, currentId, ct);
                if (current.DocumentSha256 == built.DocumentSha256 && current.ManifestSha256 == built.Manifest.Sha256)
                {
                    await WriteReceiptAsync(id, importSha256, current, ct);
                    return new(project, current, Created: false, Replayed: false, result.Composition.WithRevisionId(current.Id));
                }
            }
            if (project.CurrentRevisionId != expectedCurrent)
                throw new AnimationConflictException("A revisão atual do projeto mudou depois da exportação do pacote. Exporte um pacote novo.",
                    expectedCurrent, project.CurrentRevisionId);
            var (next, revision) = await WriteRevisionLockedAsync(project, revisionId, document, built, result, ct);
            await WriteReceiptAsync(id, importSha256, revision, ct);
            return new(next, revision, Created: true, Replayed: false, result.Composition);
        }
        finally { _writes.Release(); }
    }

    private Task WriteReceiptAsync(Guid id, string importSha256, AnimationRevision revision, CancellationToken ct) =>
        WriteAsync(ImportReceiptFile(id, importSha256),
            new AnimationImportReceipt(importSha256, id, revision.Id, revision.DocumentSha256, DateTimeOffset.UtcNow), ct);

    /// <summary>Moves the current pointer to an existing revision; the revisions themselves never change.</summary>
    public async Task<AnimationProject> SetCurrentAsync(Guid id, Guid revisionId, bool expectCurrent, Guid? expectedCurrent, CancellationToken ct)
    {
        await _writes.WaitAsync(ct);
        try
        {
            var project = await RequireProjectAsync(id, ct);
            if (expectCurrent && project.CurrentRevisionId != expectedCurrent)
                throw new AnimationConflictException("A revisão atual do projeto mudou. Releia o projeto e envie de novo.",
                    expectedCurrent, project.CurrentRevisionId);
            await RequireRevisionAsync(id, revisionId, ct);
            if (project.CurrentRevisionId == revisionId) return project;
            var next = project with { CurrentRevisionId = revisionId, UpdatedAt = DateTimeOffset.UtcNow };
            await WriteAsync(ProjectFile(id), next, ct);
            return next;
        }
        finally { _writes.Release(); }
    }

    /// <summary>
    /// Reads a revision and validates it again with the current manifest, fonts and narration store. Renders always
    /// go through here: a revision admitted under an older manifest that no longer validates is refused, never patched.
    /// </summary>
    public async Task<AnimationValidatedRevision> LoadValidatedAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        var project = await RequireProjectAsync(id, ct);
        var revision = await RequireRevisionAsync(id, revisionId, ct);
        var document = await ReadDocumentAsync(id, revisionId, ct);
        var built = await contexts.BuildAsync(document, revisionId, id, ct);
        var result = AnimationDocumentValidator.Validate(document, built.Context);
        if (!result.Valid || result.Composition is null)
            throw new AnimationValidationFailedException(
                "A revisão não valida mais com o manifesto, as fontes ou as narrações atuais. Salve uma revisão corrigida.", result.Issues);
        return new(project, revision, result.Composition, built);
    }

    internal static async Task<T?> ReadAsync<T>(string file, CancellationToken ct) where T : class
    {
        try
        {
            await using var stream = File.OpenRead(file);
            return await JsonSerializer.DeserializeAsync<T>(stream, Json, ct);
        }
        catch (FileNotFoundException) { return null; }
        catch (DirectoryNotFoundException) { return null; }
    }

    internal static async Task WriteAsync<T>(string file, T value, CancellationToken ct)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var temporary = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            await using (var stream = File.Create(temporary))
                await JsonSerializer.SerializeAsync(stream, value, Json, ct);
            ct.ThrowIfCancellationRequested();
            File.Move(temporary, file, true);
        }
        finally { File.Delete(temporary); }
    }

    /// <summary>Writes immutable bytes: the move never overwrites, so an existing revision document can never change.</summary>
    internal static async Task WriteBytesOnceAsync(string file, byte[] bytes, CancellationToken ct)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        var temporary = file + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            await File.WriteAllBytesAsync(temporary, bytes, ct);
            File.Move(temporary, file, false);
        }
        finally { File.Delete(temporary); }
    }
}
