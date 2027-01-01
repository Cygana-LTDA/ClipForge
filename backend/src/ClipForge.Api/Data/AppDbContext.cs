using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

public sealed class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<Project> Projects => Set<Project>();
    public DbSet<Clip> Clips => Set<Clip>();
    public DbSet<Job> Jobs => Set<Job>();
    public DbSet<TranscriptRevision> TranscriptRevisions => Set<TranscriptRevision>();
    public DbSet<Creator> Creators => Set<Creator>();
    public DbSet<MonitoredChannel> MonitoredChannels => Set<MonitoredChannel>();
    public DbSet<DiscoveredMedia> DiscoveredMedia => Set<DiscoveredMedia>();
    public DbSet<DiscoveryPoll> DiscoveryPolls => Set<DiscoveryPoll>();
    public DbSet<AnalysisRun> AnalysisRuns => Set<AnalysisRun>();
    public DbSet<AnalysisChunk> AnalysisChunks => Set<AnalysisChunk>();
    public DbSet<AnalysisInferenceAttempt> AnalysisInferenceAttempts => Set<AnalysisInferenceAttempt>();
    public DbSet<ClipCandidate> ClipCandidates => Set<ClipCandidate>();
    public DbSet<CandidateReviewEvent> CandidateReviewEvents => Set<CandidateReviewEvent>();
    public DbSet<EditorialQualityEvaluation> EditorialQualityEvaluations => Set<EditorialQualityEvaluation>();
    public DbSet<EditRevision> EditRevisions => Set<EditRevision>();
    public DbSet<EditingSequence> EditingSequences => Set<EditingSequence>();
    public DbSet<EditingSequenceRevision> EditingSequenceRevisions => Set<EditingSequenceRevision>();
    public DbSet<SequenceReviewWork> SequenceReviewWorks => Set<SequenceReviewWork>();
    public DbSet<SequenceAlertDecision> SequenceAlertDecisions => Set<SequenceAlertDecision>();
    public DbSet<SequenceAccountVariant> SequenceAccountVariants => Set<SequenceAccountVariant>();
    public DbSet<SourceRetention> SourceRetentions => Set<SourceRetention>();
    public DbSet<PerformanceImportBatch> PerformanceImportBatches => Set<PerformanceImportBatch>();
    public DbSet<ClipPerformanceObservation> ClipPerformanceObservations => Set<ClipPerformanceObservation>();
    public DbSet<ProductionProject> ProductionProjects => Set<ProductionProject>();
    public DbSet<ProductionRevision> ProductionRevisions => Set<ProductionRevision>();
    public DbSet<ProductionRevisionReview> ProductionRevisionReviews => Set<ProductionRevisionReview>();
    public DbSet<ProductionOperation> ProductionOperations => Set<ProductionOperation>();

    protected override void OnModelCreating(ModelBuilder model)
    {
        ProductionModelConfiguration.Configure(model);
        OpportunityModelConfiguration.Configure(model);
        VideoPlanModelConfiguration.Configure(model);
        ResearchDossierModelConfiguration.Configure(model);
        EnglishScriptModelConfiguration.Configure(model);
        NarrationModelConfiguration.Configure(model);
        VisualAssetModelConfiguration.Configure(model);
        TimelineModelConfiguration.Configure(model);
        PublicationModelConfiguration.Configure(model);
        VerticalAdModelConfiguration.Configure(model);
        EditorActivityModelConfiguration.Configure(model);
        model.Entity<EditingSequence>().HasOne<Project>().WithMany().HasForeignKey(s => s.ProjectId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<EditingSequence>().HasIndex(s => s.ProjectId).IsUnique();
        model.Entity<EditingSequence>().HasMany(s => s.Revisions).WithOne().HasForeignKey(r => r.SequenceId)
            .OnDelete(DeleteBehavior.Cascade);
        // Parent and current IDs are checked within the sequence transaction. Keeping the current
        // pointer separate from the FK graph lets a project's history cascade without a cycle.
        model.Entity<EditingSequenceRevision>().HasIndex(r => new { r.SequenceId, r.Number }).IsUnique();
        model.Entity<EditingSequenceRevision>().HasIndex(r => new { r.SequenceId, r.RequestId }).IsUnique();
        model.Entity<EditingSequenceRevision>().Property(r => r.Name).HasMaxLength(120);
        model.Entity<EditingSequenceRevision>().Property(r => r.Client).HasMaxLength(20);
        model.Entity<SequenceReviewWork>().HasKey(w => w.JobId);
        model.Entity<SequenceReviewWork>().HasOne(w => w.Job).WithOne().HasForeignKey<SequenceReviewWork>(w => w.JobId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<SequenceReviewWork>().HasOne<EditingSequenceRevision>().WithMany().HasForeignKey(w => w.RevisionId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<SequenceReviewWork>().HasIndex(w => new { w.RevisionId, w.RequestId }).IsUnique();
        model.Entity<SequenceReviewWork>().HasIndex(w => new { w.RevisionId, w.Signature });
        model.Entity<SequenceAlertDecision>().HasKey(d => new { d.RevisionId, d.Signature, d.AlertId, d.Version });
        model.Entity<SequenceAlertDecision>().HasIndex(d => new { d.RevisionId, d.Signature, d.AlertId, d.RequestId }).IsUnique();
        model.Entity<SequenceAlertDecision>().HasOne<EditingSequenceRevision>().WithMany().HasForeignKey(d => d.RevisionId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<SequenceAccountVariant>().HasOne<EditingSequenceRevision>().WithMany().HasForeignKey(v => v.RevisionId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<SequenceAccountVariant>().HasIndex(v => new { v.ProjectId, v.RequestId }).IsUnique();
        model.Entity<SequenceAccountVariant>().HasIndex(v => new { v.RevisionId, v.CreatedAtUtcTicks });
        model.Entity<SourceRetention>().HasOne<Project>().WithMany().HasForeignKey(r => r.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<SourceRetention>().HasOne<Job>().WithMany().HasForeignKey(r => r.JobId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<SourceRetention>().HasIndex(r => r.ProjectId);
        model.Entity<SourceRetention>().HasIndex(r => r.JobId).IsUnique();
        model.Entity<Project>().HasMany(p => p.Clips).WithOne(c => c.Project).HasForeignKey(c => c.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().HasMany(p => p.TranscriptRevisions).WithOne(r => r.Project).HasForeignKey(r => r.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().Property(p => p.Name).HasMaxLength(200);
        model.Entity<Project>().Property(p => p.TranscriptNamesJson).HasMaxLength(2000);
        model.Entity<Project>().Property(p => p.ExternalProvider).HasMaxLength(30);
        model.Entity<Project>().Property(p => p.ExternalMediaId).HasMaxLength(200);
        model.Entity<Project>().HasIndex(p => new { p.ExternalProvider, p.ExternalMediaId }).IsUnique().HasFilter("\"ExternalMediaId\" IS NOT NULL");
        model.Entity<Clip>().Property(c => c.Title).HasMaxLength(200);
        model.Entity<Clip>().Property(c => c.Description).HasMaxLength(1000);
        model.Entity<Clip>().Property(c => c.CaptionStyle).HasMaxLength(30);
        model.Entity<Clip>().Property(c => c.CaptionStyleOptionsJson).HasMaxLength(1000);
        model.Entity<Clip>().Property(c => c.AppearanceJson).HasMaxLength(300);
        model.Entity<Clip>().Property(c => c.ProductionKey).HasMaxLength(64);
        model.Entity<Clip>().HasIndex(c => new { c.ProjectId, c.SequenceNumber }).IsUnique();
        model.Entity<Clip>().HasIndex(c => c.ProductionKey).IsUnique().HasFilter("\"ProductionKey\" IS NOT NULL");
        model.Entity<Clip>().HasMany(c => c.EditRevisions).WithOne(r => r.Clip).HasForeignKey(r => r.ClipId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<Clip>().HasOne(c => c.CurrentEditRevision).WithMany().HasForeignKey(c => c.CurrentEditRevisionId)
            .OnDelete(DeleteBehavior.SetNull);
        model.Entity<EditRevision>().HasOne(r => r.ParentRevision).WithMany().HasForeignKey(r => r.ParentRevisionId)
            .OnDelete(DeleteBehavior.Restrict);
        model.Entity<EditRevision>().HasIndex(r => new { r.ClipId, r.RevisionNumber }).IsUnique();
        model.Entity<EditRevision>().HasIndex(r => new { r.ClipId, r.ParentRevisionId });
        model.Entity<EditRevision>().Property(r => r.Client).HasMaxLength(20);
        model.Entity<PerformanceImportBatch>().Property(b => b.Provider).HasMaxLength(50);
        model.Entity<PerformanceImportBatch>().Property(b => b.AccountReference).HasMaxLength(200);
        model.Entity<PerformanceImportBatch>().Property(b => b.AuthorizationReference).HasMaxLength(500);
        model.Entity<PerformanceImportBatch>().Property(b => b.Fingerprint).HasMaxLength(64);
        model.Entity<PerformanceImportBatch>().HasIndex(b => b.Fingerprint).IsUnique();
        model.Entity<PerformanceImportBatch>().HasMany(b => b.Observations).WithOne(o => o.PerformanceImportBatch)
            .HasForeignKey(o => o.PerformanceImportBatchId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<ClipPerformanceObservation>().HasOne(o => o.Clip).WithMany().HasForeignKey(o => o.ClipId)
            .OnDelete(DeleteBehavior.Cascade);
        model.Entity<ClipPerformanceObservation>().Property(o => o.CampaignId).HasMaxLength(200);
        model.Entity<ClipPerformanceObservation>().Property(o => o.AssetId).HasMaxLength(200);
        model.Entity<ClipPerformanceObservation>().Property(o => o.Currency).HasMaxLength(3);
        model.Entity<ClipPerformanceObservation>().HasIndex(o => new { o.ClipId, o.ObservedAt });
        model.Entity<Job>().HasIndex(j => new { j.Status, j.CreatedAt });
        model.Entity<TranscriptRevision>().Property(r => r.ContentHash).HasMaxLength(64);
        model.Entity<TranscriptRevision>().Property(r => r.SourceFingerprint).HasMaxLength(64);
        model.Entity<TranscriptRevision>().Property(r => r.Language).HasMaxLength(20);
        model.Entity<TranscriptRevision>().Property(r => r.Model).HasMaxLength(100);
        model.Entity<TranscriptRevision>().Property(r => r.IncompatibilityReason).HasMaxLength(500);
        model.Entity<TranscriptRevision>().HasIndex(r => new { r.ProjectId, r.IsCurrent }).IsUnique().HasFilter("\"IsCurrent\" = 1");
        model.Entity<Creator>().Property(c => c.Name).HasMaxLength(200);
        model.Entity<Creator>().HasMany(c => c.Channels).WithOne(c => c.Creator).HasForeignKey(c => c.CreatorId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<MonitoredChannel>().Property(c => c.Provider).HasMaxLength(30);
        model.Entity<MonitoredChannel>().Property(c => c.ExternalChannelId).HasMaxLength(200);
        model.Entity<MonitoredChannel>().Property(c => c.Name).HasMaxLength(200);
        model.Entity<MonitoredChannel>().Property(c => c.LastError).HasMaxLength(1000);
        model.Entity<MonitoredChannel>().HasIndex(c => new { c.Provider, c.ExternalChannelId }).IsUnique();
        model.Entity<MonitoredChannel>().HasIndex(c => new { c.IsActive, c.NextPollAt });
        model.Entity<MonitoredChannel>().HasMany(c => c.Media).WithOne(m => m.MonitoredChannel).HasForeignKey(m => m.MonitoredChannelId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<MonitoredChannel>().HasMany(c => c.Polls).WithOne(p => p.MonitoredChannel).HasForeignKey(p => p.MonitoredChannelId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<DiscoveredMedia>().Property(m => m.Provider).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().Property(m => m.ExternalMediaId).HasMaxLength(200);
        model.Entity<DiscoveredMedia>().Property(m => m.Title).HasMaxLength(500);
        model.Entity<DiscoveredMedia>().Property(m => m.MediaType).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().Property(m => m.LiveStatus).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().Property(m => m.EditorialState).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().HasIndex(m => new { m.Provider, m.ExternalMediaId }).IsUnique();
        model.Entity<DiscoveredMedia>().HasIndex(m => new { m.EditorialState, m.Priority });
        model.Entity<DiscoveredMedia>().HasOne(m => m.Project).WithMany().HasForeignKey(m => m.ProjectId).OnDelete(DeleteBehavior.SetNull);
        model.Entity<DiscoveredMedia>().HasOne(m => m.LastJob).WithMany().HasForeignKey(m => m.LastJobId).OnDelete(DeleteBehavior.SetNull);
        model.Entity<DiscoveryPoll>().Property(p => p.Source).HasMaxLength(30);
        model.Entity<DiscoveryPoll>().Property(p => p.Status).HasMaxLength(30);
        model.Entity<DiscoveryPoll>().Property(p => p.ErrorMessage).HasMaxLength(1000);
        model.Entity<DiscoveryPoll>().HasIndex(p => new { p.MonitoredChannelId, p.StartedAt });

        model.Entity<AnalysisRun>().HasOne(r => r.Project).WithMany(p => p.AnalysisRuns).HasForeignKey(r => r.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<AnalysisRun>().HasOne(r => r.TranscriptRevision).WithMany(r => r.AnalysisRuns).HasForeignKey(r => r.TranscriptRevisionId).OnDelete(DeleteBehavior.Restrict);
        model.Entity<AnalysisRun>().HasMany(r => r.Chunks).WithOne(c => c.AnalysisRun).HasForeignKey(c => c.AnalysisRunId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<AnalysisRun>().HasMany(r => r.Candidates).WithOne(c => c.AnalysisRun).HasForeignKey(c => c.AnalysisRunId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<AnalysisRun>().Property(r => r.Status).HasMaxLength(30);
        model.Entity<AnalysisRun>().Property(r => r.Provider).HasMaxLength(50);
        model.Entity<AnalysisRun>().Property(r => r.Model).HasMaxLength(150);
        model.Entity<AnalysisRun>().Property(r => r.PromptVersion).HasMaxLength(100);
        model.Entity<AnalysisRun>().Property(r => r.RubricVersion).HasMaxLength(100);
        model.Entity<AnalysisRun>().Property(r => r.ContentType).HasMaxLength(50);
        model.Entity<AnalysisRun>().Property(r => r.EffectiveContentType).HasMaxLength(50);
        model.Entity<AnalysisRun>().Property(r => r.ContentTypeSource).HasMaxLength(30);
        model.Entity<AnalysisRun>().Property(r => r.RankingPolicyVersion).HasMaxLength(100);
        model.Entity<AnalysisRun>().Property(r => r.RankingRubricVersion).HasMaxLength(100);
        model.Entity<AnalysisRun>().Property(r => r.ObjectiveSignalVersion).HasMaxLength(100);
        model.Entity<AnalysisRun>().Property(r => r.RankingPolicyFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.AudioSignalStatus).HasMaxLength(30);
        model.Entity<AnalysisRun>().Property(r => r.AudioSignalError).HasMaxLength(1000);
        model.Entity<AnalysisRun>().Property(r => r.TranscriptFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.PromptFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.ModelFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.ChunkingFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.ConfigurationFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.AnalysisFingerprint).HasMaxLength(64);
        model.Entity<AnalysisRun>().Property(r => r.RawResponsePolicy).HasMaxLength(50);
        model.Entity<AnalysisRun>().Property(r => r.ErrorMessage).HasMaxLength(2000);
        model.Entity<AnalysisRun>().Property(r => r.StageTimingsJson).HasMaxLength(4000);
        model.Entity<AnalysisRun>().HasIndex(r => r.AnalysisFingerprint).IsUnique();
        model.Entity<AnalysisRun>().HasIndex(r => new { r.ProjectId, r.CreatedAt });

        model.Entity<AnalysisChunk>().Property(c => c.Status).HasMaxLength(30);
        model.Entity<AnalysisChunk>().Property(c => c.Checksum).HasMaxLength(64);
        model.Entity<AnalysisChunk>().Property(c => c.ErrorMessage).HasMaxLength(2000);
        model.Entity<AnalysisChunk>().HasIndex(c => new { c.AnalysisRunId, c.WindowIndex }).IsUnique();
        model.Entity<AnalysisChunk>().HasMany(c => c.InferenceAttempts).WithOne(a => a.AnalysisChunk)
            .HasForeignKey(a => a.AnalysisChunkId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<AnalysisInferenceAttempt>().Property(a => a.Kind).HasMaxLength(30);
        model.Entity<AnalysisInferenceAttempt>().Property(a => a.DoneReason).HasMaxLength(50);
        model.Entity<AnalysisInferenceAttempt>().HasIndex(a => new { a.AnalysisChunkId, a.Attempt }).IsUnique();

        model.Entity<ClipCandidate>().HasOne(c => c.TranscriptRevision).WithMany().HasForeignKey(c => c.TranscriptRevisionId).OnDelete(DeleteBehavior.Restrict);
        model.Entity<ClipCandidate>().HasOne(c => c.PromotedClip).WithMany().HasForeignKey(c => c.PromotedClipId).OnDelete(DeleteBehavior.SetNull);
        model.Entity<ClipCandidate>().Property(c => c.Title).HasMaxLength(120);
        model.Entity<ClipCandidate>().Property(c => c.Hook).HasMaxLength(400);
        model.Entity<ClipCandidate>().Property(c => c.Justification).HasMaxLength(500);
        model.Entity<ClipCandidate>().Property(c => c.NarrativeRecipe).HasMaxLength(30);
        model.Entity<ClipCandidate>().Property(c => c.RankingState).HasMaxLength(30);
        model.Entity<ClipCandidate>().Property(c => c.RankingPolicyVersion).HasMaxLength(100);
        model.Entity<ClipCandidate>().Property(c => c.RankingPolicyFingerprint).HasMaxLength(64);
        model.Entity<ClipCandidate>().Property(c => c.DeduplicationState).HasMaxLength(30);
        model.Entity<ClipCandidate>().Property(c => c.DeduplicationReason).HasMaxLength(200);
        model.Entity<ClipCandidate>().Property(c => c.ReviewState).HasMaxLength(30);
        model.Entity<ClipCandidate>().HasIndex(c => new { c.AnalysisRunId, c.SourceChunkIndex, c.SourceCandidateIndex }).IsUnique();
        model.Entity<ClipCandidate>().HasIndex(c => c.PromotedClipId).IsUnique().HasFilter("\"PromotedClipId\" IS NOT NULL");
        model.Entity<ClipCandidate>().HasIndex(c => new { c.AnalysisRunId, c.DeduplicationState });
        model.Entity<ClipCandidate>().HasIndex(c => new { c.AnalysisRunId, c.RankingState, c.RankingPosition });

        model.Entity<CandidateReviewEvent>().HasOne(e => e.ClipCandidate).WithMany(c => c.ReviewEvents)
            .HasForeignKey(e => e.ClipCandidateId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<CandidateReviewEvent>().Property(e => e.PreviousState).HasMaxLength(30);
        model.Entity<CandidateReviewEvent>().Property(e => e.NewState).HasMaxLength(30);
        model.Entity<CandidateReviewEvent>().HasIndex(e => new { e.ClipCandidateId, e.CreatedAt });

        model.Entity<EditorialQualityEvaluation>().HasOne(e => e.ClipCandidate).WithMany(c => c.QualityEvaluations)
            .HasForeignKey(e => e.ClipCandidateId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<EditorialQualityEvaluation>().Property(e => e.Cohort).HasMaxLength(100);
        model.Entity<EditorialQualityEvaluation>().Property(e => e.Evaluator).HasMaxLength(100);
        model.Entity<EditorialQualityEvaluation>().Property(e => e.RedundancyState).HasMaxLength(20);
        model.Entity<EditorialQualityEvaluation>().Property(e => e.Notes).HasMaxLength(2000);
        model.Entity<EditorialQualityEvaluation>().HasIndex(e => new { e.Cohort, e.ClipCandidateId, e.Evaluator, e.CreatedAt });

        model.Entity<Job>().HasIndex(j => j.AnalysisRunId).IsUnique().HasFilter("\"AnalysisRunId\" IS NOT NULL");
        model.Entity<Job>().HasIndex(j => j.EditRevisionId);
        model.Entity<Job>().Property(j => j.StageTimingsJson).HasMaxLength(4000);
    }
}
