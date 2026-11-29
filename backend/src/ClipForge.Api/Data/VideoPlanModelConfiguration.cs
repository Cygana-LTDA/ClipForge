using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class VideoPlanModelConfiguration
{
    public static void Configure(ModelBuilder model)
    {
        var plans = model.Entity<VideoPlan>().ToTable("VideoPlans");
        plans.HasMany(plan => plan.Revisions).WithOne().HasForeignKey(revision => revision.VideoPlanId)
            .OnDelete(DeleteBehavior.Restrict);
        plans.HasOne(plan => plan.Link).WithOne().HasForeignKey<VideoPlanProductionLink>(link => link.VideoPlanId)
            .OnDelete(DeleteBehavior.Restrict);

        var revisions = model.Entity<VideoPlanRevision>().ToTable("VideoPlanRevisions");
        revisions.HasIndex(revision => new { revision.VideoPlanId, revision.Number }).IsUnique();
        revisions.HasIndex(revision => new { revision.Status, revision.SeriesKey, revision.TargetDate });
        revisions.HasAlternateKey(revision => new { revision.VideoPlanId, revision.Id });
        revisions.HasOne<Opportunity>().WithMany().HasForeignKey(revision => revision.OpportunityId)
            .OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne(revision => revision.ThemeReview).WithOne()
            .HasForeignKey<VideoPlanThemeReview>(review => review.VideoPlanRevisionId).OnDelete(DeleteBehavior.Restrict);

        var reviews = model.Entity<VideoPlanThemeReview>().ToTable("VideoPlanThemeReviews");
        reviews.HasKey(review => review.VideoPlanRevisionId);

        var links = model.Entity<VideoPlanProductionLink>().ToTable("VideoPlanProductionLinks");
        links.HasKey(link => link.VideoPlanId);
        links.HasIndex(link => link.ProductionProjectId).IsUnique();
        links.HasOne<ProductionProject>().WithOne().HasForeignKey<VideoPlanProductionLink>(link => link.ProductionProjectId)
            .OnDelete(DeleteBehavior.Restrict);
        // The relationship also checks plan identity, so a handoff cannot cite another plan's revision.
        links.HasOne<VideoPlanRevision>().WithMany()
            .HasForeignKey(link => new { link.VideoPlanId, link.VideoPlanRevisionId })
            .HasPrincipalKey(revision => new { revision.VideoPlanId, revision.Id }).OnDelete(DeleteBehavior.Restrict);

        var operations = model.Entity<VideoPlanOperation>().ToTable("VideoPlanOperations");
        operations.HasIndex(operation => operation.IdempotencyKey).IsUnique();
        operations.HasIndex(operation => new { operation.VideoPlanId, operation.Id });
        operations.HasOne<VideoPlanRevision>().WithMany()
            .HasForeignKey(operation => new { operation.VideoPlanId, operation.RevisionId })
            .HasPrincipalKey(revision => new { revision.VideoPlanId, revision.Id }).OnDelete(DeleteBehavior.Restrict);
    }
}
