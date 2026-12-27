using System.Diagnostics;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>An imported table and what the person said about it (docs/index.html#cor-luts).</summary>
/// <param name="Sha256">The identity: a layer names it in <c>table</c>.</param>
/// <param name="FileName">As it was sent, only to show. No path is ever made from it.</param>
/// <param name="Role"><c>technical</c> or <c>creative</c>. Like the two below, it is the answer given on import: the file does not say it.</param>
/// <param name="Notes">What the reader had to say about the file.</param>
/// <param name="Retired">Out of the list. The file stays, because a saved video may use it.</param>
public sealed record ColorLut(string Sha256, string FileName, long Bytes, bool Is3D, int Size, string Title, string Creator, string License,
    string? LicenseUrl, string? SourceUrl, string Authorization, DateOnly AccessedAt, string? Restrictions, string Role, string Expects, string Produces,
    IReadOnlyList<string> Notes, DateTimeOffset ImportedAt, bool Retired = false);

/// <summary>A saved adjustment. Using it copies the layers into the video: changing or taking the style away changes no video.</summary>
public sealed record ColorStyle(Guid Id, string Name, GradeDocument Grade, DateTimeOffset CreatedAt, DateTimeOffset UpdatedAt, bool Retired = false);

/// <summary>
/// One at a time in a folder of the collection, also with two ClipForges open on the same data. The turn between programs is a lock of the operating
/// system on an empty file beside the records: when a program dies, its lock goes with it, and the file that stays means nothing.
/// </summary>
/// <param name="file">Name of the lock. Whoever holds one may take another, always in the same order: <c>writing</c>, then <c>touching</c>.</param>
internal sealed class ColorTurn(AppPaths paths, string folder, string file)
{
    /// <summary>What is protected takes far less than a second. More than this is a program that stopped with the turn in its hand.</summary>
    internal static readonly TimeSpan Usual = TimeSpan.FromSeconds(5);
    internal TimeSpan Patience { get; init; } = Usual;
    // The lock of the system is asked for again and again. Inside this program the turn is given in order, without asking.
    private readonly SemaphoreSlim inside = new(1, 1);

    /// <exception cref="SequenceConflictException">Another program did not leave in time.</exception>
    internal async Task<IDisposable> TakeAsync(CancellationToken ct)
    {
        await inside.WaitAsync(ct);
        FileStream? held = null;
        try
        {
            var place = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", folder, file + ".lock"));
            Directory.CreateDirectory(Path.GetDirectoryName(place)!);
            held = FileLocks.OpenForLock(place);
            for (var started = Stopwatch.GetTimestamp(); !FileLocks.TryLockExclusive(held); await Task.Delay(15, ct))
                if (Stopwatch.GetElapsedTime(started) > Patience)
                    throw new SequenceConflictException("Outro ClipForge aberto está mexendo nas LUTs e nos estilos salvos. Espere alguns segundos e tente de novo. Se continuar, feche o outro.");
            return new Turn(held, inside);
        }
        catch
        {
            held?.Dispose();
            inside.Release();
            throw;
        }
    }

    private sealed class Turn(FileStream held, SemaphoreSlim inside) : IDisposable
    {
        public void Dispose()
        {
            FileLocks.Unlock(held);
            held.Dispose();
            inside.Release();
        }
    }
}

/// <summary>Small records of this computer, one file each, for every project. A record is written beside its place and put there at once.</summary>
/// <param name="schema">Names the contract inside the file. A record of another version is refused, never guessed.</param>
internal sealed class ColorRecords<T>(AppPaths paths, string folder, string schema, TimeSpan patience) where T : class
{
    private const int Version = 1;
    private sealed record Entry(string Schema, int Version, T Item);
    private string Folder => paths.SafeUnderRoot(Path.Combine(paths.Root, "production", folder));
    private string PathOf(string id) => Path.Combine(Folder, $"{id}.json");
    // Windows refuses to replace a file that is open, and to open one that is being replaced: a list on the screen would make a save fail, or fail with it.
    private readonly ColorTurn touching = new(paths, folder, "touching") { Patience = patience };

    internal async Task<T?> ReadAsync(string id, CancellationToken ct)
    {
        // Asking for what is not here makes no folder.
        if (!Directory.Exists(Folder)) return null;
        try
        {
            byte[] bytes;
            using (await touching.TakeAsync(ct)) bytes = await File.ReadAllBytesAsync(PathOf(id), ct);
            return JsonSerializer.Deserialize<Entry>(bytes, SequenceReviewJson.Options) is { Version: Version, Item: not null } entry &&
                entry.Schema == schema ? entry.Item : throw new JsonException();
        }
        catch (Exception error) when (error is FileNotFoundException or DirectoryNotFoundException) { return null; }
        catch (JsonException) { throw new SequenceMediaException($"O registro {id} do acervo de cor não pode ser lido. Guarde ou importe de novo."); }
    }

    /// <summary>A record that cannot be read does not hide the others.</summary>
    internal async Task<IReadOnlyList<T>> ListAsync(CancellationToken ct)
    {
        if (!Directory.Exists(Folder)) return [];
        var items = new List<T>();
        foreach (var path in Directory.EnumerateFiles(Folder, "*.json"))
            try { if (await ReadAsync(Path.GetFileNameWithoutExtension(path), ct) is { } item) items.Add(item); }
            catch (SequenceMediaException) { }
        return items;
    }

    internal async Task WriteAsync(string id, T item, CancellationToken ct)
    {
        Directory.CreateDirectory(Folder);
        var temporary = $"{PathOf(id)}.{Guid.NewGuid():N}.tmp";
        try
        {
            await File.WriteAllBytesAsync(temporary, JsonSerializer.SerializeToUtf8Bytes(new Entry(schema, Version, item), SequenceReviewJson.Options), ct);
            using (await touching.TakeAsync(ct)) File.Move(temporary, PathOf(id), overwrite: true);
        }
        finally { File.Delete(temporary); }
    }
}

/// <summary>
/// The tables a person imported, for every project of this computer (docs/index.html#cor-luts). The bytes are kept as they came, under their own
/// hash, and only <see cref="CubeLut"/> reads them: FFmpeg never receives the file.
/// </summary>
public sealed class ColorLuts(AppPaths paths, TimeProvider clock, TimeSpan? patience = null)
{
    internal const string Contract = "clipforge.color-lut";
    private const string Folder = "color-luts";
    private readonly ColorRecords<ColorLut> records = new(paths, Folder, Contract, patience ?? ColorTurn.Usual);
    private readonly ColorTurn writing = new(paths, Folder, "writing") { Patience = patience ?? ColorTurn.Usual };
    // The last ones read. A file of 129 points takes a second to read, and the live preview asks again at every move of a control.
    private readonly List<CubeLut> open = [];
    private const int Open = 3;

    internal async Task<ColorLut> ImportAsync(HttpRequest request, CancellationToken ct)
    {
        var (metadata, file) = await VisualAssetEndpoints.ReadUploadAsync(request, CubeLut.MaxBytes, TooLarge, ct);
        var (input, role, expects, produces) = Answers(metadata);
        VisualAssetValidation.ValidateLocal(input, clock.GetUtcNow());
        var name = FileName(file.FileName);
        using var memory = new MemoryStream((int)file.Length);
        await file.CopyToAsync(memory, ct);
        var bytes = memory.GetBuffer().AsMemory(0, (int)memory.Length);
        // Read before anything is written: a file that is not a table leaves nothing behind.
        var lut = await Task.Run(() => CubeLut.Read(bytes, ct), ct);
        // The answers go through the check of the layer that will carry them.
        Grading.Validate(new(Grading.Version, Grading.MathVersion, [new("lut", "lut", Options: new Dictionary<string, string>
            { ["table"] = lut.Sha256, ["role"] = role, ["expects"] = expects, ["produces"] = produces })]));
        var record = new ColorLut(lut.Sha256, name, bytes.Length, lut.Is3D, lut.Size, input.Title!, input.Creator!, input.License!, input.LicenseUrl, input.SourceUrl,
            input.Authorization!, input.AccessedAt, input.Restrictions, role, expects, produces, lut.Notes, clock.GetUtcNow());
        using (await writing.TakeAsync(ct))
        {
            if (!await HasFileAsync(lut.Sha256, ct))
            {
                var target = FilePath(lut.Sha256);
                Directory.CreateDirectory(Path.GetDirectoryName(target)!);
                var staged = $"{target}.{Guid.NewGuid():N}.tmp";
                try
                {
                    await using (var output = new FileStream(staged, FileMode.CreateNew, FileAccess.Write, FileShare.None)) await output.WriteAsync(bytes, ct);
                    File.Move(staged, target, overwrite: true);
                }
                finally { File.Delete(staged); }
            }
            // The same file again corrects its record, or brings back one that was retired. Its first date stays.
            if (await ReadAsync(lut.Sha256, ct) is { } before) record = record with { ImportedAt = before.ImportedAt };
            await records.WriteAsync(lut.Sha256, record, ct);
        }
        Keep(lut);
        return record;
    }

    internal async Task<IReadOnlyList<ColorLut>> ListAsync(bool retired, CancellationToken ct) => [.. (await records.ListAsync(ct)).Where(lut => retired || !lut.Retired)
        .OrderBy(lut => lut.Title, StringComparer.OrdinalIgnoreCase).ThenBy(lut => lut.Sha256, StringComparer.Ordinal)];

    internal async Task<ColorLut> GetAsync(string sha256, CancellationToken ct)
    {
        if (!Valid(sha256)) throw new ArgumentException("Informe a LUT pelo SHA-256 do arquivo: 64 letras minúsculas e números.");
        return await ReadAsync(sha256, ct) ?? throw new KeyNotFoundException("LUT não encontrada neste computador.");
    }

    /// <summary>Takes a table out of the list. Nothing is deleted: a saved video, or a style, may point to it.</summary>
    internal async Task<ColorLut> RetireAsync(string sha256, CancellationToken ct)
    {
        using (await writing.TakeAsync(ct))
        {
            var record = await GetAsync(sha256, ct) with { Retired = true };
            await records.WriteAsync(sha256, record, ct);
            return record;
        }
    }

    /// <summary>Which of these grades' tables are not here. It looks for the files and does not read them.</summary>
    internal IReadOnlyList<string> Missing(GradeDocument grade) => [.. SequenceGrades.Tables(grade).Distinct().Where(table => !Valid(table) || !File.Exists(FilePath(table)))];

    /// <summary>The tables that some grades name, by SHA-256.</summary>
    /// <param name="catalog">Null, as in a service without one, has no table.</param>
    /// <exception cref="SequenceMediaException">One of them is not here, or its file changed.</exception>
    internal static async Task<IReadOnlyDictionary<string, CubeLut>> OpenAsync(ColorLuts? catalog, IEnumerable<GradeDocument> grades, CancellationToken ct)
    {
        var found = new Dictionary<string, CubeLut>(StringComparer.Ordinal);
        foreach (var table in grades.SelectMany(SequenceGrades.Tables).Distinct())
            found[table] = catalog is null ? throw Absent(table, null) : await catalog.OpenAsync(table, ct);
        return found;
    }

    private async Task<CubeLut> OpenAsync(string table, CancellationToken ct)
    {
        lock (open) if (open.Find(lut => lut.Sha256 == table) is { } ready) return ready;
        var lut = await ReadFileAsync(table, ct) ?? throw Absent(table, Valid(table) ? await ReadAsync(table, ct) : null);
        Keep(lut);
        return lut;
    }

    private void Keep(CubeLut lut)
    {
        lock (open)
        {
            open.RemoveAll(other => other.Sha256 == lut.Sha256);
            open.Add(lut);
            if (open.Count > Open) open.RemoveAt(0);
        }
    }

    private async Task<bool> HasFileAsync(string sha256, CancellationToken ct) => await ReadFileAsync(sha256, ct) is not null;

    /// <summary>Null when the file is not here or is not the one that was imported.</summary>
    private async Task<CubeLut?> ReadFileAsync(string sha256, CancellationToken ct)
    {
        if (!Valid(sha256)) return null;
        try
        {
            var path = FilePath(sha256);
            if (new FileInfo(path).Length > CubeLut.MaxBytes) return null;
            var bytes = await File.ReadAllBytesAsync(path, ct);
            return await Task.Run(() => CubeLut.Read(bytes, ct), ct) is { } lut && lut.Sha256 == sha256 ? lut : null;
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or ArgumentException) { return null; }
    }

    private Task<ColorLut?> ReadAsync(string sha256, CancellationToken ct) => records.ReadAsync(sha256, ct);

    private static SequenceMediaException Absent(string table, ColorLut? record) => new($"A LUT {(record is null ? $"{table[..Math.Min(12, table.Length)]}…" : $"«{record.Title}» ({record.FileName})")}" +
        " não está neste computador, ou o arquivo dela mudou. Importe o arquivo de novo, ou tire a camada de cor que a usa.");

    /// <summary>The metadata of any local file, and the three answers that only a table has.</summary>
    private static (LocalVisualAssetInput Input, string Role, string Expects, string Produces) Answers(string metadata)
    {
        JsonObject given;
        try { given = JsonNode.Parse(metadata, documentOptions: new() { AllowDuplicateProperties = false }) as JsonObject ?? throw new JsonException(); }
        catch (JsonException) { throw new ArgumentException("Envie os metadados da LUT como um objeto JSON válido, sem campo repetido."); }
        string? Take(string name)
        {
            if (!given.Remove(name, out var value) || value is null) return null;
            return value is JsonValue text && text.TryGetValue<string>(out var said) ? said : throw new ArgumentException($"{name}: use um texto entre aspas.");
        }
        var role = Take("role") ?? throw new ArgumentException("Diga em role se a LUT é técnica (technical: converte a gravação) ou criativa (creative: dá um estilo). O arquivo não traz essa informação.");
        var (expects, produces) = (Take("expects"), Take("produces"));
        if (expects is null || produces is null)
            throw new ArgumentException("Diga em expects a cor que a LUT espera e em produces a que ela entrega: bt709, hlg, pq, o nome de um perfil Log, ou unknown se você não sabe.");
        return (VisualAssetEndpoints.ParseMetadata(given.ToJsonString()), role, expects, produces);
    }

    private static string FileName(string? given) =>
        given is { Length: >= 6 and <= 200 } && given.EndsWith(".cube", StringComparison.OrdinalIgnoreCase) && !given.Contains("..", StringComparison.Ordinal) &&
            !given.Any(letter => char.IsControl(letter) || letter is '/' or '\\' or ':' or '*' or '?' or '"' or '<' or '>' or '|')
            ? given : throw new ArgumentException("Envie um arquivo .cube com um nome simples, de até 200 letras, sem pastas.");

    private static ProductionRequestException TooLarge() => new(413, "lut_too_large", $"A LUT tem mais de {CubeLut.MaxBytes / 1024 / 1024} MB, o limite deste programa.");
    private static bool Valid(string? sha256) => sha256 is { Length: 64 } && sha256.All(char.IsAsciiHexDigitLower);
    private string FilePath(string sha256) => paths.SafeUnderRoot(Path.Combine(paths.Root, "production", Folder, "files", $"{sha256}.cube"));
}

/// <summary>The adjustments a person saved to use again, for every project of this computer (docs/index.html#cor-salvos).</summary>
/// <param name="patience">How long to wait for another ClipForge. Null is the usual.</param>
public sealed class ColorStyles(AppPaths paths, ColorLuts luts, TimeProvider clock, TimeSpan? patience = null)
{
    internal const string Contract = "clipforge.color-style";
    private const string Folder = "color-styles";
    internal const int MaxName = 80;
    private readonly ColorRecords<ColorStyle> records = new(paths, Folder, Contract, patience ?? ColorTurn.Usual);
    private readonly ColorTurn writing = new(paths, Folder, "writing") { Patience = patience ?? ColorTurn.Usual };

    /// <param name="MissingTables">Imported tables that the style uses and this computer does not have.</param>
    internal sealed record Listed(Guid Id, string Name, GradeDocument Grade, DateTimeOffset CreatedAt, DateTimeOffset UpdatedAt, bool Retired, IReadOnlyList<string> MissingTables);
    private sealed record Input(string? Name, JsonElement? Grade);
    private static readonly JsonSerializerOptions Json = new(SequenceAssemblyContract.Json) { AllowDuplicateProperties = false };

    internal async Task<IReadOnlyList<Listed>> ListAsync(bool retired, CancellationToken ct) => [.. (await records.ListAsync(ct)).Where(style => retired || !style.Retired)
        .OrderBy(style => style.Name, StringComparer.CurrentCultureIgnoreCase).ThenBy(style => style.Id).Select(Show)];

    internal async Task<Listed> GetAsync(Guid id, CancellationToken ct) => Show(await FindAsync(id, ct) ?? throw NotFound());

    /// <summary>Makes the style, renames it or changes its layers. The id comes from who asks, so the same request twice makes one style.</summary>
    internal async Task<Listed> PutAsync(Guid id, JsonElement body, CancellationToken ct)
    {
        Input input;
        try { input = body.Deserialize<Input>(Json) ?? throw new JsonException(); }
        catch (JsonException) { throw new ArgumentException("Envie name, grade ou os dois, sem outros campos."); }
        if (id == Guid.Empty) throw new ArgumentException("Informe um UUID novo para o estilo.");
        var name = input.Name?.Trim();
        if (input.Name is not null && (name!.Length is 0 or > MaxName || name.Any(char.IsControl)))
            throw EditRefusal.Field("name", $"Dê ao estilo um nome de 1 a {MaxName} letras.");
        var grade = input.Grade is { ValueKind: not JsonValueKind.Null } given ? SequenceColorPreview.Read(given) : null;
        if (grade is { Layers.Count: 0, Halation: not { Enabled: true }, Grain: not { Enabled: true } })
            throw EditRefusal.Field("grade", "Um estilo precisa de pelo menos uma camada de cor, do halo ou do grão ligado.");
        if (grade is not null && luts.Missing(grade) is [var missing, ..])
            throw EditRefusal.Of(EditRefusal.LutMissing, $"grade: a LUT {missing[..12]}… não está neste computador. Importe o arquivo antes de guardar o estilo.");
        using (await writing.TakeAsync(ct))
        {
            var before = await FindAsync(id, ct);
            if (before is null && (name is null || grade is null)) throw new ArgumentException("Um estilo novo precisa de name e de grade.");
            var now = clock.GetUtcNow();
            var style = new ColorStyle(id, name ?? before!.Name, grade ?? before!.Grade, before?.CreatedAt ?? now, now);
            if ((await records.ListAsync(ct)).Any(other => other.Id != id && !other.Retired && string.Equals(other.Name, style.Name, StringComparison.CurrentCultureIgnoreCase)))
                throw new SequenceConflictException($"Já existe um estilo chamado «{style.Name}». Use outro nome.");
            if (before is { Retired: false } && before.Name == style.Name && Grading.Write(before.Grade) == Grading.Write(style.Grade)) return Show(before);
            await records.WriteAsync(id.ToString("N"), style, ct);
            return Show(style);
        }
    }

    /// <summary>Takes a style out of the list. Its file stays, and putting it again brings it back.</summary>
    internal async Task<Listed> RetireAsync(Guid id, CancellationToken ct)
    {
        using (await writing.TakeAsync(ct))
        {
            var style = await FindAsync(id, ct) ?? throw NotFound();
            if (!style.Retired) await records.WriteAsync(id.ToString("N"), style = style with { Retired = true, UpdatedAt = clock.GetUtcNow() }, ct);
            return Show(style);
        }
    }

    private Task<ColorStyle?> FindAsync(Guid id, CancellationToken ct) => records.ReadAsync(id.ToString("N"), ct);
    private Listed Show(ColorStyle style) => new(style.Id, style.Name, style.Grade, style.CreatedAt, style.UpdatedAt, style.Retired, luts.Missing(style.Grade));
    private static KeyNotFoundException NotFound() => new("Estilo de cor não encontrado neste computador.");
}
