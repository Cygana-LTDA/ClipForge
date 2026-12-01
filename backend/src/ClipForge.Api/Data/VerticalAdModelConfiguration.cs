using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class VerticalAdModelConfiguration
{
    internal static void Configure(ModelBuilder model)
    {
        var work = model.Entity<VerticalAdMusicWork>().ToTable("VerticalAdMusicWorks");
        work.HasKey(row => row.JobId);
        work.HasOne(row => row.Job).WithOne().HasForeignKey<VerticalAdMusicWork>(row => row.JobId).OnDelete(DeleteBehavior.Restrict);
        work.Property(row => row.Slug).HasMaxLength(100);
        work.Property(row => row.EditRelativePath).HasMaxLength(1000);
        work.Property(row => row.WorkRelativePath).HasMaxLength(1000);
        work.Property(row => row.TrackId).HasMaxLength(200);
        work.Property(row => row.DropOn).HasMaxLength(200);
        work.Property(row => row.OutputName).HasMaxLength(180);
        work.Property(row => row.OutputRelativePath).HasMaxLength(1200);
        work.Property(row => row.IdempotencyKey).HasMaxLength(128);
        work.Property(row => row.Fingerprint).HasMaxLength(64);
        work.Property(row => row.OutputSha256).HasMaxLength(64);
        work.HasIndex(row => row.IdempotencyKey).IsUnique();
        work.HasIndex(row => new { row.Slug, row.CreatedAt });
        work.HasIndex(row => row.OutputRelativePath);
    }
}
