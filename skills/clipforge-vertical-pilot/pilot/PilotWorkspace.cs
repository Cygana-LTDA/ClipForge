using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Core.Transcripts;

namespace ClipForge.VerticalPilot;

internal sealed record PilotAsset(string File, string Title, string Author, string Origin, string License,
    DateOnly RecordedOn, string Authorization, string Sha256);
internal sealed record FixtureManifest(string TranscriptRevisionId, int WordCount, int SourceFrames,
    PilotAsset Source, PilotAsset Broll, PilotAsset Music, string FontSha256);
internal sealed record Framing(int Frame, double Scale, double X, double Y);
internal sealed record ShotChange(int FirstWordIndex, int LastWordIndex, Framing[] Framing);
internal sealed record ShotRequest(string Id, ShotChange Edit);
internal sealed record FrameRange(int StartFrame, int EndFrame);
internal sealed record Graphic(string Text, FrameRange Frames);
internal sealed record EditRequest(string TranscriptRevisionId, ShotRequest[] Shots, FrameRange Broll,
    Graphic Graphic, double MusicGain);
internal sealed record Caption(string Text, int StartFrame, int EndFrame);
internal sealed record ShotPlan(string Id, int SourceStartFrame, int SourceEndFrame, int StartFrame, int EndFrame,
    Framing[] Framing, Caption[] Captions);
internal sealed record EditRevision(string? ParentId, EditRequest Edit, FixtureManifest Assets,
    ShotPlan[] Shots, int TotalFrames);
internal sealed class InvalidEditException(string message) : Exception(message);

