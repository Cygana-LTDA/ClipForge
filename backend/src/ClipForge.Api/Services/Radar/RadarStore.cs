
using System.Text.Json;

namespace ClipForge.Api.Services.Radar;

/// <summary>Stores each accepted research package as an immutable directory and derives the idea bank from its history.</summary>
public sealed class RadarStore(AppPaths paths, TimeProvider clock)
{
    private readonly string root = paths.SafeUnderRoot(Path.Combine(paths.Root, "radar"));
    private readonly FolderTurn gate = new(paths.SafeUnderRoot(Path.Combine(paths.Root, "radar", "writing.lock")), () => new RadarConflictException(RadarConflictException.Busy));

    public async Task<RadarWorkspace> GetAsync(CancellationToken ct)
    {
        using (await gate.TakeToReadAsync(ct))
        {
            var runs = await ReadRunsAsync(ct);
            var ideas = new List<RadarIdeaEntry>();
            foreach (var group in runs.SelectMany(run => run.Ideas.Select(idea => (Run: run, Idea: idea)))
                .GroupBy(item => (item.Run.Mode, item.Idea.Key)))
            {
                var latest = group.First();
                var status = await ReadStatusAsync(group.Key.Mode, group.Key.Key, ct);
                var history = group.Select(item => new RadarIdeaRevision(item.Run.Id, item.Run.ResearchedAt,
                    item.Idea.Theme, item.Idea.Score.Total)).ToArray();
                ideas.Add(new RadarIdeaEntry(latest.Idea.Key, latest.Run.Mode, latest.Run.Id, latest.Run.ResearchedAt,
                    status, RadarContract.Priority(latest.Idea.Score.Total), latest.Idea.Score.Total, latest.Idea,
                    latest.Run.Evidence.Where(evidence => latest.Idea.EvidenceIds.Contains(evidence.Id)).ToArray(), history));
            }
            return new RadarWorkspace(
                ideas.OrderByDescending(idea => idea.Score).ThenByDescending(idea => idea.ResearchedAt).ToArray(),
                runs.Select(ToRun).ToArray());
        }
    }

    public async Task<RadarImportResult> ImportAsync(byte[] bytes, bool preview, CancellationToken ct)
    {
        var research = RadarContract.Read(bytes);
        var sha = ContentDigest.GetHash(bytes);
        using (preview ? await gate.TakeToReadAsync(ct) : await gate.TakeAsync(ct))
        {
            var existingFile = PackageFile(RunDirectory(research.Id));
            if (File.Exists(existingFile))
                return await CheckReplayAsync(research, bytes, sha, existingFile, ct);

            var knownKeys = (await ReadRunsAsync(ct)).Where(run => run.Mode == research.Mode)
                .SelectMany(run => run.Ideas).Select(idea => idea.Key).ToHashSet(StringComparer.Ordinal);
            if (!preview && !await StoreRunAsync(research, bytes, sha, ct))
                return await CheckReplayAsync(research, bytes, sha, existingFile, ct);

            return Result(research, sha, false, key => knownKeys.Contains(key) ? "updated" : "created");
        }
    }

