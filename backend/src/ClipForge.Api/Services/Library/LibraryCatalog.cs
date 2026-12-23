using System.Text.Json;

namespace ClipForge.Api.Services.Library;

/// <summary>One item as the screen shows it. There is no path of a picture here, only whether one exists.</summary>
/// <param name="WithoutPicture">Why there is no picture, when a run of <c>library previews</c> said it.</param>
public sealed record LibraryItemDto(string Id, string Module, string Kind, string Title, string Summary, IReadOnlyList<string> Tags, string Style,
    string Owner, string License, string Version, string Source, bool Approved, bool HasPicture, string WithoutPicture);

public sealed record LibraryDto(IReadOnlyDictionary<string, string> Kinds, IReadOnlyList<LibraryItemDto> Items, IReadOnlyList<string> Notices);

/// <param name="Ids">From the best to the worst answer.</param>
/// <param name="Only">The one word the answers have, when none has every word that was asked.</param>
public sealed record LibrarySearchDto(IReadOnlyList<string> Ids, string Only, string Notice);

/// <summary>The library command failed or answered something that is not its contract; the message is for the user.</summary>
public sealed class LibraryUnavailableException(string message, Exception? inner = null) : Exception(message, inner);

/// <summary>
/// The library of the repository for the screen, read-only (docs/index.html#biblioteca). The cards, the search and the
/// pictures belong to <c>python -m library</c>, so the screen and the terminal always agree; this class runs its
/// <c>app</c> command, checks what came back and remembers where each picture is, to serve it by the item's id.
/// </summary>
public sealed class LibraryCatalog(AppPaths paths, IConfiguration configuration, IExternalProcessRunner runner)
{
    /// <summary>Owner of the user's own voice: its card never shows a path, a picture or audio, whatever the command says.</summary>
    public const string UserOwner = "usuario";
    private static readonly TimeSpan Limit = TimeSpan.FromMinutes(1);
    private static readonly Dictionary<string, string> PictureTypes = new(StringComparer.OrdinalIgnoreCase)
    {
        [".png"] = "image/png", [".jpg"] = "image/jpeg", [".jpeg"] = "image/jpeg", [".webp"] = "image/webp", [".svg"] = "image/svg+xml",
    };

    private readonly SemaphoreSlim gate = new(1, 1);
    private IReadOnlyDictionary<string, string>? pictures;

    public async Task<LibraryDto> LoadAsync(CancellationToken ct)
    {
        await gate.WaitAsync(ct);                       // two screens opening together do not rebuild the same index twice
        try
        {
            using var answer = await RunAsync([], ct);
            return Read(() =>
            {
                var root = answer.RootElement;
                var found = Texts(root.GetProperty("pictures"));
                var without = Texts(root.GetProperty("without"));
                var items = root.GetProperty("items").EnumerateArray().Select(card => Item(card, found, without)).ToArray();
                var result = new LibraryDto(Texts(root.GetProperty("kinds")), items, List(root.GetProperty("notices")));
                pictures = items.Where(item => item.HasPicture).ToDictionary(item => item.Id, item => found[item.Id]);
                return result;
            });
        }
        finally { gate.Release(); }
    }

    public async Task<LibrarySearchDto> SearchAsync(string text, CancellationToken ct)
    {
        using var answer = await RunAsync(["--search=" + text], ct);
        return Read(() => new LibrarySearchDto(List(answer.RootElement.GetProperty("ids")), Text(answer.RootElement, "only"), Text(answer.RootElement, "notice")));
    }

    /// <summary>The picture of an item, or null. Only a path the command gave is ever opened, never one from the request.</summary>
    public async Task<(string Path, string ContentType)?> PictureAsync(string id, CancellationToken ct)
    {
        if (pictures is null) await LoadAsync(ct);
        return pictures!.TryGetValue(id, out var path) && File.Exists(path) ? (path, PictureTypes[Path.GetExtension(path)]) : null;
    }

    private static LibraryItemDto Item(JsonElement card, IReadOnlyDictionary<string, string> found, IReadOnlyDictionary<string, string> without)
    {
        var (id, kind, owner) = (Text(card, "id"), Text(card, "kind"), Text(card, "owner"));
        var hidden = kind is "voice" or "track" || owner == UserOwner;
        return new(id, Text(card, "module"), kind, Text(card, "title"), Text(card, "summary"), List(card.GetProperty("tags")), Text(card, "style"),
            owner, Text(card, "license"), Text(card, "version"), owner == UserOwner ? "" : Text(card, "source"),
            card.GetProperty("approval").ValueKind != JsonValueKind.Null,
            !hidden && found.TryGetValue(id, out var path) && Path.IsPathFullyQualified(path) && PictureTypes.ContainsKey(Path.GetExtension(path)),
            without.GetValueOrDefault(id, ""));
    }

    private async Task<JsonDocument> RunAsync(string[] arguments, CancellationToken ct)
    {
        var configured = configuration["Worker:PythonExecutable"] ?? "python";
        var python = Path.IsPathRooted(configured) || configured == "python" ? configured : Path.GetFullPath(configured, paths.RepositoryRoot);
        try
        {
            var result = await runner.RunAsync(python, ["-X", "utf8", "-m", "library", "app", .. arguments], ct, paths.RepositoryRoot, Limit);
            return JsonDocument.Parse(result.StandardOutput);
        }
        catch (JsonException error) { throw Unexpected(error); }
        catch (OperationCanceledException error) when (!ct.IsCancellationRequested)     // the limit, not the screen that closed
        {
            throw new LibraryUnavailableException("A biblioteca não respondeu em um minuto. Tente de novo.", error);
        }
        catch (Exception error) when (error is ProcessFailedException or InvalidOperationException or System.ComponentModel.Win32Exception or TimeoutException or IOException)
        {
            throw new LibraryUnavailableException("Não foi possível ler a biblioteca: " + Last(error.Message) +
                " Confira com `python -m library check` na pasta do ClipForge.", error);
        }
    }

    private static T Read<T>(Func<T> read)
    {
        try { return read(); }
        catch (Exception error) when (error is KeyNotFoundException or InvalidOperationException) { throw Unexpected(error); }
    }

    private static LibraryUnavailableException Unexpected(Exception error) =>
        new("A resposta do comando da biblioteca não tem a forma esperada. Confira com `python -m library check` na pasta do ClipForge.", error);

    private static string Last(string text) => text.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).LastOrDefault() ?? "sem mensagem.";

    private static string Text(JsonElement parent, string name) => parent.GetProperty(name).GetString() ?? "";

    private static string[] List(JsonElement value) => value.EnumerateArray().Select(entry => entry.GetString() ?? "").ToArray();

    private static Dictionary<string, string> Texts(JsonElement value) => value.EnumerateObject().ToDictionary(entry => entry.Name, entry => entry.Value.GetString() ?? "");
}
