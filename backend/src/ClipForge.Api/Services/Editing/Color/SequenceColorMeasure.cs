using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>Automatic colour (docs/index.html#cor-automatico): measures frames of the recording and proposes layers. Nothing is saved.</summary>
public sealed class SequenceColorMeasure(IDbContextFactory<AppDbContext> factory, ColorLuts luts, SequenceReviewRenderer renderer, ILogger<SequenceColorMeasure> logger, SequenceColorService colors)
{
    private readonly ColorFrames colorFrames = new(renderer);
    /// <summary>Some 25 segments of the usual measure.</summary>
    private readonly ColorPictures pictures = new(64L << 20);
    // One reading at a time, and not one request: a mark made on the screen passes between two segments of a long list.
    private readonly SemaphoreSlim sampleSlot = new(1, 1);

    /// <summary>The recording, asked about once for each request.</summary>
    private sealed record Recording(SequenceRenderPlan Plan, string Path, DateTime Written, long Bytes, SequenceColorSource Marks, bool Silent, IReadOnlyDictionary<Guid, EditDocument> Edits);

    /// <summary>A segment with a grade, ready to be measured.</summary>
    /// <param name="Old">It has brightness, contrast or saturation of before the grade, and they are what is seen.</param>
    /// <param name="Over">The colour of the whole sequence, only in a reference of another project. Between shots of one sequence it is over both.</param>
    private sealed record Shot(SequenceSegment Segment, IReadOnlyList<SequenceItem> Items, TimedFinish<VideoFinish>? Finish, GradeDocument Grade, bool Old, GradeContext Context, GradeDocument? Over = null)
    {
        internal long[] Frames { get; } = ColorProposals.Spread(Items, ShotMeasure.AdvisedFrames);

        /// <summary>A frame of the sequence with the exact colours of a grade. The windows of a mask are where they are in the video. A person was not cut out for this and counts
        /// as the whole picture, and a range is neither cleaned nor softened: <see cref="Unmasked"/> says so.</summary>
        internal ShotFrame Through(ColorPicture picture, GradeDocument grade, long frame, CancellationToken ct)
        {
            var own = Own(picture, grade, frame);
            if (Over is null) return picture.ThroughAt(own, ct);
            // Its keys count the frames of the sequence, and the tables of the video cut from 0 to 1 between the two colours.
            var whole = Grading.Compile(Grading.At(Over, frame), Context);
            return picture.ThroughAt((colour, x, y) => whole(own is null ? colour : Cut(own(colour, x, y))), ct);

            static Rgb Cut(Rgb colour) => new(Math.Clamp(colour.R, 0, 1), Math.Clamp(colour.G, 0, 1), Math.Clamp(colour.B, 0, 1));
        }

        private Func<Rgb, double, double, Rgb>? Own(ColorPicture picture, GradeDocument grade, long frame)
        {
            if (!Grading.Acts(grade)) return null;
            var now = Grading.At(grade, frame - Segment.StartFrame + (Finish?.Offset ?? 0));
            if (GradeSteps.HasPlaces(now)) return GradeSteps.CompileAt(now, part => part.Type == GradeMasks.Person ? (_, _) => 1 : MaskWindows.Shape(part, picture.Width, picture.Height), Context);
            var pixel = Grading.Compile(now, Context);
            return (colour, _, _) => pixel(colour);
        }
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

    /// <summary>Color Match: each segment compared with one of the same sequence, or of another project, both with the colour they already have.</summary>
    internal async Task<IReadOnlyList<ColorProposal>> ColorMatchAsync(SequenceDocument document, ColorMatchRequest request, CancellationToken ct)
    {
        var from = request.Reference ?? throw EditRefusal.Field("reference", "Diga qual trecho tem a cor certa.");
        if (from.Skin is not null) throw new ArgumentException("reference.skin só existe no pedido de pele. Aqui, marque a pele em regions, com subject same-person.");
        var asked = ColorProposals.Check(request.Segments, target => target.SegmentId, "segments");
        var elsewhere = await ElsewhereAsync(document, from, ct);
        if (request.Segments is null) asked = [.. document.Segments.Where(segment => elsewhere is not null || segment.Id != from.SegmentId).Select(segment => new ColorMatchTarget(segment.Id))];
        if (elsewhere is null && asked.Any(target => target.SegmentId == from.SegmentId)) throw new ArgumentException("O trecho de referência não pode ser igualado a ele mesmo.");
        if (asked.Length == 0) throw new ArgumentException("A sequência só tem o trecho de referência. Não há o que igualar.");
        var fromGrade = Given(elsewhere ?? document, from.SegmentId, from.Grade);
        var ready = asked.Select(target => (Target: target, Grade: Given(document, target.SegmentId, target.Grade))).ToArray();
        foreach (var (target, _) in ready)
        {
            ColorProposals.Check(target.Regions);
            foreach (var pair in target.Regions ?? [])
            {
                Inside(elsewhere ?? document, from.SegmentId, pair.Reference, $"regions, {pair.Name}, reference");
                Inside(document, target.SegmentId, pair.Shot, $"regions, {pair.Name}, shot");
            }
        }
        var places = Placed(document, ready.Select(entry => (entry.Target.SegmentId, entry.Grade, entry.Target.LayerId ?? ColorProposals.MatchLayer, entry.Target.BeforeLayer)), last: true);
        var recording = await RecordingAsync(document, ct);
        var away = elsewhere is null ? null : await WantedAsync(document, elsewhere, from, fromGrade, ct);
        var wanted = away?.Shot ?? await ShotAsync(document, from.SegmentId, fromGrade, ct);
        if (away is null && Unconverted(recording, wanted.Grade) is { Hint.Type: "hdr" } raw)
            return [.. asked.Select(target => new ColorProposal(target.SegmentId, ColorProposals.NeedsConversion, null, [], null, null, 0,
                ["O trecho de referência é uma gravação HDR sem conversão. Converta-o antes de comparar."], null, null, [], [], Conversion: raw))];
        // Everything of the reference at once: with several segments, one run of FFmpeg for it and not one for each.
        var theirs = await SeenAsync(away?.Recording ?? recording, wanted, [.. ready.SelectMany(entry => entry.Target.Regions ?? []).Select(pair => pair.Reference)], ct);
        var reference = Whole(wanted, theirs, wanted.Grade, ct);
        var doubt = away is null && Unconverted(recording, wanted.Grade) is not null;
        var compared = away?.Compared ?? new(wanted.Grade, document.Assembly?.Grade, []);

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
                var (first, own) = (Seen(wanted, theirs, wanted.Grade, ct), Seen(shot, seen, prior, ct));
                var measured = pairs.Select(pair => (Pair: pair, Reference: Part(wanted, theirs, pair.Reference, wanted.Grade, ct)!, Shot: Part(shot, seen, pair.Shot, prior, ct)!)).ToArray();
                var match = ColorMatch.Propose(reference, Whole(shot, seen, prior, ct),
                    [.. measured.Select(entry => new MatchRegion(entry.Pair.Name, entry.Reference, entry.Shot, ColorProposals.Subjects[entry.Pair.Subject]))]);
                // Skin of two people never enters the comparison, so what happens in its mark does not matter.
                var moving = measured.Where(entry => ColorProposals.Subjects[entry.Pair.Subject] != MatchSubject.DifferentPeople).Select(entry => ProposalWarnings.Moving(entry.Pair.Name,
                    ProposalWarnings.Change(first, Area(entry.Pair.Reference), entry.Reference, ct), ProposalWarnings.Change(own, Area(entry.Pair.Shot), entry.Shot, ct))).OfType<string>();
                var proposal = match.Proposal with { Notes = [.. match.Proposal.Notes, .. moving, .. doubt && conversion is null ? ["O trecho de referência parece Log e está sem conversão. Confira antes de aceitar."] : Array.Empty<string>()] };
                var answer = Compose(recording, shot, seen, place, proposal, conversion, [.. pairs.Select(pair => (pair.Name, pair.Subject, (ColorRegion?)pair.Shot))], ct, compared, wanted: reference);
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

    /// <summary>Skin: the white of the shot and, right after it, the shift of the skin inside its mask.</summary>
    internal async Task<ColorProposal> ColorSkinAsync(SequenceDocument document, ColorSkinRequest request, CancellationToken ct)
    {
        if (request.Skin is null) throw EditRefusal.Field("skin", "Marque a pele, de preferência na testa e nas bochechas.");
        ColorProposals.Check(request.Skin, "skin");
        ColorProposals.Check(request.Neutral, "neutral");
        ColorProposals.Check(request.Reference?.Skin, "reference.skin");
        if (request.Reference is { Skin: null }) throw EditRefusal.Field("reference.skin", "Marque a pele da mesma pessoa no trecho de referência.");
        var given = Given(document, request.SegmentId, request.Grade);
        var elsewhere = request.Reference is { } named ? await ElsewhereAsync(document, named, ct) : null;
        var fromGrade = request.Reference is { } other ? Given(elsewhere ?? document, other.SegmentId, other.Grade) : null;
        Inside(document, request.SegmentId, request.Skin, "skin");
        Inside(document, request.SegmentId, request.Neutral, "neutral");
        if (request.Reference is { } marked) Inside(elsewhere ?? document, marked.SegmentId, marked.Skin, "reference.skin");
        var skinLayer = request.SkinLayerId ?? ColorProposals.SkinLayer;
        var masked = new SkinMaskRequest(new(.6, .1, 50), request.Person ?? request.Face is null, request.Face);
        // Refused before any video is read. The colours come after the measure.
        masked.Mask();
        // The skin is measured without the shift of the last time, wherever it is, and gets a new one.
        var bare = given ?? Saved(document, request.SegmentId)?.Settings.Grade ?? Plain;
        if (bare.Layers.FirstOrDefault(layer => layer.Id == skinLayer) is { } old)
        {
            if (old.Type != "adjust") throw new ArgumentException($"A camada {skinLayer} é do tipo {old.Type}, e a proposta é uma camada adjust. Use outro skinLayerId.");
            bare = bare with { Layers = [.. bare.Layers.Where(layer => layer != old)] };
        }
        var place = Placed(document, [(request.SegmentId, bare, request.LayerId ?? ColorProposals.WhiteLayer, request.BeforeLayer)], last: false)[0];
        if (skinLayer == place.Id) throw new ArgumentException("skinLayerId e layerId precisam ser diferentes.");
        var recording = await RecordingAsync(document, ct);
        var away = elsewhere is null ? null : await WantedAsync(document, elsewhere, request.Reference!, fromGrade, ct);
        return await AnswerAsync(request.SegmentId, async () =>
        {
            var shot = await ShotAsync(document, request.SegmentId, given, ct);
            Changeable(shot);
            var prior = place.Prior(bare);
            var conversion = Unconverted(recording, prior);
            if (conversion?.Hint is { Type: "hdr" }) return Waiting(shot, conversion);
            ShotMeasure? reference = null;
            Compared? compared = null;
            if (request.Reference is { } from)
            {
                var wanted = away?.Shot ?? await ShotAsync(document, from.SegmentId, fromGrade, ct);
                if (away is null && Unconverted(recording, wanted.Grade) is { Hint.Type: "hdr" } raw) return Waiting(shot, raw);
                compared = away?.Compared ?? new(wanted.Grade, document.Assembly?.Grade, []);
                reference = Part(wanted, await SeenAsync(away?.Recording ?? recording, wanted, [from.Skin], ct, whole: false), from.Skin, wanted.Grade, ct);
            }
            var seen = await SeenAsync(recording, shot, [request.Skin, request.Neutral], ct);
            var skin = SkinCorrection.Propose(Part(shot, seen, request.Skin, prior, ct)!, Whole(shot, seen, prior, ct), Part(shot, seen, request.Neutral, prior, ct), reference);
            var answer = Compose(recording, shot, seen, place, skin.White with { Notes = [.. skin.White.Notes, .. skin.Notes] }, conversion,
                [("skin", "skin", request.Skin), ("neutral", "neutral", request.Neutral)], ct, compared,
                bare, skinLayer, Shift(skin, skinLayer, masked, reference is not null, bare.MathVersion));
            return answer with { Skin = new(skin.Before, skin.After), Notes = skin.HasShift ? [.. answer.Notes, .. About(masked)] : answer.Notes };
        }, ct);

        static IEnumerable<string> About(SkinMaskRequest mask)
        {
            if (mask.Person)
                yield return "O ajuste de pele muda só as cores da pele, dentro do recorte da pessoa. Recorte a pessoa antes de ver a imagem, e confira a máscara: cabelo e roupa de cor parecida " +
                    "podem entrar junto. A medida do depois não separa a pessoa do fundo.";
            if (mask.Face is not null) yield return "O ajuste de pele vale dentro da janela do rosto. Braços e mãos ficam de fora.";
        }
    }

    /// <summary>The shift of the skin as a layer with its mask, which looks for the skin as the white leaves it. Null when the skin is fine.</summary>
    /// <param name="mathVersion">The formulas of the document. The shift is born now, so it takes the ones of today also to an old grade, like a turn the person makes.</param>
    private static ColorProposedLayer? Shift(SkinProposal skin, string id, SkinMaskRequest mask, bool compared, int mathVersion)
    {
        if (!skin.HasShift) return null;
        var layer = skin.ToLayer(id, (mask with { Skin = skin.Corrected }).Mask())!;
        if (skin.HueShift != 0 && mathVersion != Grading.MathVersion) layer = layer with { MathVersion = Grading.MathVersion };
        // The limits of skin only say that something is off; the same person in another shot says where it should be.
        var confidence = compared ? .7 : .5;
        var controls = new List<ProposedControl>();
        if (skin.HueShift != 0) controls.Add(new("hueHue", skin.HueShift, FormattableString.Invariant($"Leva o matiz da pele de {skin.Before.Hue:F0}° para {skin.After.Hue:F0}°, contando o ajuste de branco."), confidence));
        if (skin.Saturation != 1) controls.Add(new("saturation", skin.Saturation, skin.Saturation > 1 ? "A pele está com pouca cor para o brilho que tem." : "A pele está com cor demais para o brilho que tem.", confidence));
        return new(layer, controls);
    }

    /// <summary>One answer for a segment. What is wrong in it does not take the others away.</summary>
    private async Task<ColorProposal> AnswerAsync(Guid segmentId, Func<Task<ColorProposal>> make, CancellationToken ct)
    {
        try { return await make(); }
        catch (Exception error) when (error is ArgumentException or SequenceMediaException)
        {
            return new(segmentId, ColorProposals.Failed, error.Message, [], null, null, 0, [], null, null, [], [], Refusal: EditRefusal.Find(error));
        }
    }

    private static ColorProposal Waiting(Shot shot, SequenceColorSource conversion) => new(shot.Segment.Id, ColorProposals.NeedsConversion, null, [], null, null, 0,
        [$"{conversion.Hint!.Reason} Falta converter para cor comum antes de medir. Converta o trecho e meça de novo."], null, null, [], [], Conversion: conversion);

    private ColorProposal Compose(Recording recording, Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, ColorPlace place, GradeProposal proposal, SequenceColorSource? conversion,
        IReadOnlyList<(string Name, string Subject, ColorRegion? Region)> marks, CancellationToken ct, Compared? compared = null,
        GradeDocument? bare = null, string? skinLayer = null, ColorProposedLayer? skin = null, ShotMeasure? wanted = null)
    {
        // What the proposal enters. It differs from the grade of the shot when the skin was measured without its old shift.
        var open = bare ?? shot.Grade;
        var white = proposal.ToLayer(place.Id);
        ColorProposedLayer[] layers = [.. new[] { white is null ? null : new(white, proposal.Controls), skin }.OfType<ColorProposedLayer>()];
        var grade = layers.Length == 0 ? null : place.With(open, [.. layers.Select(entry => entry.Layer)]);
        var notes = new List<string>(proposal.Notes);
        if (layers.Length > 0)
        {
            // Without the layers that come later, and without the last proposal in this place: what cuts the colour has to be this one.
            var prior = place.Prior(open);
            if (ProposalWarnings.Cut(Whole(shot, seen, prior, ct), Whole(shot, seen, prior with { Layers = [.. prior.Layers, .. layers.Select(entry => entry.Layer)] }, ct), wanted) is { } cut) notes.Add(cut);
        }
        if (conversion is not null)
        {
            // Not certain, so it is measured all the same: a recording of ten bits that says nothing may be ordinary.
            notes.Insert(0, $"{conversion.Hint!.Reason} Se for Log, falta converter antes de medir, e estes números não servem. Pergunte a quem gravou.");
        }
        // Nobody knows where the person is, so a layer that changes only them was measured in the wrong places.
        if (conversion is not null || GradeMasks.NeedsPerson(place.Prior(open)) || GradeMasks.NeedsPerson(compared?.Grade))
            layers = [.. layers.Select(entry => entry with { Controls = [.. entry.Controls.Select(control => control with { Confidence = Math.Round(control.Confidence / 2, 2) })] })];
        notes.AddRange(compared?.Notes ?? []);
        notes.AddRange(GradeNotices.Conversions(shot.Grade, recording.Marks.Source).Select(notice => notice.Message));
        if (grade is not null && open.Layers.Skip(place.Replaces ? place.Index + 1 : place.Index).FirstOrDefault(next => next.Enabled) is { } later)
            notes.Add($"O ajuste entra antes da camada {later.Name ?? later.Id}. O antes e o depois já contam as camadas que vêm depois dele.");
        if (Unmeasured((shot.Grade, recording.Plan.Document.Assembly?.Grade), (compared?.Grade, compared?.Whole)) is { } film) notes.Add(film);
        notes.AddRange(Unmasked(open, compared?.Grade));
        if (recording.Plan.Document.Assembly?.Grade is { } whole && Grading.Acts(whole)) notes.Add("A sequência inteira tem uma cor por cima da de cada trecho. Ela não entrou nesta medida.");
        string[] left = [.. new[] { white is null && place.Replaces ? place.Id : null, skin is null && open.Layers.Count < shot.Grade.Layers.Count ? skinLayer : null }.OfType<string>()];
        string Named(string id) => shot.Grade.Layers.FirstOrDefault(entry => entry.Id == id)?.Name ?? id;
        foreach (var id in left)
            notes.Add(grade is null ? $"Sem a camada {Named(id)}, que já está no ajuste, não haveria nada a propor. Confira se ela ainda serve." : $"A camada {Named(id)}, que estava no ajuste, saiu dele: medindo sem ela, não há o que corrigir ali.");
        var after = grade ?? shot.Grade;
        var before = ColorLook.Of(Whole(shot, seen, shot.Grade, ct));
        return new(shot.Segment.Id, grade is null ? ColorProposals.Nothing : ColorProposals.Proposed, null, layers, grade,
            grade is null ? null : Accept(recording, shot, grade), layers.Length == 0 ? 0 : Math.Round(layers.SelectMany(entry => entry.Controls).Min(control => control.Confidence), 2), notes,
            before, grade is null ? before : ColorLook.Of(Whole(shot, seen, after, ct)),
            [.. marks.Where(mark => mark.Region is not null).Select(mark => new ColorRegionLook(mark.Name, mark.Subject, mark.Region!.Frame,
                ColorLook.Of(Part(shot, seen, mark.Region, shot.Grade, ct)!).Rgb, ColorLook.Of(Part(shot, seen, mark.Region, after, ct)!).Rgb))],
            shot.Frames, Conversion: conversion);
    }

    /// <summary>Halation and grain are drawn over the colours and no measure sees them. Null when none of the grades has one.</summary>
    /// <param name="shots">The grade of a segment and the one of the sequence it is in.</param>
    private static string? Unmeasured(params (GradeDocument? Grade, GradeDocument? Whole)[] shots)
    {
        // As in the video: the glow of the sequence comes on top of the one of the segment, and a grain of the segment, also switched off, takes the place of the other.
        return (shots.Any(shot => GradeEffects.Halates(shot.Grade) || GradeEffects.Halates(shot.Whole)), shots.Any(shot => shot.Grade is { } grade && GradeGrain.Acts(grade.Grain ?? shot.Whole?.Grain))) switch
        {
            (true, true) => "O halo e o grão de filme não entraram nesta medida, que olha só as cores. Eles continuam no vídeo.",
            (true, false) => "O halo não entrou nesta medida, que olha só as cores. Ele continua no vídeo.",
            (false, true) => "O grão de filme não entrou nesta medida, que olha só as cores. Ele continua no vídeo.",
            _ => null
        };
    }

    /// <summary>What a measure does not see in the masks of the grades it goes through.</summary>
    private static IEnumerable<string> Unmasked(params GradeDocument?[] grades)
    {
        var parts = grades.OfType<GradeDocument>().SelectMany(grade => GradeSteps.Placed(grade)).Select(layer => (Name: layer.Name ?? layer.Id, Mask: layer.Mask!)).ToArray();
        if (Named(GradeMasks.UsesPerson) is { } person)
            yield return $"A medida não separa a pessoa do fundo. Com a máscara de pessoa ({person}), ela contou como se a pessoa ocupasse a imagem inteira. Confira no quadro.";
        if (Named(mask => mask.Parts.Any(part => part.Type == GradeMasks.Range && part.Strength != 0 && (GradeMasks.Number(part, "clean") > 0 || GradeMasks.Number(part, "blur") > 0))) is { } range)
            yield return $"A medida não conta a limpeza nem a borda macia da faixa de cor ({range}). No vídeo, o contorno da máscara muda um pouco.";

        string? Named(Func<GradeMask, bool> asks) => string.Join(", ", parts.Where(part => asks(part.Mask)).Select(part => part.Name).Distinct()) is { Length: > 0 } names ? names : null;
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
        if (shot.Old) throw EditRefusal.Of(EditRefusal.OldControls, "Este trecho usa os controles antigos de brilho, contraste e saturação, que não convivem com o ajuste de cor. Passe-os para o ajuste, ou envie em grade o ajuste que entra no lugar deles.");
    }

    /// <summary>What the recording asks for and the layers before the measure do not give; null when they give it or nothing points to it.</summary>
    private static SequenceColorSource? Unconverted(Recording recording, GradeDocument prior) => recording.Marks.Hint is not null && !SequenceGrades.Converts(prior) ? recording.Marks : null;

    private ShotMeasure Whole(Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, GradeDocument grade, CancellationToken ct) =>
        ShotMeasure.Of(Seen(shot, seen, grade, ct), ct: ct);

    private static ShotFrame[] Seen(Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, GradeDocument grade, CancellationToken ct) =>
        [.. shot.Frames.Select(frame => shot.Through(seen[(frame, ShotMeasure.AdvisedSide)], grade, frame, ct))];

    private static ShotRectangle Area(ColorRegion region) => new(region.X, region.Y, region.Width, region.Height);

    private static ShotMeasure? Part(Shot shot, IReadOnlyDictionary<(long, int), ColorPicture> seen, ColorRegion? region, GradeDocument grade, CancellationToken ct) => region is null ? null
        : ShotMeasure.Of([shot.Through(seen[(region.Frame, ColorProposals.RegionSide)], grade, region.Frame, ct).Within(Area(region))], ct: ct);

    private static GradeDocument? Given(SequenceDocument document, Guid segmentId, JsonElement? grade)
    {
        if (document.Segments.All(segment => segment.Id != segmentId)) throw new KeyNotFoundException("Trecho não encontrado nesta versão.");
        return grade is { } sent ? SequenceColorPreview.Read(sent) : null;
    }

    private static void Inside(SequenceDocument document, Guid segmentId, ColorRegion? region, string name)
    {
        if (region is null) return;
        try { SequenceColorPreview.Find(document, segmentId, region.Frame); }
        catch (ArgumentException problem) { throw EditRefusal.Carry(new ArgumentException($"{name}: {problem.Message}", problem), problem); }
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
        return new(segment, items, finish, grade, old, CubeLut.Context(SequenceGrades.Find(await ColorLuts.OpenAsync(luts, [grade], ct))));
    }

    private async Task<Recording> RecordingAsync(SequenceDocument document, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var projectId = document.Source.ProjectId;
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException("Projeto não encontrado.");
        var marks = await colors.ColorSourceAsync(projectId, ct);
        var edits = await SequenceReviewService.ReadRenderEditsAsync(db, projectId, document.Segments.Select(item => item.EditRevisionId).OfType<Guid>().Distinct().ToArray(), ct);
        var file = new FileInfo(project.SourcePath);
        return new(new(document, new Dictionary<Guid, EditDocument>()) { Kept = Sources.KeptSource.Of(project)?.Ranges }, project.SourcePath, file.LastWriteTimeUtc, file.Length, marks,
            await colors.IsSilentAsync(projectId, ct), edits.ToDictionary(row => row.Key, row => EditRevisionService.Parse(row.Value)));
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
            var read = await colorFrames.SampleAsync(recording.Plan, item, shot.Segment, picks, log, shot.Old, recording.Path, work, ct);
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
            SequenceReviewService.RemoveScratch(work, logger);
        }
    }

    // The shot of reference of another project: one project has one recording, so two cameras are two projects (docs/index.html#cor-outro-projeto).
    // That project is only read, and by a fixed version, so what was measured does not change under the proposal.

    /// <summary>What was compared with, for the warnings of the answer.</summary>
    /// <param name="Whole">The colour of the whole sequence it belongs to.</param>
    private sealed record Compared(GradeDocument Grade, GradeDocument? Whole, IReadOnlyList<string> Notes);

    /// <summary>The shot with the right colour, and the recording it was filmed in.</summary>
    private sealed record Wanted(Recording Recording, Shot Shot, Compared Compared);

    /// <summary>The version of the other project, or null when the reference is of this one.</summary>
    /// <exception cref="KeyNotFoundException">The project, the version or the segment does not exist.</exception>
    private async Task<SequenceDocument?> ElsewhereAsync(SequenceDocument document, ColorReference from, CancellationToken ct)
    {
        if (from is { ProjectId: null, RevisionId: null })
            return from.NotLog is null ? null : throw new ArgumentException("reference: notLog só vale para um trecho de outro projeto, com projectId e revisionId.");
        if (from is not { ProjectId: { } projectId, RevisionId: { } revisionId })
            throw new ArgumentException("reference: para usar um trecho de outro projeto, envie projectId e revisionId juntos.");
        if (projectId == document.Source.ProjectId)
            throw new ArgumentException("reference: projectId é o deste mesmo projeto. Para usar um trecho desta versão, tire projectId e revisionId.");
        await using var db = await factory.CreateDbContextAsync(ct);
        if (!await db.Projects.AnyAsync(row => row.Id == projectId, ct)) throw new KeyNotFoundException("O projeto da referência não foi encontrado.");
        SequenceDocument other;
        try { other = SequenceService.ToRevision(await SequenceService.FindRevisionAsync(db, projectId, revisionId, ct)).Document; }
        catch (KeyNotFoundException) { throw new KeyNotFoundException("A versão da sequência não foi encontrada no projeto da referência."); }
        return other.Segments.Any(segment => segment.Id == from.SegmentId) ? other : throw new KeyNotFoundException("O trecho de referência não foi encontrado nessa versão do projeto dele.");
    }

    /// <summary>The shot of another project as its own finished video shows it: its conversion, the marks of its file and the colour of its whole sequence.</summary>
    /// <param name="document">The sequence that will change.</param>
    /// <exception cref="ArgumentException">The recording is HDR or Log and nothing converts it: its numbers would be of another scale.</exception>
    private async Task<Wanted> WantedAsync(SequenceDocument document, SequenceDocument other, ColorReference from, GradeDocument? given, CancellationToken ct)
    {
        try
        {
            var recording = await RecordingAsync(other, ct);
            var shot = await ShotAsync(other, from.SegmentId, given, ct);
            var raw = Unconverted(recording, shot.Grade)?.Hint;
            // A curve that the file declares is certain. From the camera and the ten bits alone it is a guess, and an ordinary recording needs a way in.
            var guess = raw is { Type: "log" } && !string.Equals(recording.Marks.Source.Transfer, "vlog", StringComparison.OrdinalIgnoreCase);
            if (raw is not null && !(guess && from.NotLog == true))
                throw EditRefusal.Of(EditRefusal.ReferenceUnconverted, $"{raw.Reason} Falta converter para cor comum. Abra a cor desse trecho no projeto dele, converta, grave e escolha a versão nova." +
                    (guess ? " Se quem gravou garante que não é Log, confirme isso com notLog." : ""), ("reason", raw.Reason), ("guess", guess));
            var whole = other.Assembly?.Grade;
            var notes = new List<string>();
            if (whole is not null && Grading.Acts(whole))
            {
                // The same colour over both videos comes on its own over the proposal too, and counted here it would come twice.
                if (document.Assembly?.Grade is { } mine && Grading.Write(mine) == Grading.Write(whole)) notes.Add("As duas sequências têm a mesma cor por cima. Ela ficou fora da conta dos dois lados.");
                else
                {
                    shot = shot with { Over = whole, Context = CubeLut.Context(SequenceGrades.Find(await ColorLuts.OpenAsync(luts, [shot.Grade, whole], ct))) };
                    notes.Add("O trecho de referência entrou com a cor da sequência inteira do projeto dele.");
                }
            }
            return new(recording, shot, new(shot.Grade, whole, notes));
        }
        catch (ArgumentException error) { throw EditRefusal.Carry(new ArgumentException(OfReference(error), error), error, away: true); }
        catch (SequenceMediaException error) { throw EditRefusal.Carry(new SequenceMediaException(OfReference(error)), error, away: true); }
    }

    private static string OfReference(Exception error) => $"No projeto da referência: {error.Message}";
}