    public async Task<string> SetStatusAsync(string mode, string key, RadarStatusUpdate change, CancellationToken ct)
    {
        if (!RadarContract.IsMode(mode) || key.Length > 100 || !RadarContract.IsKey(key))
            throw new KeyNotFoundException("Ideia não encontrada.");
        if (!RadarContract.IsStatus(change.ExpectedStatus) || !RadarContract.IsStatus(change.Status))
            throw new InvalidDataException("Status de produção inválido.");

        using (await gate.TakeToReadAsync(ct))
        {
            var runs = await ReadRunsAsync(ct);
            if (!runs.Any(run => run.Mode == mode && run.Ideas.Any(idea => idea.Key == key)))
                throw new KeyNotFoundException("Ideia não encontrada.");
            var current = await ReadStatusAsync(mode, key, ct);
            if (current == change.Status) return current;
            if (current != change.ExpectedStatus)
                throw new RadarConflictException("O status mudou em outra janela. Atualize o painel e tente novamente.");

            var target = StatusFile(mode, key);
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            var temporary = target + "." + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                await File.WriteAllTextAsync(temporary, change.Status, ct);
                ct.ThrowIfCancellationRequested();
                File.Move(temporary, target, overwrite: true);
            }
            finally { File.Delete(temporary); }
            return change.Status;
        }
    }

    public string PackagePath(Guid id) => PackageFile(RunDirectory(id));
    public string ReportPath(Guid id) => Path.Combine(RunDirectory(id), "relatorios", "relatorio.md");

    public async Task<string?> ScriptPathAsync(Guid id, string key, CancellationToken ct)
    {
        var research = await FindRunAsync(id, ct);
        return research?.Ideas.Any(idea => idea.Key == key && idea.Script is not null) == true
            ? Path.Combine(RunDirectory(id), "roteiros", $"roteiro-{key}.md") : null;
    }

    public async Task<string?> CapturePathAsync(Guid id, string name, CancellationToken ct)
    {
        var research = await FindRunAsync(id, ct);
        return research?.Captures.Any(capture => capture.Name == name) == true
            ? CaptureFile(RunDirectory(id), name) : null;
    }

    private async Task<bool> StoreRunAsync(RadarResearch research, byte[] bytes, string sha, CancellationToken ct)
    {
        var target = RunDirectory(research.Id);
        // Stage next to the destination so a directory rename exposes the complete run in one step.
        var staged = paths.SafeUnderRoot(Path.Combine(root, "pesquisas", ".import-" + Guid.NewGuid().ToString("N")));
        try
        {
            foreach (var folder in new[] { "dados-brutos", "relatorios", "historico", "roteiros" })
                Directory.CreateDirectory(Path.Combine(staged, folder));
            await File.WriteAllBytesAsync(PackageFile(staged), bytes, ct);
            foreach (var capture in research.Captures)
                await File.WriteAllBytesAsync(CaptureFile(staged, capture.Name), capture.Content, ct);

            var receipt = new { research.Id, research.Mode, research.ResearchedAt, ImportedAt = clock.GetUtcNow(), Sha256 = sha };
            await File.WriteAllBytesAsync(Path.Combine(staged, "historico", "registro.json"),
                JsonSerializer.SerializeToUtf8Bytes(receipt, RadarContract.Json), ct);
            await File.WriteAllTextAsync(Path.Combine(staged, "relatorios", "relatorio.md"), RadarReport.Build(research), ct);
            foreach (var idea in research.Ideas.Where(idea => idea.Script is not null))
                await File.WriteAllTextAsync(Path.Combine(staged, "roteiros", $"roteiro-{idea.Key}.md"), idea.Script!, ct);

            ct.ThrowIfCancellationRequested();
            try { Directory.Move(staged, target); }
            catch (IOException) when (File.Exists(PackageFile(target))) { return false; }
            return true;
        }
        finally
        {
            if (Directory.Exists(staged)) Directory.Delete(staged, recursive: true);
        }
    }

    private async Task<RadarResearch[]> ReadRunsAsync(CancellationToken ct)
    {
        var directory = Path.Combine(root, "pesquisas");
        if (!Directory.Exists(directory)) return [];

        var runs = new List<RadarResearch>();
        foreach (var folder in Directory.EnumerateDirectories(directory))
        {
            if (!Guid.TryParseExact(Path.GetFileName(folder), "N", out var id)) continue;
            if (await FindRunAsync(id, ct) is { } run) runs.Add(run);
        }
        // Research time defines the current revision, including when an older package is imported later.
        return runs.OrderByDescending(run => run.ResearchedAt).ThenByDescending(run => run.Id).ToArray();
    }

    internal async Task<RadarResearch?> FindRunAsync(Guid id, CancellationToken ct)
    {
        var path = PackagePath(id);
        return File.Exists(path) ? RadarContract.Read(await File.ReadAllBytesAsync(path, ct)) : null;
    }

    private async Task<string> ReadStatusAsync(string mode, string key, CancellationToken ct)
    {
        var file = StatusFile(mode, key);
        return File.Exists(file) ? await File.ReadAllTextAsync(file, ct) : RadarContract.InitialStatus;
    }

    private static async Task<RadarImportResult> CheckReplayAsync(RadarResearch research, byte[] bytes,
        string sha, string existingFile, CancellationToken ct)
    {
        var saved = await File.ReadAllBytesAsync(existingFile, ct);
        if (!saved.AsSpan().SequenceEqual(bytes))
            throw new RadarConflictException("Este ID já pertence a outro pacote. Use um novo ID para uma nova rodada.");
        return Result(research, sha, true, _ => "duplicate");
    }

    private static RadarImportResult Result(RadarResearch research, string sha, bool duplicate, Func<string, string> effect) =>
        new(research.Id, research.Mode, sha, duplicate, research.Ideas.Select(
            idea => new RadarImportItem(idea.Key, idea.Theme, effect(idea.Key))).ToArray(),
            research.Evidence.Count, research.Captures.Count);

    private static RadarRun ToRun(RadarResearch run) =>
        new(run.Id, run.Mode, run.ResearchedAt, run.Region, run.Language, run.Scope, run.Summary, run.Evidence,
            run.Captures.Select(capture => new RadarCaptureInfo(capture.Name, capture.Kind,
                ContentDigest.GetHash(capture.Content))).ToArray(),
            run.Ideas.Where(idea => idea.Script is not null).Select(idea => new RadarScriptRef(idea.Key, idea.Title)).ToArray(),
            run.Ideas.Count);

    private string RunDirectory(Guid id) => Path.Combine(root, "pesquisas", id.ToString("N"));
    private string StatusFile(string mode, string key) => Path.Combine(root, "status", mode, $"status-{key}.txt");
    private static string PackageFile(string directory) => Path.Combine(directory, "dados-brutos", "pacote.json");
    private static string CaptureFile(string directory, string name) => Path.Combine(directory, "dados-brutos", "fonte-" + name);
}

internal sealed class RadarConflictException(string message) : Exception(message)
{
    internal const string Busy = "Outro ClipForge aberto está mexendo no Radar. Espere alguns segundos e tente de novo. Se continuar, feche o outro.";
}
