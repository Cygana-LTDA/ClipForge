using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class NarrationModelConfiguration
{
    internal static void Configure(ModelBuilder model)
    {
        var profiles = model.Entity<NarrationProfile>().ToTable("NarrationProfiles");
        profiles.HasIndex(row => new { row.ProductionProjectId, row.Number }).IsUnique();
        profiles.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);

        var work = model.Entity<NarrationWork>().ToTable("NarrationWork");
        work.HasKey(row => row.JobId);
        work.HasOne(row => row.Job).WithOne().HasForeignKey<NarrationWork>(row => row.JobId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<EnglishScriptRevision>().WithMany().HasForeignKey(row => row.ScriptRevisionId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<NarrationProfile>().WithMany().HasForeignKey(row => row.ProfileId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<NarrationRevision>().WithMany().HasForeignKey(row => row.ExpectedRevisionId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<NarrationRevision>().WithOne().HasForeignKey<NarrationWork>(row => row.ResultRevisionId).OnDelete(DeleteBehavior.Restrict);

        var revisions = model.Entity<NarrationRevision>().ToTable("NarrationRevisions");
        revisions.HasIndex(row => new { row.ProductionProjectId, row.Number }).IsUnique();
        revisions.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne<EnglishScriptRevision>().WithMany().HasForeignKey(row => row.ScriptRevisionId).OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne<NarrationProfile>().WithMany().HasForeignKey(row => row.ProfileId).OnDelete(DeleteBehavior.Restrict);
        revisions.HasMany(row => row.Segments).WithOne().HasForeignKey(row => row.NarrationRevisionId).OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne(row => row.Review).WithOne()
            .HasForeignKey<NarrationRevisionReview>(row => row.NarrationRevisionId).OnDelete(DeleteBehavior.Restrict);
        model.Entity<NarrationRevisionReview>().ToTable("NarrationRevisionReviews").HasKey(row => row.NarrationRevisionId);

        var segments = model.Entity<NarrationSegment>().ToTable("NarrationSegments");
        segments.HasIndex(row => new { row.NarrationRevisionId, row.ParagraphId }).IsUnique();
        segments.HasIndex(row => new { row.NarrationRevisionId, row.Number }).IsUnique();
        segments.HasIndex(row => row.InputSha256);
        segments.HasOne(row => row.Review).WithOne()
            .HasForeignKey<NarrationSegmentReview>(row => row.SegmentId).OnDelete(DeleteBehavior.Restrict);
        var segmentReviews = model.Entity<NarrationSegmentReview>().ToTable("NarrationSegmentReviews");
        segmentReviews.HasKey(row => row.SegmentId);
        segmentReviews.HasOne<NarrationSegment>().WithMany().HasForeignKey(row => row.InheritedFromSegmentId)
            .OnDelete(DeleteBehavior.Restrict);

        var operations = model.Entity<NarrationOperation>().ToTable("NarrationOperations");
        operations.HasIndex(row => row.IdempotencyKey).IsUnique();
        operations.HasIndex(row => new { row.ProductionProjectId, row.Id });
        operations.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<NarrationRevision>().WithMany().HasForeignKey(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<NarrationSegment>().WithMany().HasForeignKey(row => row.SegmentId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<NarrationWork>().WithMany().HasForeignKey(row => row.JobId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<NarrationProfile>().WithMany().HasForeignKey(row => row.ProfileId).OnDelete(DeleteBehavior.Restrict);
    }
}
