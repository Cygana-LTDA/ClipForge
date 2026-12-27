using System.Data.Common;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

public sealed partial class SequenceReviewService
{
    // The steps are classes inside this one, and those do not see the parameters of its constructor.
    private SequenceReviewRenderer Renderer => renderer;
    private SequenceService Sequences => sequences;
    private AppPaths Paths => paths;
    private ILogger Logger => logger;

    /// <summary>
    /// What one kind of check does that the others do not (docs/index.html#revisao-passos). The service reads the revision and the original, looks for
    /// a result that still serves, seals the new one and cleans up, the same way for all. Each kind is a class in the file of its subject, and what
    /// the label says of it is in its row of <see cref="SequenceReviewUses"/>.
    /// </summary>
    /// <remarks>One object for each job: what a kind prepares waits in its own fields.</remarks>
    internal abstract class ReviewSteps
    {
        private static readonly Dictionary<string, Func<ReviewSteps>> All = new(StringComparer.Ordinal)
        {
            ["frame"] = () => new DrawnSteps(),
            ["segment"] = () => new DrawnSteps(),
            ["board"] = () => new DrawnSteps(),
            ["audio"] = () => new DrawnSteps(),
            ["comparison"] = () => new DrawnSteps(),
            ["qc"] = () => new DrawnSteps(),
            ["export"] = () => new ExportSteps(),
            ["perception"] = () => new PerceptionSteps(),
            [SequenceReviewRequest.AudioRecoveryMode] = () => new AudioRecoverySteps(),
            [SequenceReviewRequest.TextLegibilityMode] = () => new TextLegibilitySteps(),
            [SequenceReviewRequest.ReframingMode] = () => new ReframingSteps(),
            [SequenceReviewRequest.AudioLevelMode] = () => new AudioLevelSteps(),
            [SequenceReviewRequest.PauseMode] = () => new PauseSteps(),
            [SequenceReviewRequest.VoiceComparisonMode] = () => new VoiceComparisonSteps(),
            [Color.SequenceColorPreview.SourceMode] = () => new ColorSourceSteps(),
            [Color.SequenceMaskReview.FollowMode] = () => new FollowFaceSteps(),
            [Color.SequenceMaskReview.PersonMode] = () => new PersonSteps(),
        };

        internal static IReadOnlyCollection<string> Modes => All.Keys;

        /// <summary>Null for a mode that this version does not know, as in a result kept by another one.</summary>
        internal static ReviewSteps? Find(string mode) => All.GetValueOrDefault(mode)?.Invoke();
        internal static ReviewSteps Of(string mode) => Find(mode) ?? throw new ArgumentException("Modo de revisão desconhecido.");

        /// <summary>From the revision to the sealed result. Only who does not read the original does it in another way.</summary>
        internal virtual Task ProcessAsync(ReviewRun run) => run.Service.ProcessOriginalAsync(run, this);

        /// <summary>The region came with the request, and nobody has to look for a face.</summary>
        internal virtual bool KnowsTheRegion(SequenceReviewSpec spec) => false;

        /// <summary>Before the label: what has to be known to say what the result rests on. Returns the other result it was made from, if any.</summary>
        internal virtual Task<SequenceReviewReceipt?> PrepareAsync(ReviewRun run) => Task.FromResult<SequenceReviewReceipt?>(null);

        /// <summary>The window whose people are cut out before the drawing.</summary>
        internal virtual SequenceReviewSpec PeopleWindow(SequenceReviewSpec spec) => spec;

        /// <summary>The voices that are cleaned and measured: they hear a little of what is around the window.</summary>
        internal virtual (long From, long To, string? Track, string? Item) VoiceWindow(ReviewRun run) =>
            (run.Spec.StartFrame - SequenceReviewRenderer.ContextFrames, run.Spec.EndFrame + SequenceReviewRenderer.ContextFrames, run.Spec.TrackId, run.Spec.ItemId);

        /// <summary>Makes the result in <see cref="ReviewRun.Publish"/>, and says the name and the type of its main file.</summary>
        internal abstract Task<(string Name, string Type)> MakeAsync(ReviewRun run);

