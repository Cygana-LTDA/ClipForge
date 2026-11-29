using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class PublicationModelConfiguration
{
    internal static void Configure(ModelBuilder modelBuilder)
    {
        var revisions = modelBuilder.Entity<PublicationEditorialRevision>().ToTable("PublicationEditorialRevisions");
        revisions.HasIndex(row => new { row.ProductionProjectId, row.Number }).IsUnique();
        revisions.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne<EnglishScriptRevision>().WithMany().HasForeignKey(row => row.ScriptRevisionId).OnDelete(DeleteBehavior.Restrict);
        revisions.HasOne(row => row.Review).WithOne().HasForeignKey<PublicationEditorialReview>(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);

        var reviews = modelBuilder.Entity<PublicationEditorialReview>().ToTable("PublicationEditorialReviews");
        reviews.HasKey(row => row.RevisionId);

        var packages = modelBuilder.Entity<PublicationPackageRecord>().ToTable("PublicationPackages");
        packages.HasIndex(row => new { row.RevisionId, row.OutputId }).IsUnique();
        packages.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        packages.HasOne<PublicationEditorialRevision>().WithMany().HasForeignKey(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);

        var operations = modelBuilder.Entity<PublicationOperation>().ToTable("PublicationOperations");
        operations.HasIndex(row => row.IdempotencyKey).IsUnique();
        operations.HasOne<PublicationEditorialRevision>().WithMany().HasForeignKey(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<PublicationPackageRecord>().WithMany().HasForeignKey(row => row.PackageId).OnDelete(DeleteBehavior.Restrict);
    }
}
