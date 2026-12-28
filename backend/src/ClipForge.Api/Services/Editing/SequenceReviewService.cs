using System.Security.Cryptography;
using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService(IDbContextFactory<AppDbContext> factory, AppPaths paths,
    SequenceReviewRenderer renderer, ILogger<SequenceReviewService> logger, SequenceService sequences, IConfiguration configuration,
    SequenceBrollAssets brollAssets, SequenceGraphicsAssets? graphicsAssets = null, SequenceMusicAssets? musicAssets = null, ColorLuts? luts = null)
{
    private readonly ColorFrames colorFrames = new(renderer);

    internal async Task<SequenceReviewJob> ScheduleAsync(Guid projectId, Guid revisionId, SequenceReviewRequest input,
        CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        var row = await SequenceService.FindRevisionAsync(db, projectId, revisionId, ct);
        var document = SequenceService.ToRevision(row).Document;
        var reference = input.Mode == "comparison" ? await ReadReferenceAsync(db, projectId, row, document, input.ReferenceRevisionId, ct) : null;
        var previous = await FindRequestAsync(db, revisionId, input.RequestId, ct);
        // An omitted profile resolves once. Replaying the UUID after a local configuration
        // change must still recover the original execution and its frozen values.
        var spec = input.Resolve(document, reference?.Document.DurationFrames,
            input.Mode == SequenceReviewRequest.AudioLevelMode && input.AudioLevel?.Profile is null
                ? previous is null ? SequenceAudioDeliveryProfile.Local(configuration, document.Format)
                    : SequenceReviewJson.Read<SequenceReviewSpec>(previous.SpecJson).AudioLevel?.Profile
                : null);
        var specJson = SequenceReviewJson.Write(spec);
        if (previous is not null) return Replay(previous, specJson);
        if (renderer.InPieces(document, spec))
            SequencePiecesDisk.Require(spec.EndFrame, 0, 0, false, renderer.FreeBytes(paths.Project(projectId)), SequenceEffects.Grown(document).Most);
        if (spec.AudioLevel is { } audioLevel)
            await FindExportAsync(projectId, revisionId, audioLevel.ExportJobId, ct);
        if (spec.Pause is { } pause)
        {
            var (report, _) = await LoadPerceptionAsync(projectId, revisionId, pause.PerceptionJobId, ct);
            SequencePause.SelectSegment(document, report, FindAlert(report, pause.AlertId));
        }
        var job = Job.Create(JobKinds.SequenceReview, projectId);
        var work = new SequenceReviewWork { Job = job, JobId = job.Id, RevisionId = revisionId, RequestId = input.RequestId, SpecJson = specJson };
        db.SequenceReviewWorks.Add(work);
        try { await db.SaveChangesAsync(ct); }
        catch (DbUpdateException ex) when (ex.InnerException is SqliteException { SqliteExtendedErrorCode: 2067 })
        {
            db.ChangeTracker.Clear();
            previous = await FindRequestAsync(db, revisionId, input.RequestId, ct);
            if (previous is null) throw;
            return Replay(previous, specJson);
        }
        return ToDto(work);
    }

    internal async Task<SequenceReviewJob[]> ListAsync(Guid projectId, Guid revisionId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        await SequenceService.FindRevisionAsync(db, projectId, revisionId, ct);
        return (await db.SequenceReviewWorks.AsNoTracking().Include(w => w.Job)
            .Where(w => w.RevisionId == revisionId && w.Job.ProjectId == projectId).ToListAsync(ct))
            .OrderByDescending(w => w.Job.CreatedAt).Select(ToDto).ToArray();
    }

    internal async Task<SequenceReviewJob> ReadAsync(Guid projectId, Guid revisionId, Guid jobId, CancellationToken ct)
    {
        await using var db = await factory.CreateDbContextAsync(ct);
        return ToDto(await FindAsync(db, projectId, revisionId, jobId, ct));
    }

    internal async Task<(FileStream Stream, SequenceReviewReceipt Receipt)> OpenAsync(Guid projectId, Guid revisionId, Guid jobId,
        CancellationToken ct)
    {
        var job = await ReadAsync(projectId, revisionId, jobId, ct);
        if (job.Result is not { } receipt)
            throw new KeyNotFoundException("O artefato ainda não foi confirmado.");
        var stream = await OpenVerifiedFileAsync(ArtifactPath(receipt), receipt.Artifact.Bytes, receipt.Artifact.Sha256,
            "O artefato confirmado está ausente ou alterado. Solicite uma nova execução.", ct);
        return (stream, receipt);
    }

    internal static async Task<FileStream> OpenVerifiedFileAsync(string path, long bytes, string sha256, string error,
        CancellationToken ct)
    {
        FileStream? stream = null;
        try
        {
            stream = File.OpenRead(path);
            if (stream.Length != bytes || stream.Length == 0 || await HashAsync(stream, ct) != sha256)
                throw new IOException();
            stream.Position = 0;
            return stream;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            if (stream is not null) await stream.DisposeAsync();
            throw new SequenceMediaException(error);
        }
        catch
        {
            if (stream is not null) await stream.DisposeAsync();
            throw;
        }
    }

    internal async Task ProcessAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var projectId = job.ProjectId!.Value;
        var work = await db.SequenceReviewWorks.SingleAsync(w => w.JobId == job.Id, ct);
        var spec = SequenceReviewJson.Read<SequenceReviewSpec>(work.SpecJson);
        var sealedFolder = ResultFolder(projectId, job.Id);
        var jobScratch = paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "work", job.Id.ToString("N")));
        var scratch = Path.Combine(jobScratch, Guid.NewGuid().ToString("N"));
        // A process interruption can leave only job-owned scratch files or a fully sealed directory.
        // Resume a sealed result before consulting the present environment or touching the source.
        RemoveScratch(jobScratch);
        var recovered = await ReadSealedAsync(sealedFolder, job, work, ct);
        if (recovered is not null)
        {
            Confirm(work, recovered, "recovered");
            RemoveScratch(PiecesFolder(projectId, recovered.Signature));
            return;
        }
        if (Directory.Exists(sealedFolder))
            throw new InvalidDataException("O resultado desta execução está alterado. Solicite um novo job para preservá-lo.");

        var row = await SequenceService.FindRevisionAsync(db, projectId, work.RevisionId, ct);
        var run = new ReviewRun(this, db, job, work, spec, SequenceReviewUses.Of(spec.Mode), row, sealedFolder, jobScratch, scratch, ct);
        await ReviewSteps.Of(spec.Mode).ProcessAsync(run);
    }

    /// <summary>What every check of the original has in common, from the bytes it reads to the label; <paramref name="steps"/> has the rest.</summary>
    private async Task ProcessOriginalAsync(ReviewRun run, ReviewSteps steps)
    {
        var (db, projectId, row, spec, uses, document, ct) = (run.Db, run.ProjectId, run.Row, run.Spec, run.Uses, run.Document, run.Ct);
        var project = await db.Projects.AsNoTracking().SingleAsync(p => p.Id == projectId, ct);
        run.Source = project.SourcePath;
        var reference = uses.Reference
            ? await ReadReferenceAsync(db, projectId, row, document, spec.ReferenceRevisionId, ct) : null;
        var editIds = document.Segments.Concat(reference?.Document.Segments ?? []).Select(s => s.EditRevisionId)
            .OfType<Guid>().Distinct().Order().ToArray();
        var edits = await ReadRenderEditsAsync(db, projectId, editIds, ct);
        run.Edits = edits;
        var parsed = edits.ToDictionary(e => e.Key, e => EditRevisionService.Parse(e.Value));
        await using var source = File.OpenRead(project.SourcePath);
        var fileHash = await HashAsync(source, ct);
        var kept = Sources.KeptSource.Of(project);
        // After a release the file holds only pieces. The frames are the same, so what identifies a result is still the original.
        var actualHash = kept is null ? fileHash : fileHash == kept.FileSha256 ? kept.Source.Sha256 : null;
        if (actualHash != document.Source.Sha256)
            throw new SequenceMediaException("O SHA-256 do original mudou desde a montagem. As saídas anteriores continuam vinculadas aos bytes originais.");
        var visual = !uses.Picture ? [] :
            (document.Broll?.Items ?? []).Concat(reference?.Document.Broll?.Items ?? []).ToArray();
        await using var visualInputs = await brollAssets.VerifyAsync(visual, ct);
        // Graphics overlays (v5) follow the same rule as B-roll: verified only when the mode composes the picture.
        var graphics = !uses.Picture ? [] :
            (document.Graphics?.Items ?? []).Concat(reference?.Document.Graphics?.Items ?? []).ToArray();
        await using var graphicsInputs = await SequenceGraphicsAssets.VerifyAsync(graphicsAssets, graphics, ct);
        await using var music = await OpenMusicAsync(db, projectId, document, spec, ct);
        var fonts = new SequenceFonts();
        var plan = new SequenceRenderPlan(document, parsed, fonts, visualInputs, graphicsInputs) { Kept = kept?.Ranges, Music = music, Opened = (project.Width, project.Height, project.VideoCodec) };
        if (uses.Picture) plan = await renderer.ReadRangeAsync(plan, project.SourcePath, ct, reference?.Document) with
            {
                GradeCache = paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "colors")),
                Luts = await ColorLuts.OpenAsync(luts, new[] { document, reference?.Document }.OfType<SequenceDocument>().SelectMany(SequenceGrades.Of), ct)
            };
        run.Plan = plan;
        run.ReferencePlan = reference is null ? null : plan with { Document = reference.Document };
        var hasText = document.Tracks.Concat(reference?.Document.Tracks ?? [])
            .Any(t => t.Kind is "captions" or "titles" && t.Items.Count > 0);
        foreach (var entry in (document.Assembly?.Segments ?? []).Concat(reference?.Document.Assembly?.Segments ?? []))
        {
            var text = entry.TextFinish?.Settings;
            if (text?.CaptionStyle is { } caption) fonts.Resolve(caption);
            if (text?.Title is not null) fonts.Resolve(text.TitleStyle ?? SequenceFinishing.TextPresets["safe-title"]);
        }
        foreach (var title in (document.Assembly?.Titles ?? []).Concat(reference?.Document.Assembly?.Titles ?? []))
            fonts.Resolve(title.Style);
        var found = run.Found = Found.In(uses, spec, plan, run.ReferencePlan, renderer.InPieces(document, spec));
        run.Detector = uses.Detector ? await renderer.ReframeDetectorAsync(steps.KnowsTheRegion(spec), ct) : null;
        var tools = Tools(uses, found, await renderer.ToolIdentityAsync(ct), run.Detector?.Identity);
        var basis = await steps.PrepareAsync(run);
        var inputs = new SequenceReviewInputs(Recipe(uses, document, found), Hash(row.DocumentJson), actualHash,
            editIds.Select(id => new SequenceDependency(id, Hash(edits[id].DocumentJson))).ToArray(),
            document.Segments.Concat(reference?.Document.Segments ?? []).Select(s => s.Transcript).OfType<SequenceTranscript>()
                .Select(t => new SequenceDependency(t.RevisionId, t.ContentHash)).Distinct().OrderBy(t => t.Id).ToArray(),
            reference?.Hash ?? basis?.Signature, Hash(tools),
            hasText ? FontEnvironment(fonts.Digests()) : null, basis?.Artifact.Sha256,
            visual.Length == 0 && graphics.Length == 0 && music is null ? null : visual.Select(item => new SequenceVisualDependency(item.Asset.Id, item.Asset.Media.Sha256))
                .Concat(graphics.Select(item => new SequenceVisualDependency($"graphics:{item.Overlay.RenderJobId:N}", item.Overlay.Sha256)))
                .Concat(music is null ? [] : [new SequenceVisualDependency($"music:{document.Assembly!.Music!.AssetId}", music.Media.Sha256)])
                .Distinct().OrderBy(asset => asset.Id, StringComparer.Ordinal).ToArray());
        await run.PublishAsync(inputs, async () =>
        {
            await PreparePlanAsync(run, steps);
            var made = await steps.MakeAsync(run);
            try
            {
                source.Position = 0;
                if (await HashAsync(source, ct) != fileHash)
                    throw new SequenceMediaException("O original foi alterado durante a leitura.");
                await visualInputs.RecheckAsync(ct);
                await graphicsInputs.RecheckAsync(ct);
                if (music is not null) await music.RecheckAsync(ct);
            }
            catch (SequenceMediaException) when (found.Pieces)
            {
                // Nobody knows which pieces read the file as it was.
                RemoveScratch(PiecesFolder(projectId, run.Signature));
                throw;
            }
            return made;
        });
        // Only once the video is sealed: until then the pieces are the work that an interruption would lose.
        if (found.Pieces) RemoveScratch(PiecesFolder(projectId, run.Signature));
    }

    /// <summary>What a request may need before it is drawn: the size of the picture, the people cut out, the voices cleaned and measured.</summary>
    private async Task PreparePlanAsync(ReviewRun run, ReviewSteps steps)
    {
        var (spec, found, ct) = (run.Spec, run.Found, run.Ct);
        // Each preparation that this request has takes an equal part of the bar, so that the second does not stand where the first ended.
        var cutting = new ProgressSpan(run.ProgressAsync, ProgressSpan.Prepared, found.CleanVoice ? 30 : 40);
        run.DrawnFrom = found.Person || found.CleanVoice ? 40 : ProgressSpan.Prepared;
        // Only the picture of a whole stretch pays for looking at the file. The pixels are the same with or without it, so
        // it stays out of the signature.
        if (run.Uses.Picture) run.Plan = await renderer.ReadPictureAsync(run.Plan, spec, run.Source, ct);
        if (found.Person)
        {
            var window = steps.PeopleWindow(spec);
            run.Plan = await renderer.CutPeopleAsync(run.Plan, one =>
            {
                foreach (var side in new[] { one, run.ReferencePlan is null ? null : one with { Document = run.ReferencePlan.Document } }.OfType<SequenceRenderPlan>())
                    side.Compile(run.Source, window, "", video: true, audio: false, measure: false, image: false, wave: false, [], grades: new List<GradeFile>());
            }, run.Source, PersonCut.Folder(paths, run.ProjectId), run.Scratch, make: true, cutting.AtAsync, ct);
            if (run.ReferencePlan is not null) run.ReferencePlan = run.ReferencePlan with { People = run.Plan.People };
        }
        if (found.Voice)
        {
            var (from, to, track, item) = steps.VoiceWindow(run);
            run.Plan = await run.CleanAsync(run.Plan, from, to, track, item);
            run.Plan = await renderer.MeasureVoicesAsync(run.Plan, from, to, track, item, run.Source, run.Scratch, ct);
        }
    }

    internal static async Task<Dictionary<Guid, EditRevision>> ReadRenderEditsAsync(AppDbContext db, Guid projectId,
        Guid[] editIds, CancellationToken ct)
    {
        var edits = await db.EditRevisions.AsNoTracking().Where(r => editIds.Contains(r.Id) && r.Clip.ProjectId == projectId)
            .ToDictionaryAsync(r => r.Id, ct);
        if (edits.Count != editIds.Length)
            throw new SequenceMediaException("A revisão histórica de corte necessária para a composição está indisponível.");
        return edits;
    }

    private static async Task<Reference?> ReadReferenceAsync(AppDbContext db, Guid projectId, EditingSequenceRevision row,
        SequenceDocument document, Guid? referenceRevisionId, CancellationToken ct)
    {
        if (referenceRevisionId == row.Id) throw new ArgumentException("Selecione outra versão para comparar.");
        if (referenceRevisionId is Guid id)
        {
            var reference = await SequenceService.FindRevisionAsync(db, projectId, id, ct);
            var other = SequenceService.ToRevision(reference).Document;
            if (!string.Equals(other.Source.Sha256, document.Source.Sha256, StringComparison.Ordinal))
                throw new SequenceConflictException("As versões da comparação não usam os mesmos bytes de origem.");
            return new(other, Hash(reference.DocumentJson));
        }
        var original = SequenceProjection.Build(document.SequenceId, "Original", document.Source,
            [new(document.SequenceId, null, null, "Original", 0, document.Source.DurationMicroseconds / 1_000_000m, null, [])], document.Format, document.Original);
        return new(original, Hash(SequenceReviewJson.Write(original)));
    }

    private async Task<SequenceReviewReceipt?> ReadSealedAsync(string folder, Job job, SequenceReviewWork work, CancellationToken ct)
    {
        if (!File.Exists(Path.Combine(folder, "receipt.json"))) return null;
        var receipt = SequenceReviewJson.Read<SequenceReviewReceipt>(await File.ReadAllTextAsync(Path.Combine(folder, "receipt.json"), ct));
        if (receipt.Schema != "clipforge.sequence-review-result" || receipt.Version != 1 ||
            receipt.ProjectId != job.ProjectId || receipt.RevisionId != work.RevisionId || receipt.OwnerJobId != job.Id ||
            receipt.Signature != work.Signature || work.SpecJson != SequenceReviewJson.Write(receipt.Spec) ||
            receipt.Signature != Signature(receipt.ProjectId, receipt.RevisionId, receipt.Inputs, receipt.Spec))
            return null;
        return await ValidArtifactAsync(receipt, ct) ? receipt : null;
    }

    private async Task<bool> ValidArtifactAsync(SequenceReviewReceipt receipt, CancellationToken ct)
    {
        try
        {
            await using var file = File.OpenRead(ArtifactPath(receipt));
            if (file.Length != receipt.Artifact.Bytes || file.Length == 0 || await HashAsync(file, ct) != receipt.Artifact.Sha256)
                return false;
            file.Position = 0;
            // A result of a mode that this version does not know has only its main file to check.
            return ReviewSteps.Find(receipt.Spec.Mode) is not { } steps || await steps.IsWholeAsync(this, receipt, file, ct);
        }
        catch (IOException) { return false; }
        catch (SequenceMediaException) { return false; }
    }

    private string ResultFolder(Guid projectId, Guid jobId) =>
        paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "results", jobId.ToString("N")));

    private string PiecesFolder(Guid projectId, string signature)
    {
        // Without a label this is the folder of every export in pieces, and who asks for it is going to delete it.
        ArgumentException.ThrowIfNullOrEmpty(signature);
        return paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "pieces", signature));
    }

    /// <summary>Deletes the pieces of an export that the user cancelled. An application that closes or a failure leaves them to be
    /// resumed, and so does another export of the same thing that is still in the queue.</summary>
    internal async Task DiscardPiecesAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        if (job.ProjectId is not { } projectId) return;
        var signature = await db.SequenceReviewWorks.AsNoTracking().Where(w => w.JobId == job.Id).Select(w => w.Signature).SingleOrDefaultAsync(ct);
        if (signature is null || await db.SequenceReviewWorks.AnyAsync(w => w.JobId != job.Id && w.Signature == signature &&
                (w.Job.Status == JobStatus.Queued || w.Job.Status == JobStatus.Running), ct)) return;
        RemoveScratch(PiecesFolder(projectId, signature));
    }

    private string ArtifactPath(SequenceReviewReceipt receipt)
    {
        if (receipt.Artifact.Name is not ("quadro.png" or "prancha.png" or "comparacao.png" or "audio.wav" or
            "sequencia.mp4" or "trecho.mp4" or "qc.json" or "percepcao.json" or "recuperacao-de-audio.json" or "legibilidade.json"
            or "reenquadramento.json" or SequenceReviewRenderer.AudioLevelManifest or SequencePause.Manifest or SequenceReviewRenderer.VoiceComparisonManifest or SequenceColorPreview.SourceFile or SequenceMaskReview.FollowFile or SequenceMaskReview.PersonFile))
            throw new InvalidDataException("Nome de artefato de revisão inválido.");
        return Path.Combine(ResultFolder(receipt.ProjectId, receipt.OwnerJobId), receipt.Artifact.Name);
    }

    private void RemoveScratch(string path) => RemoveScratch(path, logger);

    internal static void RemoveScratch(string path, ILogger logger)
    {
        try { if (Directory.Exists(path)) Directory.Delete(path, recursive: true); }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(ex, "Não foi possível limpar o trabalho temporário {Path}.", path);
        }
    }

    private static string FontEnvironment(string[] selected)
    {
        var user = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        string[] dirs = OperatingSystem.IsWindows()
            ? [Environment.GetFolderPath(Environment.SpecialFolder.Fonts),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Microsoft", "Windows", "Fonts")]
            : ["/usr/share/fonts", "/usr/local/share/fonts", Path.Combine(user, ".fonts"), Path.Combine(user, ".local", "share", "fonts"),
                "/System/Library/Fonts", "/Library/Fonts", Path.Combine(user, "Library", "Fonts")];
        var options = new EnumerationOptions { RecurseSubdirectories = true, IgnoreInaccessible = true, AttributesToSkip = FileAttributes.ReparsePoint };
        var entries = dirs.Where(Directory.Exists).SelectMany(dir => Directory.EnumerateFiles(dir, "*", options))
            .Order(StringComparer.Ordinal).Select(path =>
            {
                var file = new FileInfo(path);
                return FormattableString.Invariant($"{path}\t{file.Length}\t{file.LastWriteTimeUtc.Ticks}");
            });
        return Hash(SequenceReviewJson.Write(new { files = entries, selected, fontConfig = Environment.GetEnvironmentVariable("FONTCONFIG_FILE"),
            fontConfigPath = Environment.GetEnvironmentVariable("FONTCONFIG_PATH") }));
    }

    /// <summary>What a request found of what its mode uses. Together with <see cref="SequenceReviewUses"/> it is all that the label says of how a result was made.</summary>
    /// <param name="Film">Halation or grain.</param>
    /// <param name="Pieces">An export long enough to go out in pieces.</param>
    internal sealed record Found(bool Voice = false, bool CleanVoice = false, bool Music = false, bool FullRange = false, bool Color = false, bool Log = false,
        bool Masks = false, bool Person = false, bool Film = false, bool Pieces = false)
    {
        /// <param name="plan">With what <see cref="SequenceReviewRenderer.ReadRangeAsync"/> read of the original.</param>
        internal static Found In(SequenceReviewUses uses, SequenceReviewSpec spec, SequenceRenderPlan plan, SequenceRenderPlan? reference, bool pieces)
        {
            var voices = uses.Voice ? plan.Voices(trackId: spec.TrackId, itemId: spec.ItemId).Keys.ToArray() : [];
            SequenceRenderPlan[] drawn = !uses.Picture ? [] : reference is null ? [plan] : [plan, reference];
            return new(voices.Length > 0, voices.Any(key => key.Voice.Clean is not null), SequenceRenderPlan.HeardMusic(plan.Document, spec) is not null,
                drawn.Any(side => side.FullRange), drawn.Any(side => side.Color is not null), drawn.Any(side => side.ReadsLog),
                drawn.Any(side => side.HasMasks), drawn.Any(side => side.NeedsPeople),
                drawn.Any(side => side.Color is not null && SequenceEffects.Act(side.Document)), pieces);
        }
    }

    /// <summary>The recipe of the mode and, after it, only what the request really has: every other result already made keeps its label.
    /// The order is part of it.</summary>
    internal static string Recipe(SequenceReviewUses uses, SequenceDocument document, Found found) => SequenceReviewRenderer.RecipeFor(document, uses.Recipe) +
        (found.Voice ? SequenceReviewRenderer.VoiceRecipe : "") + (found.CleanVoice ? SequenceReviewRenderer.VoiceCleanerRecipe : "") +
        (found.Music ? SequenceReviewRenderer.MusicRecipe : "") + (found.FullRange ? SequenceReviewRenderer.FullRangeRecipe : "") +
        (found.Color ? SequenceGrades.Recipe : "") + (found.Log ? SequenceGrades.LogRecipe : "") + (found.Masks ? SequenceMasks.Recipe : "") +
        (found.Person ? PersonCut.Recipe : "") + (found.Film ? SequenceEffects.Recipe : "") + (found.Pieces ? SequenceReviewRenderer.PiecesRecipe : "");

    /// <summary>The programs and the networks that made the result.</summary>
    /// <param name="machine">What the FFmpeg and the ffprobe of this machine say of themselves.</param>
    internal static string Tools(SequenceReviewUses uses, Found found, string machine, string? detector) => string.Join('\n', new[]
        { machine, uses.Measure, found.CleanVoice ? VoiceCleaner.Sha256 : null, found.Person || uses.Person ? PersonCut.WeightsSha256 : null, detector }.OfType<string>());

    private static string Signature(Guid projectId, Guid revisionId, SequenceReviewInputs inputs, SequenceReviewSpec spec) =>
        Hash(SequenceReviewJson.Write(new { projectId, revisionId, inputs, spec }));
    internal static string Hash(string value) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(value)));
    internal static async Task<string> HashAsync(Stream stream, CancellationToken ct) => Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    internal static async Task<SequenceReviewArtifact> DescribeArtifactAsync(string path, string name, string type, CancellationToken ct)
    {
        await using var stream = File.OpenRead(path);
        if (stream.Length == 0) throw new InvalidDataException("O artefato de revisão está vazio.");
        return new(name, type, stream.Length, await HashAsync(stream, ct));
    }

    private static void Confirm(SequenceReviewWork work, SequenceReviewReceipt result, string status)
    {
        work.Signature = result.Signature;
        work.ResultJson = SequenceReviewJson.Write(result);
        work.CacheStatus = status;
    }

    private static Task<SequenceReviewWork?> FindRequestAsync(AppDbContext db, Guid revisionId, Guid requestId, CancellationToken ct) =>
        db.SequenceReviewWorks.AsNoTracking().Include(w => w.Job).SingleOrDefaultAsync(w => w.RevisionId == revisionId && w.RequestId == requestId, ct);
    private static async Task<SequenceReviewWork> FindAsync(AppDbContext db, Guid projectId, Guid revisionId, Guid jobId, CancellationToken ct) =>
        await db.SequenceReviewWorks.AsNoTracking().Include(w => w.Job)
            .SingleOrDefaultAsync(w => w.JobId == jobId && w.RevisionId == revisionId && w.Job.ProjectId == projectId, ct)
        ?? throw new KeyNotFoundException("Pedido de revisão de mídia não encontrado.");

    private static SequenceReviewJob Replay(SequenceReviewWork previous, string specJson) =>
        previous.SpecJson == specJson ? ToDto(previous) : throw new SequenceConflictException("Este requestId já pertence a outro pedido de mídia.");
    private static SequenceReviewJob ToDto(SequenceReviewWork work) =>
        new(work.JobId, work.RevisionId, work.Job.Status, work.Job.Progress, work.Job.ErrorMessage,
            SequenceReviewJson.Read<SequenceReviewSpec>(work.SpecJson),
            work.Job.Status == JobStatus.Completed && work.ResultJson is not null
                ? SequenceReviewJson.Read<SequenceReviewReceipt>(work.ResultJson) : null,
            work.CacheStatus == "reused", work.CacheStatus);

    private sealed record Reference(SequenceDocument Document, string Hash);
}
