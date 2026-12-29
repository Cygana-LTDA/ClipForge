using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;
using TranscriptValidationException = ClipForge.Core.Transcripts.TranscriptValidationException;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceService
{
    public async Task<AssemblyResult> AssembleAsync(Guid projectId, AssemblyRequest request, bool dryRun, CancellationToken ct,
        string client = RequestClient.ApiClient)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        // Take SQLite's write lock before checking the expected revision and dependencies.
        // Preview only reads immutable snapshots, so it doesn't need to lock other editors.
        await using var transaction = dryRun ? null : await db.Database.BeginTransactionAsync(ct);
        var requestHash = Convert.ToHexStringLower(SHA256.HashData(
            JsonSerializer.SerializeToUtf8Bytes(request, SequenceAssemblyContract.Json)));
        if (!dryRun)
        {
            var replay = await Revisions(db, projectId).SingleOrDefaultAsync(r => r.RequestId == request.RequestId, ct);
            if (replay is not null)
            {
                if (replay.AssemblyRequestHash != requestHash)
                    throw new SequenceConflictException("Este requestId já pertence a outro pedido de versão.");
                var prior = ToRevision(await FindRevisionAsync(db, projectId, request.ExpectedCurrentRevisionId, ct));
                var saved = ToRevision(replay);
                return new(saved.Revision, saved.Document, Compare(prior.Document, saved.Document),
                    Warnings: await TextWarningsAsync(db, saved.Document, ct));
            }
        }

        var sequence = await db.EditingSequences.SingleOrDefaultAsync(s => s.ProjectId == projectId, ct);
        if (sequence is null && !await db.Projects.AnyAsync(p => p.Id == projectId, ct)) throw ProjectNotFound();
        RequireCurrent(sequence?.CurrentRevisionId, request.ExpectedCurrentRevisionId);
        var basis = ToRevision(await FindRevisionAsync(db, projectId, request.ExpectedCurrentRevisionId, ct));
        Guid? restored = null;
        List<ZoomTrace>? zooms = dryRun && request.Operations.Any(op => op is ZoomSegment) ? [] : null;
        SequenceDocument proposed;
        if (request.Operations is [UndoAssembly or RedoAssembly])
        {
            var undoes = request.Operations[0] is UndoAssembly;
            var history = await Revisions(db, projectId).Select(r => new SequenceVersionLink(r.Id, r.ParentRevisionId, r.RestoredFromRevisionId))
                .ToDictionaryAsync(link => link.Id, ct);
            if ((undoes ? SequenceUndo.Undo(history, basis.Revision.Id) : SequenceUndo.Redo(history, basis.Revision.Id)) is not Guid origin)
                throw new AssemblyOperationException(0, undoes ? "Esta versão não tem uma montagem anterior para desfazer." : "Não há nada para refazer nesta versão.");
            var target = ToRevision(await FindRevisionAsync(db, projectId, origin, ct));
            restored = target.Revision.Id;
            proposed = target.Document with { Name = request.Name };
        }
        else proposed = await CompileAsync(db, basis.Document, request, zooms, ct);

        for (var index = 0; index < request.Operations.Count; index++)
            if (request.Operations[index] is PutTitle put && SequenceTitleMotion.Problem(proposed, put.Id) is { } problem)
                throw new AssemblyOperationException(index, problem);
        var diff = Compare(basis.Document, proposed);
        var warnings = await TextWarningsAsync(db, proposed, ct);
        if (transaction is null)
            return new(null, proposed, diff,
                zooms?.Select(trace => trace.Project(request.Operations, proposed)).OfType<AssemblyZoomPreview>().ToArray(),
                CaptionPreviews(request, basis.Document, proposed), warnings);
        var result = await AppendAsync(db, sequence!, request.RequestId, basis.Revision.Id, proposed, client, ct, requestHash, restored);
        await transaction.CommitAsync(ct);
        return new(result.Revision, result.Document, diff, Warnings: warnings);
    }

    // Null when there is nothing to say, so a client written before the field sees the same answer.
    private static async Task<SequenceTextWarning[]?> TextWarningsAsync(AppDbContext db, SequenceDocument document, CancellationToken ct)
    {
        var ids = document.Segments.Select(segment => segment.EditRevisionId).OfType<Guid>().Distinct().ToArray();
        var edits = await db.EditRevisions.AsNoTracking().Where(row => row.Clip.ProjectId == document.Source.ProjectId && ids.Contains(row.Id))
            .ToDictionaryAsync(row => row.Id, ct);
        var warnings = SequenceTextWarnings.Find(document, edits.ToDictionary(row => row.Key, row => EditRevisionService.Parse(row.Value)));
        return warnings.Length == 0 ? null : warnings;
    }

    private static AssemblyCaptionPreview[]? CaptionPreviews(AssemblyRequest request, SequenceDocument basis, SequenceDocument proposed)
    {
        if (!request.Operations.Any(op => op is LayoutCaption)) return null;
        var before = Captions(basis);
        var after = Captions(proposed);
        return request.Operations.Select((op, index) =>
        {
            if (op is not LayoutCaption layout) return null;
            var id = $"{layout.SegmentId:N}:caption:{layout.CueId}";
            if (!before.TryGetValue(id, out var original) || !after.TryGetValue(id, out var cue)) return null;
            var start = Math.Max(original.Start, cue.Start);
            var end = Math.Min(original.End, cue.End);
            return start < end ? new AssemblyCaptionPreview(index, start, end) : null;
        }).OfType<AssemblyCaptionPreview>().ToArray();

        static Dictionary<string, SequenceItem> Captions(SequenceDocument document) =>
            document.Tracks.Where(track => track.Kind == "captions").SelectMany(track => track.Items)
                .ToDictionary(cue => cue.Id, StringComparer.Ordinal);
    }

    private async Task<SequenceDocument> CompileAsync(AppDbContext db, SequenceDocument basis, AssemblyRequest request,
        List<ZoomTrace>? zooms, CancellationToken ct)
    {
        var visualAssets = await ReadInsertionAssetsAsync(basis.Source.ProjectId, request.Operations, basis.Format, ct);
        var graphicsSources = await ReadGraphicsSourcesAsync(request.Operations, ct);
        if (request.Operations.All(operation => operation is PutBroll or DeleteBroll or PutGraphics or DeleteGraphics))
        {
            // A visual-only batch leaves even v1 historical stream ranges and clocks untouched.
            var visual = new SequenceAssembly(basis.DurationFrames, [], [], basis.Broll?.Items, basis.Graphics?.Items, Format: basis.Format);
            var updated = SequenceAssembler.Apply(visual, request.Operations, false,
                new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), ct, visualAssets: visualAssets,
                graphicsSources: graphicsSources);
            return SequenceGraphics.Project(SequenceBroll.Project(SequenceGraphics.Strip(basis), request.Name, updated.Broll),
                request.Name, updated.Graphics);
        }
        var musicAssets = await ReadMusicAsync(basis.Source.ProjectId, request.Operations, ct, basis.Assembly?.Music);
        RequireLuts(basis, request.Operations);
        var hasAudio = basis.Source.Streams.Any(s => s.Kind == "audio");
        var hasZoom = request.Operations.Any(op => op is ZoomSegment);
        var historicalEdits = basis.Assembly is null || hasZoom ? basis.Segments.Select(s => s.EditRevisionId) : [];
        var editIds = historicalEdits.Concat(request.Operations.OfType<InsertSegment>().Select(i => i.EditRevisionId))
            .OfType<Guid>().Distinct().ToArray();
        var edits = await db.EditRevisions.AsNoTracking().Include(r => r.Clip)
            .Where(r => r.Clip.ProjectId == basis.Source.ProjectId && editIds.Contains(r.Id))
            .ToDictionaryAsync(r => r.Id, ct);
        var assembly = AssemblyBasis(basis, edits, hasAudio);
        var insertions = new Dictionary<int, AssemblySegment>();
        var transcripts = new Dictionary<int, AssemblyTranscript>();
        var transcriptCache = new Dictionary<Guid, AssemblyTranscript>();
        var duration = basis.Source.DurationMicroseconds / 1_000_000m;
        for (var i = 0; i < request.Operations.Count; i++)
        {
            ct.ThrowIfCancellationRequested();
            try
            {
                var operation = request.Operations[i];
                if (operation is InsertSegment insert)
                {
                    if (insert.EditRevisionId is not Guid editId)
                        insertions[i] = SequenceAssembler.FromCut(new(insert.NewSegmentId, null, null, basis.Source.FileName,
                            0, duration, null, []), insert.AtFrame, hasAudio, captionsEnabled: true);
                    else
                    {
                        if (!edits.TryGetValue(editId, out var row)) throw new ArgumentException("Revisão de corte não encontrada neste projeto.");
                        var edit = EditRevisionService.Parse(row);
                        EditRevisionService.Validate(edit, (double)duration);
                        if ((decimal)edit.StartSeconds >= duration || (decimal)edit.EndSeconds > duration)
                            throw new ArgumentException("O corte precisa estar dentro da duração medida do original.");
                        RequireCutFits(edit, basis.Format, basis.Original);
                        var candidate = await db.ClipCandidates.AsNoTracking().Include(c => c.TranscriptRevision)
                            .SingleOrDefaultAsync(c => c.PromotedClipId == row.ClipId, ct);
                        insertions[i] = CutEntry(new(insert.NewSegmentId, editId, row.ClipId, row.Clip.Title,
                            (decimal)edit.StartSeconds, (decimal)edit.EndSeconds, PinTranscript(candidate?.TranscriptRevision, basis.Source, candidate),
                            []), insert.AtFrame, hasAudio, edit);
                    }
                }
                var transcriptId = operation switch
                {
                    InsertSegment insertion => insertion.Words?.TranscriptRevisionId,
                    TrimSegment trim => trim.Words?.TranscriptRevisionId,
                    ZoomSegment zoom => zoom.Word?.TranscriptRevisionId,
                    WordCaptions words => words.TranscriptRevisionId,
                    _ => null
                };
                if (transcriptId is not Guid id) continue;
                if (!transcriptCache.TryGetValue(id, out var transcript))
                {
                    var row = await TranscriptRows(db, basis.Source).SingleOrDefaultAsync(r => r.Id == id, ct)
                        ?? throw new ArgumentException("Revisão de transcrição incompatível com o original da sequência.");
                    transcript = await LoadWordsAsync(row, ct);
                    transcriptCache.Add(row.Id, transcript);
                }
                transcripts[i] = transcript;
            }
            catch (Exception error) when (error is ArgumentException or TranscriptValidationException)
            {
                throw new AssemblyOperationException(i, error.Message, error);
            }
        }
        // Whatever changes an edge or a caption also changes what the segment keeps beyond its edges, which comes from the words.
        if (request.Operations.Any(operation => operation is SplitSegment or TrimSegment or ExtendSegment or InsertSegment { Words: not null } or
            PutCaption or LayoutCaption or DeleteCaption))
            foreach (var pin in assembly.Segments.Concat(insertions.Values).Where(entry => entry.Input.Transcript is not null &&
                (entry.Rest?.Captions is not null || entry.Input.Captions.Any(cue => cue.Words is not null))).Select(entry => entry.Input.Transcript!).DistinctBy(pin => pin.RevisionId))
            {
                if (transcriptCache.ContainsKey(pin.RevisionId)) continue;
                // Only stretching needs it. Without it the others work as always, and Core says why this one cannot.
                try { transcriptCache.Add(pin.RevisionId, await LoadPinnedWordsAsync(db, basis.Source, pin, ct)); }
                catch (Exception error) when (error is SequenceMediaException or TranscriptValidationException) { continue; }
            }
        var cutFraming = hasZoom ? edits.ToDictionary(e => e.Key, e => SegmentFraming(EditRevisionService.Parse(e.Value), basis)) : null;
        return SequenceAssembler.Project(basis, request.Name, SequenceAssembler.Apply(assembly, request.Operations,
            hasAudio, insertions, transcripts, ct, cutFraming,
            zooms is null ? null : (index, segment, frames) => zooms.Add(new(index, segment, frames)), visualAssets, graphicsSources, musicAssets,
            duration, transcriptCache));
    }

    private async Task<Dictionary<int, SequenceBrollAsset>> ReadInsertionAssetsAsync(Guid projectId,
        IReadOnlyList<AssemblyOperation> operations, string? format, CancellationToken ct)
    {
        var assets = new Dictionary<int, SequenceBrollAsset>();
        var shapes = new Dictionary<string, PictureShape>(StringComparer.Ordinal);
        var verified = new Dictionary<string, SequenceBrollAsset>(StringComparer.Ordinal);
        for (var index = 0; index < operations.Count; index++)
        {
            if (operations[index] is not PutBroll operation) continue;
            try
            {
                if (!operation.CreditsConfirmed)
                    throw new ArgumentException("Confirme os créditos e a autorização antes de aplicar a inserção.");
                if (string.IsNullOrEmpty(operation.AssetId))
                    throw new ArgumentException("Escolha um asset autorizado do projeto.");
                if (!verified.TryGetValue(operation.AssetId, out var asset))
                {
                    asset = await brollAssets.GetAsync(projectId, operation.AssetId, ct);
                    await using var input = await brollAssets.VerifyAsync([new(operation.Id, operation.StartFrame, operation.EndFrame, asset)], ct);
                    // The catalogue keeps the size of the stored picture, which a phone turns. Only the file says how it is shown.
                    if (SequenceHorizontal.Is(format)) shapes.Add(asset.Id, await sources.ReadShapeAsync(input.PathFor(asset.Media), "do B-roll", ct));
                    verified.Add(asset.Id, asset);
                }
                if (shapes.TryGetValue(asset.Id, out var shape) && SequenceHorizontalPicture.BrollProblem(shape, operation.Picture) is { } problem) throw problem;
                assets.Add(index, asset);
            }
            catch (Exception error) when (error is ArgumentException or KeyNotFoundException or SequenceMediaException)
            {
                throw new AssemblyOperationException(index, error.Message, error);
            }
        }
        return assets;
    }

    private async Task<Dictionary<int, SequenceGraphicsSource>> ReadGraphicsSourcesAsync(IReadOnlyList<AssemblyOperation> operations,
        CancellationToken ct)
    {
        var sources = new Dictionary<int, SequenceGraphicsSource>();
        for (var index = 0; index < operations.Count; index++)
        {
            if (operations[index] is not PutGraphics operation) continue;
            if (graphicsAssets is null) throw new AssemblyOperationException(index, "O motor de animação não está disponível nesta API.");
            try { sources.Add(index, await graphicsAssets.ResolveAsync(operation, ct)); }
            catch (ArgumentException error) { throw new AssemblyOperationException(index, error.Message); }
        }
        return sources;
    }

    /// <param name="geometry">The screen of the sequence; null is the vertical.</param>
    internal static VideoFinish CutFraming(EditLayout layout, ClipAppearance? appearance = null, SequenceGeometry? geometry = null)
    {
        geometry ??= SequenceGeometry.Vertical;
        // A saved cut keeps its static crop, fit, scale and normalized position when its
        // layout first becomes editable as sequence finishing. The saved cut stays pinned.
        var crop = new FinishCrop(layout.CropX, layout.CropY, Math.Max(0, 1 - layout.CropX - layout.CropWidth),
            Math.Max(0, 1 - layout.CropY - layout.CropHeight));
        var fills = appearance is { FillsScreen: true };
        return new(Fit: fills ? "fill" : "fit", Background: fills ? "black" : "blur", Crop: crop, Keys: new Dictionary<string, FinishKey[]>
        {
            ["x"] = [new(0, layout.PositionX * geometry.Width / 2)],
            ["y"] = [new(0, layout.PositionY * geometry.Height / 2)],
            ["scaleX"] = [new(0, layout.Scale)], ["scaleY"] = [new(0, layout.Scale)]
        });
    }

    /// <summary>The framing of a segment before it has a finish of its own, on the screen of its sequence. In the vertical it is that of the
    /// saved cut. In the horizontal the cut brings what it crops, enlarges and moves, and what is left around is the choice of the sequence.</summary>
    /// <param name="edit">Null for a piece of the original.</param>
    internal static VideoFinish SegmentFraming(EditDocument? edit, SequenceDocument document) => SequenceHorizontal.Is(document.Format)
        ? LyingFraming(edit, document.Original) : CutFraming(edit?.Layout ?? new(), edit?.Appearance);

    private static VideoFinish LyingFraming(EditDocument? edit, SequenceOriginal? original)
    {
        var start = SequenceHorizontalPicture.Base(original);
        return edit is null || edit.Layout == new EditLayout() ? start
            : CutFraming(edit.Layout, edit.Appearance, SequenceGeometry.Horizontal) with { Fit = start.Fit, Background = start.Background };
    }

    /// <summary>A saved cut was made on the vertical screen. In the horizontal its framing enters when it hides or uncovers nothing that
    /// nobody chose.</summary>
    private static void RequireCutFits(EditDocument edit, string? format, SequenceOriginal? original)
    {
        if (!SequenceHorizontal.Is(format)) return;
        if (edit.Layout != new EditLayout() && SequenceHorizontalPicture.CutProblem(LyingFraming(edit, original), original,
            edit.Appearance is { FillsScreen: true }) is { } problem) throw problem;
    }

    private sealed record ZoomTrace(int Index, AssemblySegment Segment, ZoomFrames Frames)
    {
        public AssemblyZoomPreview? Project(IReadOnlyList<AssemblyOperation> commands, SequenceDocument document)
        {
            // Later moves and splits can change the output coordinate. Follow the segment
            // lineage and its finishing clock, which the same compiler advances on slices.
            var ids = new HashSet<Guid> { Segment.Input.Id };
            foreach (var command in commands.Skip(Index + 1))
            {
                if (command is SplitSegment split && ids.Contains(split.SegmentId)) ids.Add(split.NewSegmentId);
                if (command is SetVideoFinish finish) ids.Remove(finish.SegmentId);
            }
            var pieces = document.Assembly!.Segments.Where(piece => ids.Contains(piece.Input.Id) &&
                piece.Video is not null && piece.VideoFinish is not null).ToArray();
            return Map(Frames.During) is long during
                ? new(Index, new(Map(Frames.Before), during, Map(Frames.After))) : null;

            long? Map(long? frame)
            {
                if (frame is null) return null;
                var clock = frame.Value + (Segment.VideoFinish?.Offset ?? 0);
                foreach (var piece in pieces)
                {
                    var local = clock - piece.VideoFinish!.Offset;
                    if (local >= 0 && local < piece.Length) return piece.StartFrame + local;
                }
                return null;
            }
        }
    }

    /// <summary>A grade may only name tables that are on this computer. One already in the sequence passes: the rest of the segment stays editable.</summary>
    private void RequireLuts(SequenceDocument basis, IReadOnlyList<AssemblyOperation> operations)
    {
        var known = SequenceGrades.Of(basis).SelectMany(SequenceGrades.Tables).ToHashSet(StringComparer.Ordinal);
        for (var index = 0; index < operations.Count; index++)
        {
            var grade = operations[index] switch { SetVideoFinish finish => finish.Settings?.Grade, SetSequenceGrade colour => colour.Settings, _ => null };
            // Nothing checked its layers yet.
            if (grade?.Layers is not { } layers || layers.Contains(null!)) continue;
            if ((luts?.Missing(grade) ?? []).FirstOrDefault(table => !known.Contains(table)) is { } missing)
                throw EditRefusal.With(new AssemblyOperationException(index, $"A LUT {missing[..Math.Min(12, missing.Length)]}… não está neste computador. Importe o arquivo antes de usá-la."), EditRefusal.LutMissing);
        }
    }

    internal static SequenceAssembly AssemblyBasis(SequenceDocument basis, IReadOnlyDictionary<Guid, EditRevision> edits,
        bool hasAudio) => (basis.Assembly ?? new SequenceAssembly(basis.DurationFrames, SequenceAssembler.DefaultTracks,
            basis.Segments.Select(s => HydrateHistorical(s, edits, hasAudio)).ToArray())) with
        { Broll = basis.Broll?.Items, Graphics = basis.Graphics?.Items, Format = basis.Format, Original = basis.Original };

    private static AssemblySegment HydrateHistorical(SequenceSegment segment,
        IReadOnlyDictionary<Guid, EditRevision> edits, bool hasAudio)
    {
        var input = new SequenceSegmentInput(segment.Id, segment.EditRevisionId, segment.ClipId, segment.Label,
            segment.SourceStartSeconds, segment.SourceEndSeconds, segment.Transcript, []);
        if (segment.EditRevisionId is not Guid editId)
            return SequenceAssembler.FromCut(input, segment.StartFrame, hasAudio, captionsEnabled: true);
        if (!edits.TryGetValue(editId, out var edit))
            throw new SequenceMediaException("A revisão histórica de corte necessária para montar a sequência está indisponível.");
        return CutEntry(input, segment.StartFrame, hasAudio, EditRevisionService.Parse(edit));
    }

    private static AssemblySegment CutEntry(SequenceSegmentInput input, long atFrame, bool hasAudio, EditDocument edit)
    {
        var cues = edit.Captions.Cues.Select(c =>
            new SequenceCaption(c.Id, (decimal)c.StartSeconds, (decimal)c.EndSeconds, c.Text)).ToArray();
        // Per-cut rendering keeps the exact seconds in the referenced edit revision. Assembly
        // fades use output frames and seed only complete frames from the saved cut.
        var audioFade = new AssemblyFade((long)decimal.Floor((decimal)edit.Audio.FadeInSeconds * 30),
            (long)decimal.Floor((decimal)edit.Audio.FadeOutSeconds * 30));
        return SequenceAssembler.FromCut(input with { Captions = cues }, atFrame, hasAudio, edit.Captions.Enabled, audioFade);
    }

    public async Task<IReadOnlyList<AssemblyTranscriptInfo>> GetAssemblyTranscriptsAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var source = ToRevision(await FindRevisionAsync(db, projectId, revisionId, ct)).Document.Source;
        return await TranscriptRows(db, source).OrderByDescending(r => r.IsCurrent)
            .ThenBy(r => r.Id).Select(r => new AssemblyTranscriptInfo(r.Id, r.ContentHash, r.WordCount, r.IsCurrent)).ToArrayAsync(ct);
    }

    public async Task<AssemblyWords> GetAssemblyWordsAsync(Guid projectId, Guid revisionId, Guid transcriptId, int startIndex,
        int count, CancellationToken ct)
    {
        if (startIndex < 0 || count is < 1 or > SequenceAssemblyContract.MaxWordPage)
            throw new ArgumentException("Informe índice inicial não negativo e quantidade válida de palavras.");
        await using var db = await factory.CreateDbContextAsync(ct);
        var source = ToRevision(await FindRevisionAsync(db, projectId, revisionId, ct)).Document.Source;
        var row = await TranscriptRows(db, source).SingleOrDefaultAsync(r => r.Id == transcriptId, ct)
            ?? throw new KeyNotFoundException("Revisão de transcrição compatível não encontrada.");
        var transcript = await LoadWordsAsync(row, ct);
        return new(new(row.Id, row.ContentHash, row.WordCount, row.IsCurrent), startIndex,
            transcript.Words.Skip(startIndex).Take(count).ToArray());
    }

    private static IQueryable<TranscriptRevision> TranscriptRows(AppDbContext db, SequenceSource source) =>
        db.TranscriptRevisions.AsNoTracking().Where(r => r.ProjectId == source.ProjectId && r.IsWordAnalysisCompatible &&
            r.SourceFingerprint.ToLower() == source.Sha256 && r.ContentHash != "");

    internal async Task<AssemblyTranscript> LoadPinnedWordsAsync(AppDbContext db, SequenceSource source,
        SequenceTranscript pin, CancellationToken ct)
    {
        var row = await TranscriptRows(db, source).SingleOrDefaultAsync(r => r.Id == pin.RevisionId, ct);
        if (row is null || row.ContentHash != pin.ContentHash)
            throw new SequenceMediaException("A revisão de transcrição vinculada está indisponível ou alterada.");
        return await LoadWordsAsync(row, ct);
    }

    private async Task<AssemblyTranscript> LoadWordsAsync(TranscriptRevision row, CancellationToken ct)
    {
        var snapshot = await snapshotReader.ReadAsync(AnalysisExchangeService.Source(row), ct);
        if (!snapshot.IsWordAnalysisCompatible)
            throw new TranscriptValidationException(snapshot.IncompatibilityReason ?? "A revisão não contém palavras utilizáveis.");
        return new(row.Id, row.ContentHash, snapshot.Words.Select(w =>
            new AssemblyWord(w.Index, (decimal)w.StartSeconds, (decimal)w.EndSeconds, w.Text)).ToArray());
    }

    private static AssemblyDiff Compare(SequenceDocument before, SequenceDocument after) =>
        new(before.Version, after.Version, before.DurationFrames, after.DurationFrames,
            Changes(before.Segments, after.Segments, s => s.Id, (a, b) => a == b &&
                StructuralEqual(before.Assembly?.Segments.SingleOrDefault(s => s.Input.Id == a.Id),
                    after.Assembly?.Segments.SingleOrDefault(s => s.Input.Id == b.Id))),
            Changes(before.Tracks, after.Tracks, t => t.Id, (a, b) => a.Kind == b.Kind && a.Unit == b.Unit &&
                a.Items.SequenceEqual(b.Items) &&
                (a.Id != SequenceTitles.TrackId || StructuralEqual(before.Assembly?.Titles, after.Assembly?.Titles)) &&
                (a.Id != SequenceMusic.TrackId || before.Assembly?.Music == after.Assembly?.Music) &&
                before.Assembly?.Tracks.SingleOrDefault(t => t.Id == a.Id)?.Mix ==
                after.Assembly?.Tracks.SingleOrDefault(t => t.Id == b.Id)?.Mix));

    private static bool StructuralEqual<T>(T a, T b) =>
        JsonSerializer.SerializeToUtf8Bytes(a, Json).AsSpan().SequenceEqual(JsonSerializer.SerializeToUtf8Bytes(b, Json));

    private static AssemblyChangeSet<TKey> Changes<TValue, TKey>(IReadOnlyList<TValue> before, IReadOnlyList<TValue> after,
        Func<TValue, TKey> key, Func<TValue, TValue, bool> equivalent) where TKey : notnull
    {
        var baseline = before.ToDictionary(key);
        var target = after.ToDictionary(key);
        return new(target.Keys.Except(baseline.Keys).ToArray(), baseline.Keys.Except(target.Keys).ToArray(),
            target.Keys.Intersect(baseline.Keys).Where(id => !equivalent(baseline[id], target[id])).ToArray());
    }
}
