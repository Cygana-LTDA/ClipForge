using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class ResearchDossierModelConfiguration
{
    public static void Configure(ModelBuilder model)
    {
        var revisions = model.Entity<ResearchDossierRevision>().ToTable("ResearchDossierRevisions");
        revisions.HasIndex(revision => new { revision.ProductionProjectId, revision.Number }).IsUnique();
        revisions.HasAlternateKey(revision => new { revision.ProductionProjectId, revision.Id });
        revisions.HasOne<ProductionProject>().WithMany().HasForeignKey(revision => revision.ProductionProjectId)
            .OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne<ProductionRevision>().WithMany().HasForeignKey(revision => revision.BriefRevisionId)
            .OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne(revision => revision.Review).WithOne()
            .HasForeignKey<ResearchDossierReview>(review => review.ResearchRevisionId).OnDelete(DeleteBehavior.Restrict);
        model.Entity<ResearchDossierReview>().ToTable("ResearchDossierReviews").HasKey(item => item.ResearchRevisionId);

        var operations = model.Entity<ResearchDossierOperation>().ToTable("ResearchDossierOperations");
        operations.HasIndex(item => item.IdempotencyKey).IsUnique();
        operations.HasIndex(item => new { item.ProductionProjectId, item.Id });
        operations.HasOne<ResearchDossierRevision>().WithMany()
            .HasForeignKey(item => new { item.ProductionProjectId, item.RevisionId })
            .HasPrincipalKey(revision => new { revision.ProductionProjectId, revision.Id }).OnDelete(DeleteBehavior.Restrict);
    }
}
