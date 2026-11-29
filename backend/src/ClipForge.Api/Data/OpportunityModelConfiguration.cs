using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class OpportunityModelConfiguration
{
    public static void Configure(ModelBuilder model)
    {
        var opportunities = model.Entity<Opportunity>().ToTable("Opportunities");
        opportunities.Property(row => row.Fingerprint).HasMaxLength(64);
        opportunities.Property(row => row.Source).HasMaxLength(20);
        opportunities.Property(row => row.Status).HasMaxLength(20);
        opportunities.Property(row => row.Term).HasMaxLength(200);
        opportunities.Property(row => row.NormalizedTerm).HasMaxLength(500);
        opportunities.Property(row => row.Region).HasMaxLength(6);
        opportunities.Property(row => row.Language).HasMaxLength(32);
        opportunities.Property(row => row.DecisionReason).HasMaxLength(1000);
        opportunities.HasIndex(row => row.Fingerprint).IsUnique();
        opportunities.HasIndex(row => new { row.Status, row.Source, row.Region, row.Language });
        opportunities.HasMany(row => row.Observations).WithOne().HasForeignKey(row => row.OpportunityId)
            .OnDelete(DeleteBehavior.Restrict);

        var observations = model.Entity<OpportunityObservation>().ToTable("OpportunityObservations");
        observations.Property(row => row.Fingerprint).HasMaxLength(64);
        observations.Property(row => row.SourceReference).HasMaxLength(1000);
        observations.Property(row => row.PayloadSha256).HasMaxLength(64);
        observations.Property(row => row.Currency).HasMaxLength(3);
        observations.HasIndex(row => row.Fingerprint).IsUnique();
        observations.HasIndex(row => new { row.OpportunityId, row.ObservedAtMs, row.RecordedAtMs });

        var operations = model.Entity<OpportunityOperation>().ToTable("OpportunityOperations");
        operations.HasKey(row => row.IdempotencyKey);
        operations.Property(row => row.IdempotencyKey).HasMaxLength(128);
        operations.Property(row => row.Fingerprint).HasMaxLength(64);
        operations.Property(row => row.Action).HasMaxLength(20);
        operations.Property(row => row.RequestId).HasMaxLength(128);
        operations.Property(row => row.AgentRunId).HasMaxLength(128);
        operations.Property(row => row.Skill).HasMaxLength(128);
        operations.Property(row => row.SkillVersion).HasMaxLength(128);
        operations.HasOne<Opportunity>().WithMany().HasForeignKey(row => row.OpportunityId).OnDelete(DeleteBehavior.Restrict);
    }
}