        /// <summary>Whether what goes with the main file, already checked, is still whole. A file that is gone or changed throws, as it does for who opens it.</summary>
        internal virtual Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct) => Task.FromResult(true);
    }

    /// <summary>One request while it is answered.</summary>
    internal sealed class ReviewRun(SequenceReviewService service, AppDbContext db, Job job, SequenceReviewWork work, SequenceReviewSpec spec, SequenceReviewUses uses,
        EditingSequenceRevision row, string sealedFolder, string jobScratch, string scratch, CancellationToken ct)
    {
        private bool warned;

        internal SequenceReviewService Service => service;
        internal SequenceReviewRenderer Renderer => service.Renderer;
        internal AppDbContext Db => db;
        internal Guid ProjectId { get; } = job.ProjectId!.Value;
        internal Guid RevisionId => work.RevisionId;
        internal SequenceReviewSpec Spec => spec;
        internal SequenceReviewUses Uses => uses;
        internal EditingSequenceRevision Row => row;
        internal SequenceDocument Document { get; } = SequenceService.ToRevision(row).Document;
        internal string Scratch => scratch;
        internal CancellationToken Ct => ct;

        // What the service read, for who reads the original.
        internal string Source { get; set; } = "";
        internal IReadOnlyDictionary<Guid, EditRevision> Edits { get; set; } = null!;
        internal SequenceRenderPlan Plan { get; set; } = null!;
        internal SequenceRenderPlan? ReferencePlan { get; set; }
        internal Found Found { get; set; } = null!;
        internal ReframeDetector? Detector { get; set; }

        /// <summary>The label, known from <see cref="PublishAsync"/> on, also when a result with it was found.</summary>
        internal string Signature { get; private set; } = "";
        internal string Publish { get; private set; } = "";
        /// <summary>Where the bar is when the preparations end.</summary>
        internal int DrawnFrom { get; set; }

        internal SequenceAssembly Assembly() => SequenceService.AssemblyBasis(Document, Edits, Document.Source.Streams.Any(stream => stream.Kind == "audio"));

        internal async Task<(string Name, string Type)> WriteReportAsync<T>(string name, T report)
        {
            await File.WriteAllTextAsync(Path.Combine(Publish, name), SequenceReviewJson.Write(report), ct);
            return (name, "application/json");
        }

        /// <summary>Shared by the revisions and the modes of the project, so what is heard in one is what goes to the others.</summary>
        internal Task<SequenceRenderPlan> CleanAsync(SequenceRenderPlan side, long from, long to, string? track, string? item) =>
            Renderer.CleanVoicesAsync(side, from, to, track, item, Source,
                service.Paths.SafeUnderRoot(Path.Combine(service.Paths.Project(ProjectId), "sequence-review", "voices")), scratch,
                new ProgressSpan(ProgressAsync, Found.Person ? 30 : ProgressSpan.Prepared, 40).AtAsync, ct);

        /// <summary>Takes a result with the same label that is still whole, or makes one and seals it.</summary>
        internal async Task PublishAsync(SequenceReviewInputs inputs, Func<Task<(string Name, string Type)>> generate)
        {
            var signature = Signature = SequenceReviewService.Signature(ProjectId, work.RevisionId, inputs, spec);
            var candidates = await db.SequenceReviewWorks.AsNoTracking()
                .Where(w => w.RevisionId == work.RevisionId && w.Signature == signature && w.Job.Status == JobStatus.Completed
                    && w.ResultJson != null)
                .Select(w => w.ResultJson!).Distinct().ToListAsync(ct);
            foreach (var cached in candidates.Select(SequenceReviewJson.Read<SequenceReviewReceipt>))
            {
                if (!await service.ValidArtifactAsync(cached, ct)) continue;
                ct.ThrowIfCancellationRequested();
                Scheduling.JobMemoryMeter.NoteReused();
                Confirm(work, cached, "reused");
                return;
            }
            work.Signature = signature;
            job.Progress = Math.Max(job.Progress, 20);
            // Not as in ProgressAsync: what is saved here is also what the video is known by after an interruption.
            await db.SaveChangesAsync(ct);
            try
            {
                Publish = Path.Combine(scratch, "result");
                Directory.CreateDirectory(Publish);
                var (name, type) = await generate();
                var artifact = await DescribeArtifactAsync(Path.Combine(Publish, name), name, type, ct);
                var receipt = new SequenceReviewReceipt("clipforge.sequence-review-result", 1, ProjectId, work.RevisionId, job.Id,
                    signature, inputs, spec, artifact);
                await File.WriteAllTextAsync(Path.Combine(Publish, "receipt.json"), SequenceReviewJson.Write(receipt), ct);
                Directory.CreateDirectory(Path.GetDirectoryName(sealedFolder)!);
                ct.ThrowIfCancellationRequested();
                // Same-volume rename publishes an inseparable receipt and file. The queue commits
                // the work row and Completed together, or recovers this directory after an interruption.
                Directory.Move(Publish, sealedFolder);
                Confirm(work, receipt, candidates.Count == 0 ? "generated" : "replaced_invalid_cache");
            }
            finally { service.RemoveScratch(jobScratch); }
        }

        internal async Task ProgressAsync(int progress)
        {
            // It never goes back: steps with a bar of their own may start before the point where another one ended.
            job.Progress = Math.Max(job.Progress, progress);
            try { await db.SaveChangesAsync(ct); }
            // An hour of drawing is not lost because the bar could not be written: the row stays changed, and the next step writes it. A row that is no longer
            // there is another matter. The end of the job is written by the queue, and that one has to work.
            catch (Exception error) when (error is DbUpdateException and not DbUpdateConcurrencyException or DbException)
            {
                ct.ThrowIfCancellationRequested();
                // One warning for each job: the bar moves many times.
                if (!warned) service.Logger.LogWarning(error, "O progresso do trabalho {JobId} não foi gravado. O trabalho continua.", job.Id);
                warned = true;
            }
        }
    }
}
