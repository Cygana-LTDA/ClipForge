using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class ProductionModelConfiguration
{
    public static void Configure(ModelBuilder model)
    {
        var projects = model.Entity<ProductionProject>();
        projects.Property(project => project.Status).HasMaxLength(20);
        projects.HasMany(project => project.Revisions).WithOne()
            .HasForeignKey(revision => revision.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);

        var revisions = model.Entity<ProductionRevision>();
        revisions.HasIndex(revision => new { revision.ProductionProjectId, revision.Number }).IsUnique();
        revisions.Property(revision => revision.Title).HasMaxLength(160);
        revisions.Property(revision => revision.Language).HasMaxLength(10);
        revisions.Property(revision => revision.Audience).HasMaxLength(400);
        revisions.Property(revision => revision.Format).HasMaxLength(10);
        revisions.Property(revision => revision.ArtifactSha256).HasMaxLength(64);
        revisions.HasOne(revision => revision.Review).WithOne()
            .HasForeignKey<ProductionRevisionReview>(review => review.ProductionRevisionId).OnDelete(DeleteBehavior.Restrict);

        var reviews = model.Entity<ProductionRevisionReview>();
        reviews.HasKey(review => review.ProductionRevisionId);
        reviews.Property(review => review.Decision).HasMaxLength(20);

        var operations = model.Entity<ProductionOperation>();
        operations.HasOne<ProductionProject>().WithMany().HasForeignKey(operation => operation.ProductionProjectId)
            .OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<ProductionRevision>().WithMany().HasForeignKey(operation => operation.RevisionId)
            .OnDelete(DeleteBehavior.Restrict);
        operations.HasIndex(operation => operation.IdempotencyKey).IsUnique();
        operations.HasIndex(operation => new { operation.ProductionProjectId, operation.Id });
        operations.Property(operation => operation.IdempotencyKey).HasMaxLength(128);
        operations.Property(operation => operation.Fingerprint).HasMaxLength(64);
        operations.Property(operation => operation.Action).HasMaxLength(30);
        operations.Property(operation => operation.RequestId).HasMaxLength(128);
        operations.Property(operation => operation.AgentRunId).HasMaxLength(128);
        operations.Property(operation => operation.Skill).HasMaxLength(128);
        operations.Property(operation => operation.SkillVersion).HasMaxLength(128);
        operations.Property(operation => operation.Reason).HasMaxLength(1000);
    }
}
