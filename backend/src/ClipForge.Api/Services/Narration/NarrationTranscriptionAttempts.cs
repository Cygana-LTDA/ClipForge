using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Narration;

/// <summary>A pass whose output was refused before the one that was published (<c>ModelConfigurationJson.refused</c>).</summary>
public sealed record RefusedTranscription(
    string Model, [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Sequential, string Reason);

/// <summary>
/// The Whisper models faster-whisper finds on this machine without the network: the snapshot folders of the Hugging Face
/// cache. The narration only offers itself a larger model that is already here; nothing downloads one.
/// </summary>
public static class InstalledWhisper
{
    private static readonly string[] Files = ["model.bin", "config.json", "tokenizer.json"];

    public static bool Has(string model) => Has(CacheFolder(), model);

    public static bool Has(string cache, string model)
    {
        var snapshots = Path.Combine(cache, $"models--Systran--faster-whisper-{model}", "snapshots");
        try
        {
            // An interrupted download leaves a snapshot without the weights.
            return Directory.Exists(snapshots) && Directory.EnumerateDirectories(snapshots)
                .Any(snapshot => Files.All(file => File.Exists(Path.Combine(snapshot, file))));
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException) { return false; }
    }

    /// <summary>The places huggingface_hub looks at, in its order.</summary>
    private static string CacheFolder()
    {
        foreach (var name in new[] { "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE" })
        {
            if (Environment.GetEnvironmentVariable(name) is { Length: > 0 } folder) return folder;
        }
        if (Environment.GetEnvironmentVariable("HF_HOME") is { Length: > 0 } home) return Path.Combine(home, "hub");
        var cache = Environment.GetEnvironmentVariable("XDG_CACHE_HOME") is { Length: > 0 } xdg ? xdg
            : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache");
        return Path.Combine(cache, "huggingface", "hub");
    }
}

public sealed partial class NarrationService
{
    /// <summary>
    /// Runs Whisper until an output passes the validation. Output that fails it is never repaired: its files are deleted, the reason is
    /// kept, and the next attempt of the transcriber runs from the same WAV. Only when every attempt fails does the job fail.
    /// </summary>
    private async Task<NarrationTranscript> TranscribeUntilValidAsync(Guid jobId, TranscribedAudio source, string audioPath, string language,
        IReadOnlyList<string> script, Guid transcriptId, string relativeFolder, CancellationToken ct)
    {
        var engine = transcriber ?? throw new InvalidOperationException("A transcrição de narração não está configurada nesta API.");
        var folder = paths.SafeUnderRoot(Path.Combine(paths.Root, relativeFolder));
        var attempts = engine.Attempts(language, script);
        var refused = new List<RefusedTranscription>();
        foreach (var whisper in attempts)
        {
            try
            {
                var (json, srt) = await RunWithProgressAsync(jobId,
                    (report, token) => engine.TranscribeAsync(audioPath, folder, whisper, report, token), ct);
                return await InspectTranscriptAsync(source, transcriptId, whisper, refused, relativeFolder, json, srt, ct);
            }
            // A worker that did not finish counts too: the larger model may not fit in the memory of this machine.
            catch (Exception error) when (error is InvalidDataException or ProcessFailedException)
            {
                refused.Add(new(whisper.Model, whisper.Sequential, error.Message));
                if (Directory.Exists(folder)) Directory.Delete(folder, recursive: true);
                if (refused.Count == attempts.Count)
                {
                    if (refused.Count == 1) throw;
                    throw new InvalidDataException(
                        $"Nenhuma das {refused.Count} tentativas do Whisper deu uma transcrição válida: "
                        + string.Join(" · ", refused.Select(item => $"{item.Model}{(item.Sequential ? " em sequência" : "")}: {item.Reason}")), error);
                }
            }
        }
        throw new InvalidOperationException("O Whisper da narração não ofereceu nenhuma tentativa.");
    }

    /// <summary>The refused passes a transcript records, or null when the first one was good.</summary>
    private static IReadOnlyList<RefusedTranscription>? Refused(NarrationTranscript row)
    {
        using var document = JsonDocument.Parse(row.ModelConfigurationJson);
        return document.RootElement.TryGetProperty("refused", out var refused)
            ? refused.Deserialize<RefusedTranscription[]>(ProductionJson.Options) : null;
    }
}
