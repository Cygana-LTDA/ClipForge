using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Production;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The local catalog of music: what enters, with what record, and what is refused later. Every sound here is a tone.</summary>
public sealed class SequenceMusicAssetsTests : IDisposable
{
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-music-").FullName;
    private readonly ProcessRunner runner = new(NullLogger<ProcessRunner>.Instance);
    private readonly Guid project = Guid.NewGuid();
    private readonly AppPaths paths;
    private readonly SequenceMusicAssets assets;
    private readonly SequenceService sequences;

    public SequenceMusicAssetsTests()
    {
        paths = new(Path.Combine(folder, "data"));
        var contexts = new Contexts(Path.Combine(paths.Root, "database", "music.db"));
        using (var db = contexts.CreateDbContext())
        {
            db.Database.EnsureCreated();
            db.Projects.Add(new() { Id = project, Name = "Tom", OriginalFileName = "fonte.mov", SourcePath = "fonte.mov", DurationSeconds = 1 });
            db.SaveChanges();
        }
        assets = new(contexts, paths, runner, TimeProvider.System);
        sequences = new(contexts, new(runner), TimeProvider.System, new TranscriptSnapshotReader(),
            new(contexts, paths, new(paths, runner), TimeProvider.System), null, assets);
    }

    [Fact]
    public async Task AFileEntersWithItsHashItsMeasuredLengthAndItsLicenseAndTheOriginalStaysAsItWas()
    {
        var file = await ToneAsync("tom.mp3", "44100", 1.3);
        var before = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(file)));
        var asset = await ImportAsync(file);
        Assert.Equal(before, Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(file))));
        Assert.Equal((before, "mp3", new FileInfo(file).Length), (asset.Media.Sha256, asset.Media.Extension, asset.Media.Bytes));
        // MP3 has whole blocks: the decoded length is the one the sequence can count on.
        Assert.InRange(asset.Media.Samples, 1.3 * 48_000 - 1, 1.36 * 48_000);
        Assert.InRange(asset.Media.LoudnessLufs!.Value, -25, -10);
        Assert.Equal(("Uso de teste", "Material sintético criado no teste."), (asset.Credit.License, asset.Credit.Authorization));

        Assert.Equal(asset.Id, (await ImportAsync(file)).Id);
        Assert.Equal(asset.Id, Assert.Single(await assets.ListAsync(project, default)).Id);
        Assert.NotEqual(asset.Id, (await ImportAsync(file, title: "Outro nome")).Id);
        Assert.Single(Directory.EnumerateFiles(Path.Combine(paths.Root, "production", "sequence-music"), "*", SearchOption.AllDirectories));
        var content = await assets.OpenContentAsync(project, asset.Id, default);
        await using (content.Stream) Assert.Equal(("audio/mpeg", asset.Media.Bytes), (content.ContentType, content.Stream.Length));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => assets.GetAsync(Guid.NewGuid(), asset.Id, default));
    }

    [Fact]
    public async Task WithoutLicenseOrAuthorizationOrSoundTheFileIsRefusedAndNothingIsKept()
    {
        var file = await ToneAsync("tom.wav", "48000", 1.1);
        foreach (var refused in new[] { () => ImportAsync(file, authorized: false), () => ImportAsync(file, license: " "), () => ImportAsync(file, authorization: "") })
            Assert.Contains("autorização", (await Assert.ThrowsAsync<ProductionRequestException>(refused)).Message);
        var text = Path.Combine(folder, "lista.mp3");
        await File.WriteAllTextAsync(text, "#EXTM3U\nhttp://127.0.0.1/musica.mp3\n");
        var broken = Path.Combine(folder, "quebrada.wav");
        await File.WriteAllBytesAsync(broken, "RIFF\0\0\0\0WAVEfmt quebrado"u8.ToArray());
        foreach (var invalid in new[] { text, broken })
            Assert.Contains("WAV, FLAC, MP3 ou M4A", (await Assert.ThrowsAsync<ArgumentException>(() => ImportAsync(invalid))).Message);
        Assert.Contains("1 segundo", (await Assert.ThrowsAsync<ArgumentException>(async () => await ImportAsync(await ToneAsync("curto.wav", "48000", .5)))).Message);
        Assert.Empty(Directory.EnumerateFiles(Path.Combine(paths.Root, "production"), "*", SearchOption.AllDirectories));
        Assert.Empty(await assets.ListAsync(project, default));
    }

    [Fact]
    public async Task AFileOrARecordChangedAfterTheAuthorizationIsRefused()
    {
        var asset = await ImportAsync(await ToneAsync("tom.flac", "48000", 1.1));
        // The batch reads the same record and bytes, and says which operation has the problem.
        var put = new PutMusic(asset.Id, 0, 30, -12);
        Assert.Equal((1, asset.Id), (await sequences.ReadMusicAsync(project, [new DeleteMusic(), put], default)).Select(found => (found.Key, found.Value.Id)).Single());
        Assert.Equal(1, (await Assert.ThrowsAsync<AssemblyOperationException>(() =>
            sequences.ReadMusicAsync(project, [put, put with { AssetId = new string('0', 64) }], default))).Index);
        var blob = Directory.EnumerateFiles(Path.Combine(paths.Root, "production", "sequence-music", "media"), "*.flac", SearchOption.AllDirectories).Single();
        var bytes = await File.ReadAllBytesAsync(blob);
        bytes[^1] ^= 1;
        await File.WriteAllBytesAsync(blob, bytes);
        Assert.Contains("mudou desde a autorização",
            (await Assert.ThrowsAsync<SequenceMediaException>(() => assets.OpenVerifiedAsync(asset.Media, default))).Message);
        Assert.Contains("mudou desde a autorização",
            (await Assert.ThrowsAsync<AssemblyOperationException>(() => sequences.ReadMusicAsync(project, [put], default))).Message);

        var catalog = Path.Combine(paths.Project(project), "sequence-music");
        var record = Path.Combine(catalog, asset.Id + ".json");
        var json = await File.ReadAllTextAsync(record);
        await File.WriteAllTextAsync(record, json.Replace("Uso de teste", "Livre", StringComparison.Ordinal));
        await Assert.ThrowsAsync<SequenceMediaException>(() => assets.GetAsync(project, asset.Id, default));
        // Written by hand, with a name that matches its content, and still without a license.
        var forged = Encoding.UTF8.GetBytes(json.Replace("Uso de teste", "", StringComparison.Ordinal));
        var id = Convert.ToHexStringLower(SHA256.HashData(forged));
        await File.WriteAllBytesAsync(Path.Combine(catalog, id + ".json"), forged);
        Assert.Contains("licença", (await Assert.ThrowsAsync<SequenceMediaException>(() => assets.GetAsync(project, id, default))).Message);
    }

    private async Task<string> ToneAsync(string name, string rate, double seconds)
    {
        var path = Path.Combine(folder, name);
        await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i",
            FormattableString.Invariant($"sine=frequency=330:sample_rate={rate}:duration={seconds}"), "-ac", "2", path], default);
        return path;
    }

    private Task<SequenceMusicAsset> ImportAsync(string file, string title = "Tom de teste", string license = "Uso de teste",
        string authorization = "Material sintético criado no teste.", bool authorized = true) =>
        ImportAsync(assets, project, file, title, license, authorization, authorized);

    internal static async Task<SequenceMusicAsset> ImportAsync(SequenceMusicAssets assets, Guid project, string file, string title = "Tom de teste",
        string license = "Uso de teste", string authorization = "Material sintético criado no teste.", bool authorized = true)
    {
        using var form = new MultipartFormDataContent();
        form.Add(new ByteArrayContent(await File.ReadAllBytesAsync(file)), "file", Path.GetFileName(file));
        form.Add(JsonContent.Create(new { title, creator = "Teste local", license, authorization, authorized,
            accessedAt = DateOnly.FromDateTime(DateTime.UtcNow) }), "metadata");
        var context = new DefaultHttpContext();
        context.Request.ContentType = form.Headers.ContentType!.ToString();
        context.Request.Body = await form.ReadAsStreamAsync();
        return await assets.ImportAsync(project, context.Request, default);
    }

    public void Dispose() => Directory.Delete(folder, recursive: true);

    private sealed class Contexts(string path) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() =>
            new(new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={path};Pooling=False").Options);
    }
}
