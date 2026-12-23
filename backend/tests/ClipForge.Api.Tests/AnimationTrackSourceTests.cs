using System.Text;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Core.Animation;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Tests;

/// <summary>The animation API says when the track catalog is not on this machine, and where it looked for it.</summary>
public sealed class AnimationTrackSourceTests : IDisposable
{
    private readonly AnimationSandbox sandbox = new();
    private string CatalogPath => Path.Combine(sandbox.Folder, "Clips", "_trilhas", "catalogo.json");

    public void Dispose() => sandbox.Dispose();

    private AnimationTrackCatalogSource Source() =>
        new(new VerticalAdTrackCatalogStore(new RepositoryPathGuard(sandbox.Paths), Options.Create(new VerticalAdOptions())));

    [Fact]
    public async Task AMissingCatalogSaysSoWithThePathAndTheDocumentCarriesTheSameWords()
    {
        var listing = await Source().ListAsync(default);
        Assert.Empty(listing.Tracks);
        Assert.Equal([CatalogPath], listing.Searched);
        Assert.StartsWith("Catálogo de trilhas não encontrado nesta máquina: " + CatalogPath, listing.Notice);

        var document = AnimationSandbox.DocumentText(30).Replace("\"version\": 1, \"width\"", "\"version\": 2, \"width\"")
            .Replace("\"brand\": \"pixel\",", "\"brand\": \"pixel\", \"audio\": { \"music\": { \"trackId\": \"faixa\" } },");
        var store = new AnimationStore(sandbox.Paths, new AnimationContextBuilder(sandbox.Tools, sandbox.Narrations, Source()));
        var (result, _) = await store.ValidateAsync(Encoding.UTF8.GetBytes(document), null, default);
        Assert.Equal(listing.Notice, Assert.Single(result.Issues, issue => issue.Code == AnimationIssueCodes.MusicTrackNotFound).Hint);
    }

    [Fact]
    public async Task AnInvalidCatalogIsNotCalledMissingAndAValidOneHasNoNotice()
    {
        Directory.CreateDirectory(Path.GetDirectoryName(CatalogPath)!);
        await File.WriteAllTextAsync(CatalogPath, "{}");
        Assert.StartsWith("Catálogo de trilhas inválido em " + CatalogPath, (await Source().ListAsync(default)).Notice);

        await File.WriteAllTextAsync(CatalogPath, """{"schema":"clipforge.track-catalog","version":1,"tracks":[]}""");
        var listing = await Source().ListAsync(default);
        Assert.Null(listing.Notice);
        Assert.Equal([CatalogPath], listing.Searched);
    }
}
