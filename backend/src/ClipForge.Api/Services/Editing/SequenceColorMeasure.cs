using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

public static partial class SequenceEndpoints
{
    /// <summary>A list may bring the unsaved grade of several segments.</summary>
    internal const int ProposalBytes = 1 << 20;

    /// <summary>Automatic colour (docs/index.html#cor-automatico): the routes measure and propose. Nothing is saved.</summary>
    private static void MapColorProposals(RouteGroupBuilder sequence)
    {
        var color = sequence.MapGroup("/revisions/{revisionId:guid}/color").WithMetadata(new RequestSizeLimitAttribute(ProposalBytes));
        color.MapPost("/auto", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, await reviews.ColorAutoAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorAutoRequest>(input), ct))));
        color.MapPost("/match", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, await reviews.ColorMatchAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorMatchRequest>(input), ct))));
        color.MapPost("/skin", (Guid projectId, Guid revisionId, JsonElement input, SequenceService service, SequenceReviewService reviews, CancellationToken ct) => RunAsync(async () =>
            new ColorProposalList(revisionId, [await reviews.ColorSkinAsync((await service.GetRevisionAsync(projectId, revisionId, ct)).Document, ColorProposals.Read<ColorSkinRequest>(input), ct)])));
    }
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>The frames of <see cref="SequenceRenderPlan.Sampling"/>, in one run. Whoever calls empties the folder.</summary>
    internal async Task<IReadOnlyDictionary<(long Frame, int Side), ColorPicture>> SampleAsync(SequenceRenderPlan plan, SequenceItem item, SequenceSegment segment,
        IReadOnlyCollection<(long Frame, int Side)> picks, bool log, bool old, string source, string work, CancellationToken ct)
    {
        await runner.RunAsync("ffmpeg", plan.Sampling(source, item, segment, picks, log, old), ct, work, TimeSpan.FromMinutes(3));
        var found = new Dictionary<(long, int), ColorPicture>();
        foreach (var (frame, side) in picks)
            found[(frame, side)] = ColorPicture.Read(await File.ReadAllBytesAsync(Path.Combine(work, SequenceRenderPlan.PictureName(side, $"{frame}")), ct));
        return found;
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>Some 25 segments of the usual measure.</summary>
    private readonly ColorPictures pictures = new(64L << 20);
    // One reading at a time, and not one request: a mark made on the screen passes between two segments of a long list.
    private readonly SemaphoreSlim sampleSlot = new(1, 1);

    /// <summary>The recording, asked about once for each request.</summary>
    private sealed record Recording(SequenceRenderPlan Plan, string Path, DateTime Written, long Bytes, SequenceColorSource Marks, bool Silent, IReadOnlyDictionary<Guid, EditDocument> Edits);

    /// <summary>A segment with a grade, ready to be measured.</summary>
    /// <param name="Old">It has brightness, contrast or saturation of before the grade, and they are what is seen.</param>
    private sealed record Shot(SequenceSegment Segment, IReadOnlyList<SequenceItem> Items, TimedFinish<VideoFinish>? Finish, GradeDocument Grade, bool Old, GradeContext Context)
    {
        internal long[] Frames { get; } = ColorProposals.Spread(Items, ShotMeasure.AdvisedFrames);

        /// <summary>The exact colours of a grade at a frame of the sequence; null when it changes none.</summary>
        internal GradePixel? At(GradeDocument grade, long frame) => Grading.Acts(grade) ? Grading.Compile(Grading.At(grade, frame - Segment.StartFrame + (Finish?.Offset ?? 0)), Context) : null;
    }

    /// <summary>Auto Color for one segment, several or all of them.</summary>
    internal async Task<IReadOnlyList<ColorProposal>> ColorAutoAsync(SequenceDocument document, ColorAutoRequest request, CancellationToken ct)
    {
        var asked = ColorProposals.Check(request.Segments, target => target.SegmentId, "segments");
        foreach (var target in asked)
        {
            ColorProposals.Check(target.Neutral, "neutral");
            ColorProposals.Check(target.Skin, "skin");
        }
        if (request.Segments is null) asked = [.. document.Segments.Select(segment => new ColorAutoTarget(segment.Id))];
        var ready = asked.Select(target => (Target: target, Grade: Given(document, target.SegmentId, target.Grade))).ToArray();
        foreach (var (target, _) in ready)
        {
            Inside(document, target.SegmentId, target.Neutral, "neutral");
            Inside(document, target.SegmentId, target.Skin, "skin");
        }
        var places = Placed(document, ready.Select(entry => (entry.Target.SegmentId, entry.Grade, entry.Target.LayerId ?? ColorProposals.AutoLayer, entry.Target.BeforeLayer)), last: false);
        var recording = await RecordingAsync(document, ct);
        var made = new List<ColorProposal>();
        foreach (var ((target, given), place) in ready.Zip(places))
            made.Add(await AnswerAsync(target.SegmentId, async () =>
            {
                var shot = await ShotAsync(document, target.SegmentId, given, ct);
                Changeable(shot);
                var conversion = Unconverted(recording, place.Prior(shot.Grade));
                if (conversion?.Hint is { Type: "hdr" }) return Waiting(shot, conversion);
                var seen = await SeenAsync(recording, shot, [target.Neutral, target.Skin], ct);
                var prior = place.Prior(shot.Grade);
                var proposal = AutoColor.Propose(Whole(shot, seen, prior, ct), Part(shot, seen, target.Neutral, prior, ct), Part(shot, seen, target.Skin, prior, ct));
                return Compose(recording, shot, seen, place, proposal, conversion, [("neutral", "neutral", target.Neutral), ("skin", "skin", target.Skin)], ct);
            }, ct));
        return made;
    }

    /// <summary>Color Match: each segment compared with one of the same sequence, both with the colour they already have.</summary>
    internal async Task<IReadOnlyList<ColorProposal>> ColorMatchAsync(SequenceDocument document, ColorMatchRequest request, CancellationToken ct)
    {
        var from = request.Reference ?? throw new ArgumentException("reference: diga qual trecho tem a cor certa.");
        if (from.Skin is not null) throw new ArgumentException("reference.skin só existe no pedido de pele. Aqui, marque a pele em regions, com subject same-person.");
        var asked = ColorProposals.Check(request.Segments, target => target.SegmentId, "segments");
        if (request.Segments is null) asked = [.. document.Segments.Where(segment => segment.Id != from.SegmentId).Select(segment => new ColorMatchTarget(segment.Id))];
        if (asked.Any(target => target.SegmentId == from.SegmentId)) throw new ArgumentException("O trecho de referência não pode ser igualado a ele mesmo.");
        if (asked.Length == 0) throw new ArgumentException("A sequência só tem o trecho de referência. Não há o que igualar.");
        var fromGrade = Given(document, from.SegmentId, from.Grade);
        var ready = asked.Select(target => (Target: target, Grade: Given(document, target.SegmentId, target.Grade))).ToArray();
        foreach (var (target, _) in ready)
        {
            ColorProposals.Check(target.Regions);
            foreach (var pair in target.Regions ?? [])
            {
                Inside(document, from.SegmentId, pair.Reference, $"regions, {pair.Name}, reference");
                Inside(document, target.SegmentId, pair.Shot, $"regions, {pair.Name}, shot");
            }
        }
        var places = Placed(document, ready.Select(entry => (entry.Target.SegmentId, entry.Grade, entry.Target.LayerId ?? ColorProposals.MatchLayer, entry.Target.BeforeLayer)), last: true);
        var recording = await RecordingAsync(document, ct);
        var wanted = await ShotAsync(document, from.SegmentId, fromGrade, ct);
        if (Unconverted(recording, wanted.Grade) is { Hint.Type: "hdr" } raw)
            return [.. asked.Select(target => new ColorProposal(target.SegmentId, ColorProposals.NeedsConversion, null, [], null, null, 0,
                ["O trecho de referência é uma gravação HDR sem conversão. Converta-o antes de comparar."], null, null, [], [], Conversion: raw))];
        // Everything of the reference at once: with several segments, one run of FFmpeg for it and not one for each.
        var theirs = await SeenAsync(recording, wanted, [.. ready.SelectMany(entry => entry.Target.Regions ?? []).Select(pair => pair.Reference)], ct);
        var reference = Whole(wanted, theirs, wanted.Grade, ct);
        var doubt = Unconverted(recording, wanted.Grade) is not null;

        var made = new List<ColorProposal>();
        foreach (var ((target, given), place) in ready.Zip(places))
            made.Add(await AnswerAsync(target.SegmentId, async () =>
            {
                var shot = await ShotAsync(document, target.SegmentId, given, ct);
                Changeable(shot);
                var prior = place.Prior(shot.Grade);
                var conversion = Unconverted(recording, prior);
                if (conversion?.Hint is { Type: "hdr" }) return Waiting(shot, conversion);
                var pairs = target.Regions ?? [];
                var seen = await SeenAsync(recording, shot, [.. pairs.Select(pair => pair.Shot)], ct);
                var measured = pairs.Select(pair => (Pair: pair, Reference: Part(wanted, theirs, pair.Reference, wanted.Grade, ct)!, Shot: Part(shot, seen, pair.Shot, prior, ct)!)).ToArray();
                var match = ColorMatch.Propose(reference, Whole(shot, seen, prior, ct),
                    [.. measured.Select(entry => new MatchRegion(entry.Pair.Name, entry.Reference, entry.Shot, ColorProposals.Subjects[entry.Pair.Subject]))]);
                var proposal = doubt && conversion is null ? match.Proposal with { Notes = [.. match.Proposal.Notes, "O trecho de referência parece Log e está sem conversão. Confira antes de aceitar."] } : match.Proposal;
                var answer = Compose(recording, shot, seen, place, proposal, conversion, [.. pairs.Select(pair => (pair.Name, pair.Subject, (ColorRegion?)pair.Shot))], ct, wanted.Grade);
                return answer with
                {
                    Status = match.Comparable ? answer.Status : ColorProposals.NotComparable,
                    Difference = match.Comparable || match.Before > 0 ? new(match.Before, match.After) : null,
                    Regions = [.. answer.Regions.Zip(measured, (region, entry) => region with
                    {
                        Reference = ColorLook.Of(entry.Reference).Rgb,
                        Difference = match.Regions.SingleOrDefault(result => result.Name == region.Name) is { } result ? new(result.Before, result.After) : null
                    })]
                };
            }, ct));
        return made;
    }

    /// <summary>Skin: the white of the shot, which can be used now, and the shift of the skin, which waits for a mask.</summary>
    internal async Task<ColorProposal> ColorSkinAsync(SequenceDocument document, ColorSkinRequest request, CancellationToken ct)
    {
        if (request.Skin is null) throw new ArgumentException("skin: marque a pele, de preferência na testa e nas bochechas.");
        ColorProposals.Check(request.Skin, "skin");
        ColorProposals.Check(request.Neutral, "neutral");
        ColorProposals.Check(request.Reference?.Skin, "reference.skin");
        if (request.Reference is { Skin: null }) throw new ArgumentException("reference.skin: marque a pele da mesma pessoa no trecho de referência.");
        var given = Given(document, request.SegmentId, request.Grade);
        var fromGrade = request.Reference is { } other ? Given(document, other.SegmentId, other.Grade) : null;
        Inside(document, request.SegmentId, request.Skin, "skin");
        Inside(document, request.SegmentId, request.Neutral, "neutral");
        if (request.Reference is { } marked) Inside(document, marked.SegmentId, marked.Skin, "reference.skin");
        var place = Placed(document, [(request.SegmentId, given, request.LayerId ?? ColorProposals.WhiteLayer, request.BeforeLayer)], last: false)[0];
        var skinLayer = request.SkinLayerId ?? ColorProposals.SkinLayer;
        if (skinLayer == place.Id) throw new ArgumentException("skinLayerId e layerId precisam ser diferentes.");
        var recording = await RecordingAsync(document, ct);
        return await AnswerAsync(request.SegmentId, async () =>
        {
            var shot = await ShotAsync(document, request.SegmentId, given, ct);
            Changeable(shot);
            var prior = place.Prior(shot.Grade);
            var conversion = Unconverted(recording, prior);
            if (conversion?.Hint is { Type: "hdr" }) return Waiting(shot, conversion);
            ShotMeasure? reference = null;
            GradeDocument? compared = null;
            if (request.Reference is { } from)
            {
                var wanted = await ShotAsync(document, from.SegmentId, fromGrade, ct);
                if (Unconverted(recording, wanted.Grade) is { Hint.Type: "hdr" } raw) return Waiting(shot, raw);
                compared = wanted.Grade;
                reference = Part(wanted, await SeenAsync(recording, wanted, [from.Skin], ct, whole: false), from.Skin, wanted.Grade, ct);
            }
            var seen = await SeenAsync(recording, shot, [request.Skin, request.Neutral], ct);
            var skin = SkinCorrection.Propose(Part(shot, seen, request.Skin, prior, ct)!, Whole(shot, seen, prior, ct), Part(shot, seen, request.Neutral, prior, ct), reference);
            var answer = Compose(recording, shot, seen, place, skin.White with { Notes = [.. skin.White.Notes, .. skin.Notes] }, conversion,
                [("skin", "skin", request.Skin), ("neutral", "neutral", request.Neutral)], ct, compared);
            return answer with { Skin = new(skin.Before, skin.After), Layers = [.. answer.Layers, .. Shift(skin, skinLayer, reference is not null)],
                Status = skin.HasShift ? ColorProposals.Proposed : answer.Status,
                Notes = skin.HasShift ? [.. answer.Notes, "O ajuste de pele precisa de uma máscara que o ClipForge ainda não aplica. Sem ela, a imagem inteira mudaria de cor. Ele vem à parte e não está no ajuste pronto."] : answer.Notes };
        }, ct);
    }

    /// <summary>The shift of the skin as a layer. This is where the mask enters: once a layer takes one (docs/melhorias-cor.md, stage 8), the layer leaves here with it, without
    /// <see cref="ColorProposedLayer.Needs"/>, and <see cref="Compose"/> puts it in the grade right after the white. Before that, it may not be used.</summary>
    private static ColorProposedLayer[] Shift(SkinProposal skin, string id, bool compared)
    {
        if (skin.ToLayer(id) is not { } layer) return [];
        // The limits of skin only say that something is off; the same person in another shot says where it should be.
        var confidence = compared ? .7 : .5;
        var controls = new List<ProposedControl>();
        if (skin.HueShift != 0) controls.Add(new("hueHue", skin.HueShift, FormattableString.Invariant($"Leva o matiz da pele de {skin.Before.Hue:F0}° para {skin.After.Hue:F0}°, contando o ajuste de branco."), confidence));
        if (skin.Saturation != 1) controls.Add(new("saturation", skin.Saturation, skin.Saturation > 1 ? "A pele está com pouca cor para o brilho que tem." : "A pele está com cor demais para o brilho que tem.", confidence));
        return [new(layer, controls, ColorProposals.Mask)];
    }

    /// <summary>One answer for a segment. What is wrong in it does not take the others away.</summary>
    private async Task<ColorProposal> AnswerAsync(Guid segmentId, Func<Task<ColorProposal>> make, CancellationToken ct)
    {
        try { return await make(); }
        catch (Exception error) when (error is ArgumentException or SequenceMediaException)
        {
            return new(segmentId, ColorProposals.Failed, error.Message, [], null, null, 0, [], null, null, [], []);
        }
    }

    private static ColorProposal Waiting(Shot shot, SequenceColorSource conversion) => new(shot.Segment.Id, ColorProposals.NeedsConversion, null, [], null, null, 0,
        [$"{conversion.Hint!.Reason} Falta converter para cor comum antes de medir. Converta o trecho e meça de novo."], null, null, [], [], Conversion: conversion);

    private ColorProposal Compose(Recording recording, Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, ColorPlace place, GradeProposal proposal, SequenceColorSource? conversion,
        IReadOnlyList<(string Name, string Subject, ColorRegion? Region)> marks, CancellationToken ct, GradeDocument? compared = null)
    {
        var layer = proposal.ToLayer(place.Id);
        var grade = layer is null ? null : place.With(shot.Grade, layer);
        var notes = new List<string>(proposal.Notes);
        var controls = proposal.Controls;
        if (conversion is not null)
        {
            // Not certain, so it is measured all the same: a recording of ten bits that says nothing may be ordinary.
            notes.Insert(0, $"{conversion.Hint!.Reason} Se for Log, falta converter antes de medir, e estes números não servem. Pergunte a quem gravou.");
            controls = [.. controls.Select(control => control with { Confidence = Math.Round(control.Confidence / 2, 2) })];
        }
        notes.AddRange(GradeNotices.Conversions(shot.Grade, recording.Marks.Source).Select(notice => notice.Message));
        if (layer is not null && shot.Grade.Layers.Skip(place.Replaces ? place.Index + 1 : place.Index).FirstOrDefault(next => next.Enabled) is { } later)
            notes.Add($"O ajuste entra antes da camada {later.Name ?? later.Id}. O antes e o depois já contam as camadas que vêm depois dele.");
        if (Unmeasured(recording.Plan.Document, shot.Grade, compared) is { } film) notes.Add(film);
        if (recording.Plan.Document.Assembly?.Grade is { } whole && Grading.Acts(whole)) notes.Add("A sequência inteira tem uma cor por cima da de cada trecho. Ela não entrou nesta medida.");
        if (layer is null && place.Replaces) notes.Add($"Sem a camada {shot.Grade.Layers[place.Index].Name ?? place.Id}, que já está no ajuste, não haveria nada a propor. Confira se ela ainda serve.");
        var after = grade ?? shot.Grade;
        var before = ColorLook.Of(Whole(shot, seen, shot.Grade, ct));
        return new(shot.Segment.Id, layer is null ? ColorProposals.Nothing : ColorProposals.Proposed, null, layer is null ? [] : [new(layer, controls, null)], grade,
            grade is null ? null : Accept(recording, shot, grade), controls.Count == 0 ? 0 : Math.Round(controls.Min(control => control.Confidence), 2), notes,
            before, grade is null ? before : ColorLook.Of(Whole(shot, seen, after, ct)),
            [.. marks.Where(mark => mark.Region is not null).Select(mark => new ColorRegionLook(mark.Name, mark.Subject, mark.Region!.Frame,
                ColorLook.Of(Part(shot, seen, mark.Region, shot.Grade, ct)!).Rgb, ColorLook.Of(Part(shot, seen, mark.Region, after, ct)!).Rgb))],
            shot.Frames, Conversion: conversion);
    }

    /// <summary>Halation and grain are drawn over the colours and no measure sees them. Null when none of the grades has one.</summary>
    private static string? Unmeasured(SequenceDocument document, params GradeDocument?[] grades)
    {
        // As in the video: the glow of the sequence comes on top of the one of the segment, and a grain of the segment, also switched off, takes the place of the other.
        var whole = document.Assembly?.Grade;
        return (grades.Append(whole).Any(GradeEffects.Halates), grades.OfType<GradeDocument>().Any(grade => GradeGrain.Acts(grade.Grain ?? whole?.Grain))) switch
        {
            (true, true) => "O halo e o grão de filme não entraram nesta medida, que olha só as cores. Eles continuam no vídeo.",
            (true, false) => "O halo não entrou nesta medida, que olha só as cores. Ele continua no vídeo.",
            (false, true) => "O grão de filme não entrou nesta medida, que olha só as cores. Ele continua no vídeo.",
            _ => null
        };
    }

    /// <summary>The operation that saves the grade. A finish replaces the whole of the one before, so everything that is there goes back with it, as the screen does.</summary>
    private static SetVideoFinish Accept(Recording recording, Shot shot, GradeDocument grade)
    {
        var settings = shot.Finish?.Settings ?? SequenceService.SegmentFraming(shot.Segment.EditRevisionId is Guid id ? recording.Edits[id] : null, recording.Plan.Document);
        // Only a grade that came with the request reaches here with them: it takes their place.
        var keys = settings.Keys?.Where(entry => !SequenceFinishing.Colors.Contains(entry.Key)).ToDictionary();
        return new(shot.Segment.Id, settings with { Grade = grade, Keys = keys is { Count: > 0 } ? keys : null }, PreserveClock: shot.Finish is not null);
    }

    private static void Changeable(Shot shot)
    {
        if (shot.Old) throw new ArgumentException("Este trecho usa os controles antigos de brilho, contraste e saturação, que não convivem com o ajuste de cor. Passe-os para o ajuste, ou envie em grade o ajuste que entra no lugar deles.");
    }

    /// <summary>What the recording asks for and the layers before the measure do not give; null when they give it or nothing points to it.</summary>
    private static SequenceColorSource? Unconverted(Recording recording, GradeDocument prior) => recording.Marks.Hint is not null && !SequenceGrades.Converts(prior) ? recording.Marks : null;

    private ShotMeasure Whole(Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, GradeDocument grade, CancellationToken ct) =>
        ShotMeasure.Of([.. shot.Frames.Select(frame => seen[(frame, ShotMeasure.AdvisedSide)].Through(shot.At(grade, frame), ct))], ct: ct);

    private static ShotMeasure? Part(Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, ColorRegion? region, GradeDocument grade, CancellationToken ct) => region is null ? null
        : ShotMeasure.Of([seen[(region.Frame, ColorProposals.RegionSide)].Through(shot.At(grade, region.Frame), ct).Within(new ShotRectangle(region.X, region.Y, region.Width, region.Height))], ct: ct);

    private static GradeDocument? Given(SequenceDocument document, Guid segmentId, JsonElement? grade)
    {
        if (document.Segments.All(segment => segment.Id != segmentId)) throw new KeyNotFoundException("Trecho não encontrado nesta versão.");
        return grade is { } sent ? SequenceColorPreview.Read(sent) : null;
    }

    private static void Inside(SequenceDocument document, Guid segmentId, ColorRegion? region, string name)
    {
        if (region is null) return;
        try { SequenceColorPreview.Find(document, segmentId, region.Frame); }
        catch (ArgumentException problem) { throw new ArgumentException($"{name}: {problem.Message}"); }
    }

    /// <summary>The place of each proposal, with the names tried before any video is read.</summary>
    private static ColorPlace[] Placed(SequenceDocument document, IEnumerable<(Guid Segment, GradeDocument? Grade, string Id, string? Before)> targets, bool last) => [.. targets.Select(target =>
    {
        var grade = target.Grade ?? Saved(document, target.Segment)?.Settings.Grade ?? Plain;
        var place = ColorPlace.Of(grade, target.Id, target.Before, last);
        Grading.Validate(Plain with { Layers = [new(target.Id, "adjust")] });
        return place;
    })];

    private static readonly GradeDocument Plain = new(Grading.Version, Grading.MathVersion, []);
    private static TimedFinish<VideoFinish>? Saved(SequenceDocument document, Guid segmentId) => document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segmentId)?.VideoFinish;

    private async Task<Shot> ShotAsync(SequenceDocument document, Guid segmentId, GradeDocument? given, CancellationToken ct)
    {
        var segment = document.Segments.Single(entry => entry.Id == segmentId);
        SequenceItem[] items = [.. document.Tracks.Where(track => track.Kind == "video" && track.Id != SequenceBroll.TrackId && track.Id != SequenceGraphics.TrackId)
            .SelectMany(track => track.Items).Where(item => item.SegmentId == segmentId && item.Source is not null).OrderBy(item => item.Start)];
        if (items.Length == 0) throw new ArgumentException("Este trecho não tem imagem da gravação.");
        var finish = Saved(document, segmentId);
        var old = given is null && SequenceFinishing.Colors.Any(name => finish?.Settings.Keys?.ContainsKey(name) == true);
        var grade = given ?? finish?.Settings.Grade ?? Plain;
        return new(segment, items, finish, grade, old, CubeLut.Context(SequenceGrades.Find(await LutsAsync([grade], ct))));
    }

    private async Task<Recording> RecordingAsync(SequenceDocument document, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var projectId = document.Source.ProjectId;
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException("Projeto não encontrado.");
        var marks = await ColorSourceAsync(projectId, ct);
        var edits = await ReadRenderEditsAsync(db, projectId, document.Segments.Select(item => item.EditRevisionId).OfType<Guid>().Distinct().ToArray(), ct);
        var file = new FileInfo(project.SourcePath);
        return new(new(document, new Dictionary<Guid, EditDocument>()) { Kept = Sources.KeptSource.Of(project)?.Ranges }, project.SourcePath, file.LastWriteTimeUtc, file.Length, marks,
            await IsSilentAsync(projectId, ct), edits.ToDictionary(row => row.Key, row => EditRevisionService.Parse(row.Value)));
    }

    /// <summary>The frames of a measure and the ones where something was marked. The ones that are not in memory come in one run of FFmpeg.</summary>
    private async Task<IReadOnlyDictionary<(long, int), ColorPicture>> SeenAsync(Recording recording, Shot shot, IReadOnlyList<ColorRegion?> marks, CancellationToken ct, bool whole = true)
    {
        var log = recording.Silent && SequenceGrades.FromLog(shot.Grade);
        var found = new Dictionary<(long, int), ColorPicture>();
        var missing = new List<((long Frame, int Side) Pick, SequenceItem Item, ColorPictureKey Key)>();
        foreach (var pick in (whole ? shot.Frames.Select(frame => (Frame: frame, Side: ShotMeasure.AdvisedSide)) : [])
            .Concat(marks.OfType<ColorRegion>().Select(mark => (mark.Frame, Side: ColorProposals.RegionSide))).Distinct())
        {
            var item = shot.Items.First(item => item.Start <= pick.Frame && pick.Frame < item.End);
            var local = pick.Frame - shot.Segment.StartFrame;
            var key = new ColorPictureKey(recording.Path, recording.Written, recording.Bytes, item.Source!, item.Start - shot.Segment.StartFrame, local, pick.Side, log, recording.Plan.Shape,
                shot.Old ? recording.Plan.ToneAt(shot.Segment, local, local + 1) : "");
            if (pictures.Find(key) is { } kept) found.Add(pick, kept); else missing.Add((pick, item, key));
        }
        // A segment is one item of the recording; one that was divided would take a run for each part.
        foreach (var part in missing.GroupBy(entry => entry.Item))
        {
            var read = await SampleAsync(recording, shot, part.Key, [.. part.Select(entry => entry.Pick with { Frame = entry.Pick.Frame - shot.Segment.StartFrame })], log, ct);
            foreach (var (pick, _, key) in part)
            {
                var picture = read[(pick.Frame - shot.Segment.StartFrame, pick.Side)];
                found.Add(pick, picture);
                pictures.Keep(key, picture);
            }
        }
        return found;
    }

    private async Task<IReadOnlyDictionary<(long Frame, int Side), ColorPicture>> SampleAsync(Recording recording, Shot shot, SequenceItem item, IReadOnlyCollection<(long, int)> picks, bool log, CancellationToken ct)
    {
        await sampleSlot.WaitAsync(ct);
        var work = Directory.CreateTempSubdirectory("clipforge-color-").FullName;
        try
        {
            var read = await renderer.SampleAsync(recording.Plan, item, shot.Segment, picks, log, shot.Old, recording.Path, work, ct);
            var now = new FileInfo(recording.Path);
            if (now.LastWriteTimeUtc != recording.Written || now.Length != recording.Bytes) throw new SequenceMediaException("A gravação mudou durante a medida. Peça de novo.");
            return read;
        }
        catch (Exception error) when (!ct.IsCancellationRequested && error is IOException or UnauthorizedAccessException or ProcessFailedException or InvalidDataException or OperationCanceledException)
        {
            logger.LogWarning(error, "Falha ao ler quadros para medir a cor do projeto {ProjectId}.", recording.Plan.Document.Source.ProjectId);
            throw new SequenceMediaException("Não foi possível ler os quadros deste trecho para medir a cor.");
        }
        finally
        {
            sampleSlot.Release();
            RemoveScratch(work);
        }
    }
}
