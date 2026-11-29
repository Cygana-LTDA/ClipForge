using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class TimelineModelConfiguration
{
    internal static void Configure(ModelBuilder model)
    {
        var revision = model.Entity<TimelineRevision>().ToTable("TimelineRevisions");
        revision.HasIndex(row => new { row.ProductionProjectId, row.Number }).IsUnique();
        revision.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        revision.HasOne<NarrationRevision>().WithMany().HasForeignKey(row => row.NarrationRevisionId).OnDelete(DeleteBehavior.Restrict);
        revision.HasOne<EnglishScriptRevision>().WithMany().HasForeignKey(row => row.ScriptRevisionId).OnDelete(DeleteBehavior.Restrict);

        var output = model.Entity<TimelineOutput>().ToTable("TimelineOutputs");
        output.HasIndex(row => new { row.RevisionId, row.Mode }).IsUnique();
        output.HasOne<TimelineRevision>().WithMany().HasForeignKey(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);
        output.HasOne(row => row.Review).WithOne().HasForeignKey<TimelineOutputReview>(row => row.OutputId).OnDelete(DeleteBehavior.Restrict);
        model.Entity<TimelineOutputReview>().ToTable("TimelineOutputReviews").HasKey(row => row.OutputId);

        var work = model.Entity<TimelineWork>().ToTable("TimelineWorks");
        work.HasKey(row => row.JobId);
        work.HasOne(row => row.Job).WithOne().HasForeignKey<TimelineWork>(row => row.JobId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<TimelineRevision>().WithMany().HasForeignKey(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);
        work.HasOne<TimelineOutput>().WithMany().HasForeignKey(row => row.OutputId).OnDelete(DeleteBehavior.Restrict);

        var music = model.Entity<TimelineMusicAsset>().ToTable("TimelineMusicAssets");
        music.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);

        var operations = model.Entity<TimelineOperation>().ToTable("TimelineOperations");
        operations.HasIndex(row => row.IdempotencyKey).IsUnique();
        operations.HasIndex(row => new { row.ProductionProjectId, row.Id });
        operations.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<TimelineRevision>().WithMany().HasForeignKey(row => row.RevisionId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<TimelineWork>().WithMany().HasForeignKey(row => row.JobId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<TimelineOutput>().WithMany().HasForeignKey(row => row.OutputId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<TimelineMusicAsset>().WithMany().HasForeignKey(row => row.MusicId).OnDelete(DeleteBehavior.Restrict);
    }
}