internal sealed class PilotWorkspace(string root, FixtureManifest fixture, TranscriptSnapshot transcript)
{
    public const int Fps = 30;
    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        WriteIndented = true,
    };
    private static readonly string[] AllowedOutputs = ["preview.mp4", "final.mp4", "contact-sheet.png", "manifest.json"];
    public FixtureManifest Fixture { get; } = fixture;
    public string Input(string file) => Path.Combine(root, "input", file);
    public string OutputRoot => Path.Combine(root, "outputs");
    private string RevisionRoot => Path.Combine(root, "revisions");

    public static async Task<PilotWorkspace> OpenAsync(string root)
    {
        root = Path.GetFullPath(root);
        var manifest = JsonSerializer.Deserialize<FixtureManifest>(
            await File.ReadAllBytesAsync(Path.Combine(root, "input", "fixture.json")), Json)
            ?? throw new InvalidOperationException("O manifesto local de fixtures está vazio.");
        ValidateAsset(manifest.Source, "source.mp4");
        ValidateAsset(manifest.Broll, "broll.mp4");
        ValidateAsset(manifest.Music, "music.wav");
        if (!IsDigest(manifest.TranscriptRevisionId) || !IsDigest(manifest.FontSha256) ||
            manifest.SourceFrames is < 1 or > 900 || manifest.WordCount is < 2 or > 100)
            throw new InvalidOperationException("Manifesto de fixtures inválido.");
        var snapshot = await new TranscriptSnapshotReader().ReadAsync(new TranscriptRevisionSource(1,
            Path.Combine(root, "input", "transcript.json"), manifest.SourceFrames / (double)Fps,
            manifest.WordCount, true, ContentHash: manifest.TranscriptRevisionId));
        snapshot.EnsureWordAnalysisCompatible();
        var store = new PilotWorkspace(root, manifest, snapshot);
        await store.VerifyAssetsAsync(default);
        Directory.CreateDirectory(store.OutputRoot);
        Directory.CreateDirectory(store.RevisionRoot);
        return store;
    }

    public Task<string> CreateAsync(EditRequest edit, CancellationToken ct) => SaveAsync(Compose(null, edit), ct);

    public Task<string> UpdateShotAsync(string id, EditRevision revision, string shotId, ShotChange edit, CancellationToken ct)
    {
        if (!revision.Edit.Shots.Any(shot => shot.Id == shotId))
            throw new InvalidEditException("O trecho não existe na revisão base.");
        var shots = revision.Edit.Shots.Select(shot => shot.Id == shotId ? shot with { Edit = edit } : shot).ToArray();
        return SaveAsync(Compose(id, revision.Edit with { Shots = shots }), ct);
    }

    public async Task<EditRevision?> FindAsync(string id, CancellationToken ct)
    {
        if (!IsDigest(id)) return null;
        var path = Path.Combine(RevisionRoot, $"{id}.json");
        if (!File.Exists(path)) return null;
        var content = await File.ReadAllBytesAsync(path, ct);
        if (Digest(content) != id) throw new InvalidOperationException("Hash inválido na revisão armazenada.");
        var revision = JsonSerializer.Deserialize<EditRevision>(content, Json)!;
        if (revision.Assets != Fixture) throw new InvalidOperationException("As fixtures da revisão foram substituídas.");
        return revision;
    }

    public string? OutputPath(string id, string file) => IsDigest(id) && AllowedOutputs.Contains(file)
        ? Path.Combine(OutputRoot, id, file) : null;

    public async Task VerifyAssetsAsync(CancellationToken ct)
    {
        var expected = new[] { (Fixture.Source.File, Fixture.Source.Sha256), (Fixture.Broll.File, Fixture.Broll.Sha256),
            (Fixture.Music.File, Fixture.Music.Sha256), ("font.ttf", Fixture.FontSha256) };
        foreach (var (file, digest) in expected)
            if (await DigestFileAsync(Input(file), ct) != digest)
                throw new InvalidOperationException($"Arquivo da fixture diverge do hash registrado: {file}.");
    }

    public static async Task<string> DigestFileAsync(string path, CancellationToken ct)
    {
        await using var stream = File.OpenRead(path);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    }

    private EditRevision Compose(string? parentId, EditRequest edit)
    {
        if (edit.TranscriptRevisionId != Fixture.TranscriptRevisionId)
            throw new InvalidEditException("A seleção por palavras deve usar a revisão de transcrição da fixture.");
        if (edit.Shots is not { Length: 2 }) throw new InvalidEditException("Informe exatamente dois trechos.");
        var plans = new List<ShotPlan>(2);
        var cursor = 0;
        foreach (var shot in edit.Shots)
        {
            if (shot?.Id is null || !Regex.IsMatch(shot.Id, "^[a-z][a-z0-9-]{0,23}$") ||
                plans.Any(plan => plan.Id == shot.Id))
                throw new InvalidEditException("Os trechos precisam de IDs distintos e válidos.");
            var change = shot.Edit;
            if (change is null || change.FirstWordIndex < 0 || change.LastWordIndex < change.FirstWordIndex ||
                change.LastWordIndex >= transcript.Words.Count)
                throw new InvalidEditException("O intervalo de índices de palavra é inválido.");
            var words = transcript.Words.Skip(change.FirstWordIndex).Take(change.LastWordIndex - change.FirstWordIndex + 1).ToArray();
            var sourceStart = StartFrame(words[0].StartSeconds);
            var sourceEnd = EndFrame(words[^1].EndSeconds);
            var duration = sourceEnd - sourceStart;
            if (duration <= 0 || sourceEnd > Fixture.SourceFrames ||
                words.Any(word => StartFrame(word.StartSeconds) < sourceStart || EndFrame(word.EndSeconds) > sourceEnd ||
                    EndFrame(word.EndSeconds) <= StartFrame(word.StartSeconds) || word.Text.Length > 32))
                throw new InvalidEditException("As palavras selecionadas não cabem no trecho da fixture.");
            ValidateFraming(change.Framing, duration);
            var captions = words.Select(word => new Caption(word.Text,
                cursor + StartFrame(word.StartSeconds) - sourceStart, cursor + EndFrame(word.EndSeconds) - sourceStart)).ToArray();
            plans.Add(new ShotPlan(shot.Id, sourceStart, sourceEnd, cursor, cursor + duration, change.Framing, captions));
            cursor += duration;
        }
        ValidateFrames(edit.Broll, cursor);
        if (edit.Graphic?.Text is not { Length: > 0 and <= 32 } || string.IsNullOrWhiteSpace(edit.Graphic.Text) ||
            edit.Graphic.Text.Any(char.IsControl)) throw new InvalidEditException("O gráfico requer uma linha de texto.");
        ValidateFrames(edit.Graphic.Frames, cursor);
        if (!double.IsFinite(edit.MusicGain) || edit.MusicGain is < 0.05 or > 0.8)
            throw new InvalidEditException("O ganho de música precisa ficar entre 0,05 e 0,8.");
        return new EditRevision(parentId, edit, Fixture, plans.ToArray(), cursor);
    }

    private async Task<string> SaveAsync(EditRevision revision, CancellationToken ct)
    {
        var content = JsonSerializer.SerializeToUtf8Bytes(revision, Json);
        var id = Digest(content);
        var target = Path.Combine(RevisionRoot, $"{id}.json");
        if (File.Exists(target)) return id;
        var temporary = Path.Combine(RevisionRoot, $"{Guid.NewGuid():N}.tmp");
        try
        {
            await File.WriteAllBytesAsync(temporary, content, ct);
            ct.ThrowIfCancellationRequested();
            try { File.Move(temporary, target); }
            catch (IOException) when (File.Exists(target)) { /* Simultaneous copies have the same content hash. */ }
        }
        finally { File.Delete(temporary); }
        return id;
    }

    private static void ValidateFraming(Framing[]? framing, int duration)
    {
        if (framing is not { Length: >= 1 and <= 8 } || framing[0]?.Frame != 0)
            throw new InvalidEditException("O enquadramento requer um keyframe no início do trecho.");
        var previous = -1;
        foreach (var key in framing)
        {
            if (key is null || key.Frame <= previous || key.Frame >= duration || !double.IsFinite(key.Scale) ||
                key.Scale is < 1 or > 1.8 || !double.IsFinite(key.X) || key.X is < 0 or > 1 ||
                !double.IsFinite(key.Y) || key.Y is < 0 or > 1)
                throw new InvalidEditException("Keyframes devem estar em ordem e respeitar os limites de escala e posição.");
            previous = key.Frame;
        }
    }

    private static void ValidateFrames(FrameRange? range, int duration)
    {
        if (range is null || range.StartFrame < 0 || range.EndFrame <= range.StartFrame || range.EndFrame > duration)
            throw new InvalidEditException("A camada precisa caber na duração da sequência.");
    }

    // Rounding includes every frame touched by a word. Near-integer errors can arise in JSON seconds.
    private static int StartFrame(double seconds) => (int)Math.Floor(seconds * Fps + 1e-8);
    private static int EndFrame(double seconds) => (int)Math.Ceiling(seconds * Fps - 1e-8);
    private static string Digest(byte[] content) => Convert.ToHexStringLower(SHA256.HashData(content));
    private static bool IsDigest(string? value) => value is { Length: 64 } &&
        value.All(character => character is >= '0' and <= '9' or >= 'a' and <= 'f');

    private static void ValidateAsset(PilotAsset? asset, string file)
    {
        if (asset is null || asset.File != file || !IsDigest(asset.Sha256) ||
            new[] { asset.Title, asset.Author, asset.Origin, asset.License, asset.Authorization }.Any(string.IsNullOrWhiteSpace) ||
            asset.RecordedOn == default)
            throw new InvalidOperationException($"O asset {file} precisa de proveniência e autorização.");
    }
}
