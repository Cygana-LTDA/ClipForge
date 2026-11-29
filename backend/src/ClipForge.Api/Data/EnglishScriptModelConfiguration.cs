using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class EnglishScriptModelConfiguration
{
    public static void Configure(ModelBuilder model)
    {
        var revisions = model.Entity<EnglishScriptRevision>().ToTable("EnglishScriptRevisions");
        revisions.HasIndex(row => new { row.ProductionProjectId, row.Number }).IsUnique();
        revisions.Property(row => row.DocumentSha256).HasMaxLength(64);
        revisions.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId)
            .OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne<ProductionRevision>().WithMany().HasForeignKey(row => row.BriefRevisionId)
            .OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne<ResearchDossierRevision>().WithMany().HasForeignKey(row => row.ResearchRevisionId)
            .OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne(row => row.Review).WithOne().HasForeignKey<EnglishScriptReview>(row => row.EnglishScriptRevisionId)
            .OnDelete(DeleteBehavior.Restrict);

        var reviews = model.Entity<EnglishScriptReview>().ToTable("EnglishScriptReviews");
        reviews.HasKey(row => row.EnglishScriptRevisionId);
        reviews.Property(row => row.Decision).HasMaxLength(20);
        reviews.Property(row => row.Reason).HasMaxLength(1000);

        var operations = model.Entity<EnglishScriptOperation>().ToTable("EnglishScriptOperations");
        operations.HasIndex(row => row.IdempotencyKey).IsUnique();
        operations.HasOne<EnglishScriptRevision>().WithMany().HasForeignKey(row => row.RevisionId)
            .OnDelete(DeleteBehavior.Restrict);
        operations.Property(row => row.IdempotencyKey).HasMaxLength(128);
        operations.Property(row => row.Fingerprint).HasMaxLength(64);
        operations.Property(row => row.Action).HasMaxLength(30);
        operations.Property(row => row.RequestId).HasMaxLength(128);
        operations.Property(row => row.AgentRunId).HasMaxLength(128);
        operations.Property(row => row.Skill).HasMaxLength(128);
        operations.Property(row => row.SkillVersion).HasMaxLength(128);
        operations.Property(row => row.Reason).HasMaxLength(1000);
    }
}
