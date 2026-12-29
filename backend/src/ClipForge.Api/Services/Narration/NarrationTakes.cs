using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

/// <summary>Say a paragraph again with this generation seed (GPU engines).</summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record NarrationSeedChoice(Guid ParagraphId, int Seed);

/// <summary>Use audio already generated for this paragraph: the segment of any revision that has it.</summary>
[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record NarrationTakeChoice(Guid ParagraphId, Guid SegmentId);

/// <param name="Seed">Null for engines without one.</param>
/// <param name="Current">The take the asked revision uses.</param>
/// <param name="SegmentId">The segment of the first revision that had this audio: what <c>takes</c> of a new job names.</param>
public sealed record NarrationTake(
    Guid SegmentId, Guid RevisionId, int RevisionNumber, int? Seed, int DurationMilliseconds, string AudioSha256, bool Current,
    NarrationReview? Review);
public sealed record NarrationParagraphTakes(Guid ParagraphId, int Number, string Text, IReadOnlyList<NarrationTake> Takes);

/// <summary>
/// Takes of a paragraph (docs/index.html#animacao-voz). Every audio ever generated stays in the content-addressed store with
/// the segment that used it, so a take is only a name for it: choosing one publishes a revision that points to the same bytes.
/// </summary>
public sealed partial class NarrationService
{
    /// <summary>What a job was asked for beside regenerating paragraphs (<c>NarrationWork.ChoicesJson</c>).</summary>
    private sealed record JobChoices(IReadOnlyList<NarrationSeedChoice> Seeds, IReadOnlyList<NarrationTakeChoice> Takes)
    {
        public static readonly JobChoices None = new([], []);
        [JsonIgnore] public bool Any => Seeds.Count + Takes.Count > 0;
        /// <summary>Paragraphs that are said again because of their seed.</summary>
        public HashSet<Guid> Reseeded() => [.. Seeds.Select(choice => choice.ParagraphId)];
        public HashSet<Guid> Chosen() => [.. Takes.Select(choice => choice.ParagraphId)];
        public static JobChoices Read(string? json) => json is null ? None
            : JsonSerializer.Deserialize<JobChoices>(json, ProductionJson.Options) ?? throw new InvalidOperationException("Job sem escolha de tomadas válida.");
    }

    private static JobChoices ValidateChoices(EnqueueNarrationRequest input, Guid[] forced)
    {
        var (seeds, takes) = (input.Seeds ?? [], input.Takes ?? []);
        if (seeds.Count == 0 && takes.Count == 0) return JobChoices.None;
        // One answer per paragraph: a new take of it, with or without a seed, or one that exists.
        Guid[] seeded = [.. seeds.Select(choice => choice?.ParagraphId ?? Guid.Empty)];
        Guid[] chosen = [.. takes.Select(choice => choice?.ParagraphId ?? Guid.Empty)];
        if (seeded.Length + chosen.Length > 400 || seeded.Concat(chosen).Contains(Guid.Empty) || takes.Any(choice => choice.SegmentId == Guid.Empty)
            || seeded.Concat(chosen).Distinct().Count() != seeded.Length + chosen.Length || forced.Intersect(chosen).Any())
            throw BadRequest("invalid_narration_paragraph", "Escolha uma vez cada parágrafo: gerar de novo, com ou sem seed, ou usar uma tomada que já existe.");
        if (seeds.Any(choice => choice.Seed < 0))
            throw BadRequest("invalid_narration_seed", "Informe uma seed de 0 a 2147483647.");
        return new([.. seeds.OrderBy(choice => choice.ParagraphId)], [.. takes.OrderBy(choice => choice.ParagraphId)]);
    }

    /// <summary>The segments the job asked for, by paragraph. A take is only accepted for the same text said by the same voice.</summary>
    private static async Task<Dictionary<Guid, NarrationSegment>> FindTakesAsync(AppDbContext db, Guid id, JobChoices choices,
        IReadOnlyList<RenderingParagraph> paragraphs, NarrationRevision? current, CancellationToken ct)
    {
        if (choices.Takes.Count == 0) return [];
        var ids = choices.Takes.Select(choice => choice.SegmentId).ToHashSet();
        var found = await (from revision in db.Set<NarrationRevision>().AsNoTracking()
                           join segment in db.Set<NarrationSegment>().AsNoTracking() on revision.Id equals segment.NarrationRevisionId
                           where revision.ProductionProjectId == id && ids.Contains(segment.Id)
                           select segment).ToDictionaryAsync(segment => segment.Id, ct);
        var inputs = paragraphs.ToDictionary(row => row.Paragraph.Id, row => row.InputSha256);
        var inUse = current?.Segments.ToDictionary(segment => segment.ParagraphId, segment => segment.AudioSha256) ?? [];
        var takes = new Dictionary<Guid, NarrationSegment>();
        foreach (var choice in choices.Takes)
        {
            if (!found.TryGetValue(choice.SegmentId, out var segment))
                throw NotFound("narration_take_not_found", "Tomada não encontrada nesta produção.");
            if (segment.InputSha256 != inputs.GetValueOrDefault(choice.ParagraphId))
                throw BadRequest("narration_take_mismatch", "Esta tomada é de outro texto ou de outra voz e não serve para este parágrafo.");
            // A rejected take may come back when it is asked for by name: it was the better one after all. Its new segment has no
            // review, so a person decides again.
            if (inUse.GetValueOrDefault(choice.ParagraphId) == segment.AudioSha256)
                throw BadRequest("narration_take_current", "Esta já é a tomada em uso neste parágrafo.");
            takes[choice.ParagraphId] = segment;
        }
        return takes;
    }

    /// <summary>Every take of each paragraph of a revision, oldest first.</summary>
    public async Task<IReadOnlyList<NarrationParagraphTakes>> GetTakesAsync(Guid id, Guid revisionId, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var revision = await FindRevisionAsync(db, id, revisionId, ct);
        var inputs = revision.Segments.Select(segment => segment.InputSha256).ToHashSet(StringComparer.Ordinal);
        var rows = await (from owner in db.Set<NarrationRevision>().AsNoTracking()
                          join segment in db.Set<NarrationSegment>().AsNoTracking().Include(row => row.Review) on owner.Id equals segment.NarrationRevisionId
                          where owner.ProductionProjectId == id && inputs.Contains(segment.InputSha256)
                          orderby owner.Number, segment.Number
                          select new { Segment = segment, owner.Number, owner.ProfileId }).ToListAsync(ct);
        var profiles = (await db.Set<NarrationProfile>().AsNoTracking().Where(row => row.ProductionProjectId == id).ToListAsync(ct))
            .ToDictionary(row => row.Id, ReadProfile);
        var byInput = rows.ToLookup(row => row.Segment.InputSha256, StringComparer.Ordinal);
        return [.. revision.Segments.OrderBy(segment => segment.Number).Select(own => new NarrationParagraphTakes(own.ParagraphId, own.Number, own.Text,
            [.. byInput[own.InputSha256].GroupBy(row => row.Segment.AudioSha256, StringComparer.Ordinal).Select(group =>
            {
                var first = group.First();
                var segment = first.Segment;
                // The seed is saved since the takes exist; before that every new paragraph of a revision used the one of its number.
                var seed = segment.Seed ?? (segment.Reused ? null : NarrationEngines.TakeSeed(profiles[first.ProfileId], first.Number));
                // The last decision about this audio, whatever the revision where it was given.
                var review = group.Select(row => row.Segment.Review).LastOrDefault(item => item is not null);
                return new NarrationTake(segment.Id, segment.NarrationRevisionId, first.Number, seed, Duration(segment.Frames, segment.SampleRate),
                    segment.AudioSha256, segment.AudioSha256 == own.AudioSha256,
                    review is null ? null : new NarrationReview(review.Decision, review.Reason, review.ReviewedAt, review.InheritedFromSegmentId));
            })]))];
    }
}
