using System.Data.Common;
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
        // One warning for each job: the bar moves many times.
        var warned = false;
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
        var document = SequenceService.ToRevision(row).Document;
        var uses = SequenceReviewUses.Of(spec.Mode);
        if (spec.AudioLevel is { } level)
        {
            var export = await FindExportAsync(projectId, work.RevisionId, level.ExportJobId, ct);
            var exportPath = ArtifactPath(export);
            await using var movie = await OpenVerifiedFileAsync(exportPath, export.Artifact.Bytes, export.Artifact.Sha256,
                "O MP4 de exportação está ausente ou alterado.", ct);
            // The confirmed export already binds all render dependencies. Measurement must
            // follow those bytes even when the original media is no longer online.
            var heard = Found.In(uses, spec, new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>()), null, pieces: false);
            var audioInputs = export.Inputs with { Recipe = Recipe(uses, document, heard),
                ReferenceSha256 = export.Signature, ReferenceArtifactSha256 = export.Artifact.Sha256,
                ToolsSha256 = Hash(Tools(uses, heard, await renderer.ToolIdentityAsync(ct), null)) };
            await PublishAsync(audioInputs, async (signature, publish) =>
            {
                var report = await renderer.ReviewAudioLevelAsync(spec, document, work.RevisionId,
                    signature, export, exportPath, scratch, publish, Progress, ct, heard.Music);
                movie.Position = 0;
                if (await HashAsync(movie, ct) != export.Artifact.Sha256)
                    throw new SequenceMediaException("O MP4 de exportação foi alterado durante a leitura.");
                return await WriteReportAsync(publish, SequenceReviewRenderer.AudioLevelManifest, report, ct);
            });
            return;
        }

        var project = await db.Projects.AsNoTracking().SingleAsync(p => p.Id == projectId, ct);
        var reference = uses.Reference
            ? await ReadReferenceAsync(db, projectId, row, document, spec.ReferenceRevisionId, ct) : null;
        var editIds = document.Segments.Concat(reference?.Document.Segments ?? []).Select(s => s.EditRevisionId)
            .OfType<Guid>().Distinct().Order().ToArray();
        var edits = await ReadRenderEditsAsync(db, projectId, editIds, ct);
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
        var plan = new SequenceRenderPlan(document, parsed, fonts, visualInputs, graphicsInputs) { Kept = kept?.Ranges, Music = music };
        if (uses.Picture) plan = await renderer.ReadRangeAsync(plan, project.SourcePath, ct, reference?.Document) with
            {
                GradeCache = paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "colors")),
                Luts = await ColorLuts.OpenAsync(luts, new[] { document, reference?.Document }.OfType<SequenceDocument>().SelectMany(SequenceGrades.Of), ct)
            };
        var referencePlan = reference is null ? null : plan with { Document = reference.Document };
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
        var divided = renderer.InPieces(document, spec);
        var found = Found.In(uses, spec, plan, referencePlan, divided);
        var detector = uses.Detector ? await renderer.ReframeDetectorAsync(spec.Mode == SequenceReviewRequest.ReframingMode && spec.ReframeRegion is not null && spec.FollowPerson != true, ct) : null;
        var tools = Tools(uses, found, await renderer.ToolIdentityAsync(ct), detector?.Identity);
        SequenceReviewReceipt? perception = null;
        SequencePausePlan? pausePlan = null;
        SequenceRenderPlan? pauseProposed = null;
        if (spec.Pause is { } pause)
        {
            var (report, receipt) = await LoadPerceptionAsync(projectId, work.RevisionId, pause.PerceptionJobId, ct);
            var alert = FindAlert(report, pause.AlertId);
            var segment = SequencePause.SelectSegment(document, report, alert);
            var transcript = await sequences.LoadPinnedWordsAsync(db, document.Source, segment.Transcript!, ct);
            var assembly = SequenceService.AssemblyBasis(document, edits, document.Source.Streams.Any(stream => stream.Kind == "audio"));
            pausePlan = SequencePause.Plan(document, assembly, report, alert, pause, transcript, work.RevisionId);
            var proposed = SequenceAssembler.Apply(assembly, pausePlan.Operations, true,
                new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), ct);
            pauseProposed = plan with { Document = SequenceAssembler.Project(document, document.Name, proposed) };
            perception = receipt;
        }
        var inputs = new SequenceReviewInputs(Recipe(uses, document, found), Hash(row.DocumentJson), actualHash,
            editIds.Select(id => new SequenceDependency(id, Hash(edits[id].DocumentJson))).ToArray(),
            document.Segments.Concat(reference?.Document.Segments ?? []).Select(s => s.Transcript).OfType<SequenceTranscript>()
                .Select(t => new SequenceDependency(t.RevisionId, t.ContentHash)).Distinct().OrderBy(t => t.Id).ToArray(),
            reference?.Hash ?? perception?.Signature, Hash(tools),
            hasText ? FontEnvironment(fonts.Digests()) : null, perception?.Artifact.Sha256,
            visual.Length == 0 && graphics.Length == 0 && music is null ? null : visual.Select(item => new SequenceVisualDependency(item.Asset.Id, item.Asset.Media.Sha256))
                .Concat(graphics.Select(item => new SequenceVisualDependency($"graphics:{item.Overlay.RenderJobId:N}", item.Overlay.Sha256)))
                .Concat(music is null ? [] : [new SequenceVisualDependency($"music:{document.Assembly!.Music!.AssetId}", music.Media.Sha256)])
                .Distinct().OrderBy(asset => asset.Id, StringComparer.Ordinal).ToArray());
        await PublishAsync(inputs, async (signature, publish) =>
        {
            string name, type;
            // Each preparation that this request has takes an equal part of the bar, so that the second does not stand where the first ended.
            var cutting = new ProgressSpan(Progress, ProgressSpan.Prepared, found.CleanVoice ? 30 : 40);
            var drawnFrom = found.Person || found.CleanVoice ? 40 : ProgressSpan.Prepared;
            // Only the picture of a whole stretch pays for looking at the file. The pixels are the same with or without it, so
            // it stays out of the signature.
            if (uses.Picture) plan = await renderer.ReadPictureAsync(plan, spec, project.SourcePath, ct);
            if (found.Person)
            {
                // The evidence of a reframing shows the whole composition, whatever was asked about.
                var window = spec.Mode == SequenceReviewRequest.ReframingMode ? spec with { TrackId = null, ItemId = null } : spec;
                plan = await renderer.CutPeopleAsync(plan, one =>
                {
                    foreach (var side in new[] { one, referencePlan is null ? null : one with { Document = referencePlan.Document } }.OfType<SequenceRenderPlan>())
                        side.Compile(project.SourcePath, window, "", video: true, audio: false, measure: false, image: false, wave: false, [], grades: new List<GradeFile>());
                }, project.SourcePath, PersonCut.Folder(paths, projectId), scratch, make: true, cutting.AtAsync, ct);
                if (referencePlan is not null) referencePlan = referencePlan with { People = plan.People };
            }
            if (found.Voice)
            {
                // The pause has its own window. The others hear a little of what is around theirs.
                var (from, to, track, item) = spec.Mode == SequenceReviewRequest.PauseMode ? (0, document.DurationFrames, null, null)
                    : (spec.StartFrame - SequenceReviewRenderer.ContextFrames, spec.EndFrame + SequenceReviewRenderer.ContextFrames,
                        spec.TrackId, spec.ItemId);
                plan = await CleanAsync(plan, from, to, track, item);
                plan = await renderer.MeasureVoicesAsync(plan, from, to, track, item, project.SourcePath, scratch, ct);
                // The same numbers on both sides: a cut in a pause is not a change of treatment.
                if (pauseProposed is not null)
                    pauseProposed = await CleanAsync(pauseProposed with { VoiceLevels = plan.VoiceLevels }, 0, pauseProposed.Document.DurationFrames, null, null);
            }
            if (spec.Mode == "perception")
            {
                name = "percepcao.json";
                type = "application/json";
                var report = await renderer.PerceiveAsync(plan, spec, work.RevisionId, signature, project.SourcePath,
                    scratch, publish, Progress, ct);
                await File.WriteAllTextAsync(Path.Combine(publish, name), SequenceReviewJson.Write(report), ct);
            }
            else if (spec.Mode == SequenceMaskReview.FollowMode)
                (name, type) = await WriteReportAsync(publish, SequenceMaskReview.FollowFile, await renderer.FollowFaceAsync(plan, spec, detector!, project.SourcePath, scratch,
                    share => Progress(20 + (int)(75 * share)), ct), ct);
            else if (spec.Mode == SequenceMaskReview.PersonMode)
                (name, type) = await WriteReportAsync(publish, SequenceMaskReview.PersonFile, await colorFrames.CutPersonAsync(plan with { Recording = await renderer.RecordingAsync(plan, project.SourcePath, ct) },
                    spec, project.SourcePath, PersonCut.Folder(paths, projectId), scratch, share => Progress(20 + (int)(75 * share)), ct), ct);
            else if (detector is not null)
            {
                name = "reenquadramento.json";
                type = "application/json";
                var assembly = SequenceService.AssemblyBasis(document, edits, document.Source.Streams.Any(stream => stream.Kind == "audio"));
                var report = await renderer.ReframeAsync(plan, assembly, spec, detector, work.RevisionId, signature,
                    project.SourcePath, scratch, publish, Progress, ct, spec.PersonFraming);
                await File.WriteAllTextAsync(Path.Combine(publish, name), SequenceReviewJson.Write(report), ct);
            }
            else if (spec.Mode == SequenceReviewRequest.TextLegibilityMode)
            {
                name = "legibilidade.json";
                type = "application/json";
                var report = await renderer.MeasureTextAsync(plan, spec, work.RevisionId, signature, scratch, Progress, ct);
                await File.WriteAllTextAsync(Path.Combine(publish, name), SequenceReviewJson.Write(report), ct);
            }
            else if (spec.Mode == SequenceReviewRequest.AudioRecoveryMode)
            {
                name = "recuperacao-de-audio.json";
                type = "application/json";
                var report = await renderer.RecoverAudioAsync(plan, spec, work.RevisionId, signature, project.SourcePath,
                    scratch, publish, Progress, ct);
                await File.WriteAllTextAsync(Path.Combine(publish, name), SequenceReviewJson.Write(report), ct);
            }
            else if (spec.Mode == SequenceReviewRequest.VoiceComparisonMode)
            {
                var report = await renderer.CompareVoiceAsync(plan, spec, work.RevisionId, signature, project.SourcePath, scratch, publish, Progress, ct);
                (name, type) = await WriteReportAsync(publish, SequenceReviewRenderer.VoiceComparisonManifest, report, ct);
            }
            else if (pausePlan is not null)
            {
                var report = await renderer.ComparePauseAsync(plan, pauseProposed!, spec, pausePlan, perception!,
                    work.RevisionId, signature, project.SourcePath, scratch, publish, Progress, ct);
                (name, type) = await WriteReportAsync(publish, SequencePause.Manifest, report, ct);
            }
            else
            {
                (name, type) = spec.Mode == SequenceColorPreview.SourceMode ? await colorFrames.ColorSourceAsync(plan, spec, project.SourcePath, scratch,
                        new ProgressSpan(Progress, drawnFrom, ProgressSpan.Drawn).AtAsync, ct)
                    : divided ? await ExportPiecesAsync(signature, drawnFrom)
                    : await renderer.RenderAsync(plan, referencePlan, spec, project.SourcePath, scratch, Progress, ct, drawnFrom);
                File.Move(Path.Combine(scratch, name), Path.Combine(publish, name));
            }
            try
            {
                source.Position = 0;
                if (await HashAsync(source, ct) != fileHash)
                    throw new SequenceMediaException("O original foi alterado durante a leitura.");
                await visualInputs.RecheckAsync(ct);
                await graphicsInputs.RecheckAsync(ct);
                if (music is not null) await music.RecheckAsync(ct);
            }
            catch (SequenceMediaException) when (divided)
            {
                // Nobody knows which pieces read the file as it was.
                RemoveScratch(PiecesFolder(projectId, signature));
                throw;
            }
            return (name, type);
        });
        // Only once the video is sealed: until then the pieces are the work that an interruption would lose.
        if (divided) RemoveScratch(PiecesFolder(projectId, work.Signature!));

        async Task<(string Name, string Type)> ExportPiecesAsync(string signature, int drawnFrom)
        {
            var folder = PiecesFolder(projectId, signature);
            SequencePieces.RemoveOld(Path.GetDirectoryName(folder)!, folder, DateTimeOffset.UtcNow, RemoveScratch);
            try
            {
                return await renderer.ExportPiecesAsync(plan, spec, project.SourcePath, scratch, new(folder), Progress, ct, drawnFrom);
            }
            catch (Exception error) when (error is SequenceDiskException or InvalidDataException ||
                error is ProcessFailedException or IOException && renderer.FreeBytes(scratch) < DiskFullBytes)
            {
                // A full disk gets its space back, and a video that failed its check is not joined again from the same pieces.
                RemoveScratch(folder);
                if (error is SequenceDiskException or InvalidDataException) throw;
                throw new SequenceDiskException("O disco encheu durante a exportação. Libere espaço e peça de novo.");
            }
        }

        // Shared by the revisions and the modes of the project, so what is heard in one is what goes to the others.
        Task<SequenceRenderPlan> CleanAsync(SequenceRenderPlan side, long from, long to, string? track, string? item) =>
            renderer.CleanVoicesAsync(side, from, to, track, item, project.SourcePath,
                paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "voices")), scratch,
                new ProgressSpan(Progress, found.Person ? 30 : ProgressSpan.Prepared, 40).AtAsync, ct);

        async Task PublishAsync(SequenceReviewInputs executionInputs, Func<string, string, Task<(string Name, string Type)>> generate)
        {
            var signature = Signature(projectId, work.RevisionId, executionInputs, spec);
            var candidates = await db.SequenceReviewWorks.AsNoTracking()
                .Where(w => w.RevisionId == work.RevisionId && w.Signature == signature && w.Job.Status == JobStatus.Completed
                    && w.ResultJson != null)
                .Select(w => w.ResultJson!).Distinct().ToListAsync(ct);
            foreach (var cached in candidates.Select(SequenceReviewJson.Read<SequenceReviewReceipt>))
            {
                if (!await ValidArtifactAsync(cached, ct)) continue;
                ct.ThrowIfCancellationRequested();
                Scheduling.JobMemoryMeter.NoteReused();
                Confirm(work, cached, "reused");
                return;
            }
            work.Signature = signature;
            job.Progress = Math.Max(job.Progress, 20);
            // Not as in Progress: what is saved here is also what the video is known by after an interruption.
            await db.SaveChangesAsync(ct);
            try
            {
                var publish = Path.Combine(scratch, "result");
                Directory.CreateDirectory(publish);
                var (name, type) = await generate(signature, publish);
                var artifact = await DescribeArtifactAsync(Path.Combine(publish, name), name, type, ct);
                var receipt = new SequenceReviewReceipt("clipforge.sequence-review-result", 1, projectId, work.RevisionId, job.Id,
                    signature, executionInputs, spec, artifact);
                await File.WriteAllTextAsync(Path.Combine(publish, "receipt.json"), SequenceReviewJson.Write(receipt), ct);
                Directory.CreateDirectory(Path.GetDirectoryName(sealedFolder)!);
                ct.ThrowIfCancellationRequested();
                // Same-volume rename publishes an inseparable receipt and file. The queue commits
                // the work row and Completed together, or recovers this directory after an interruption.
                Directory.Move(publish, sealedFolder);
                Confirm(work, receipt, candidates.Count == 0 ? "generated" : "replaced_invalid_cache");
            }
            finally { RemoveScratch(jobScratch); }
        }

        async Task Progress(int progress)
        {
            // It never goes back: steps with a bar of their own may start before the point where another one ended.
            job.Progress = Math.Max(job.Progress, progress);
            try { await db.SaveChangesAsync(ct); }
            // An hour of drawing is not lost because the bar could not be written: the row stays changed, and the next step writes it. A row that is no longer
            // there is another matter. The end of the job is written by the queue, and that one has to work.
            catch (Exception error) when (error is DbUpdateException and not DbUpdateConcurrencyException or DbException)
            {
                ct.ThrowIfCancellationRequested();
                if (!warned) logger.LogWarning(error, "O progresso do trabalho {JobId} não foi gravado. O trabalho continua.", job.Id);
                warned = true;
            }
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
            if (receipt.Spec.Mode == SequenceMaskReview.PersonMode && !await PersonCut.StillThereAsync(file, PersonCut.Folder(paths, receipt.ProjectId), ct)) return false;
            if (receipt.Spec.Mode == "perception")
            {
                var report = await ReadPerceptionReportAsync(file, receipt, ct);
                foreach (var evidence in report.Frames)
                    await using (await OpenEvidenceAsync(receipt, evidence, ct)) { }
            }
            else if (receipt.Spec.Mode == SequenceReviewRequest.AudioRecoveryMode)
            {
                var report = await ReadAudioRecoveryAsync(file, receipt, ct);
                await using (await OpenRecoveryWaveAsync(receipt, report.Before, ct)) { }
                await using (await OpenRecoveryWaveAsync(receipt, report.After, ct)) { }
            }
            else if (receipt.Spec.Mode == SequenceReviewRequest.VoiceComparisonMode)
            {
                var report = await ReadVoiceComparisonAsync(file, receipt, ct);
                await using (await OpenRecoveryWaveAsync(receipt, report.Before, ct)) { }
                await using (await OpenRecoveryWaveAsync(receipt, report.After, ct)) { }
            }
            else if (receipt.Spec.Mode == SequenceReviewRequest.ReframingMode)
            {
                var report = await ReadReframeReportAsync(file, receipt, ct);
                foreach (var evidence in report.Evidence)
                {
                    await using (await OpenReframeImageAsync(receipt, evidence.Frame, "current", evidence.Current, ct)) { }
                    if (evidence.Source is { } source)
                        await using (await OpenReframeImageAsync(receipt, evidence.Frame, "source", source, ct)) { }
                    if (evidence.Proposed is { } proposed)
                        await using (await OpenReframeImageAsync(receipt, evidence.Frame, "proposed", proposed, ct)) { }
                }
            }
            else if (receipt.Spec.Mode is SequenceReviewRequest.AudioLevelMode or SequenceReviewRequest.PauseMode)
            {
                var artifacts = await ReadAudioFinishingArtifactsAsync(file, receipt, ct);
                foreach (var artifact in artifacts.Values)
                    await using (await OpenAudioFinishingFileAsync(receipt, artifact, ct)) { }
            }
            return true;
        }
        catch (IOException) { return false; }
        catch (SequenceMediaException) { return false; }
    }

    private string ResultFolder(Guid projectId, Guid jobId) =>
        paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "results", jobId.ToString("N")));

    private string PiecesFolder(Guid projectId, string signature) =>
        paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "sequence-review", "pieces", signature));

    // FFmpeg gives up when a write fails, with less than one block free. This is far above that and far below what an export needs.
    private const long DiskFullBytes = 50_000_000;

    /// <summary>Deletes the pieces of an export that the user cancelled. An application that closes or a failure leaves them to be
    /// resumed, and so does another export of the same thing that is still in the queue.</summary>
    internal async Task DiscardPiecesAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        if (job is not { Kind: JobKinds.SequenceReview, ProjectId: { } projectId }) return;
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
