using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

/// <summary>
/// How long a voice takes, for the queue of the machine to choose who goes first. Without it the queue uses the median of the last runs of
/// the row, and a narration that is rarely made has none: it entered as the longest job there is (<c>MachineScheduler.UnknownEstimateS</c>).
/// </summary>
internal static class NarrationEstimate
{
    private const double WordsPerSecond = 2.7;

    /// <summary>Measured on the RX 9060 XT: opening the model, seconds of work for each second of voice, and what each paragraph costs
    /// besides its length (a short sentence of VoxCPM2 takes some 7 s for 1 s of voice).</summary>
    private static (double Open, double PerVoiceSecond, double PerParagraph) Cost(string modelId) =>
        !NarrationEngines.IsGpu(modelId) ? (2, 0.2, 0.2)
        : modelId.StartsWith("voxcpm2-", StringComparison.Ordinal) ? (65, 1, 6)
        : (30, 1.5, 2);

    /// <summary>Null when there is nothing to say: the queue keeps its own careful value.</summary>
    internal static double? Seconds(string? modelId, IReadOnlyCollection<string>? texts)
    {
        if (modelId is null || texts is null) return null;
        var (open, perVoiceSecond, perParagraph) = Cost(modelId);
        // Every paragraph is already kept: the model never opens, only the parts are joined.
        if (texts.Count == 0) return 1;
        var words = texts.Sum(text => text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Length);
        return Math.Round(open + words / WordsPerSecond * perVoiceSecond + texts.Count * perParagraph);
    }
}

public sealed partial class NarrationService
{
    /// <summary>The paragraphs a queued narration still has to say: the ones already kept cost nothing. Null when the request cannot be
    /// read; the job itself says what is wrong with it.</summary>
    internal static async Task<IReadOnlyCollection<string>?> TextsToSpeakAsync(AppDbContext db, Guid jobId, CancellationToken ct)
    {
        var row = await (from work in db.Set<NarrationWork>().AsNoTracking()
                         where work.JobId == jobId
                         join script in db.Set<EnglishScriptRevision>() on work.ScriptRevisionId equals script.Id
                         join profile in db.Set<NarrationProfile>() on work.ProfileId equals profile.Id
                         select new { work.ProductionProjectId, work.RegenerateParagraphIdsJson, work.ChoicesJson, Script = script.DocumentJson, Profile = profile })
            .SingleOrDefaultAsync(ct);
        if (row is null) return null;
        try
        {
            if (JsonSerializer.Deserialize<EnglishScriptDocument>(row.Script, ProductionJson.Options) is not { } document) return null;
            var forced = JsonSerializer.Deserialize<Guid[]>(row.RegenerateParagraphIdsJson, ProductionJson.Options) ?? [];
            var choices = JobChoices.Read(row.ChoicesJson);
            var (reseeded, chosen) = (choices.Reseeded(), choices.Chosen());
            var paragraphs = BuildParagraphs(document, ReadProfile(row.Profile));
            var kept = await ReusableAudioAsync(db, row.ProductionProjectId,
                paragraphs.Select(paragraph => paragraph.InputSha256).ToHashSet(StringComparer.Ordinal), ct);
            return [.. paragraphs.Where(item => !chosen.Contains(item.Paragraph.Id)
                && (forced.Contains(item.Paragraph.Id) || reseeded.Contains(item.Paragraph.Id) || !kept.ContainsKey(item.InputSha256))).Select(item => item.SpokenText)];
        }
        catch (Exception exception) when (exception is JsonException or InvalidOperationException) { return null; }
    }
}
