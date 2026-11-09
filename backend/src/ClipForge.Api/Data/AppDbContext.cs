using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

public sealed class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<Project> Projects => Set<Project>();
    public DbSet<Clip> Clips => Set<Clip>();
    public DbSet<Job> Jobs => Set<Job>();
    public DbSet<TranscriptRevision> TranscriptRevisions => Set<TranscriptRevision>();
    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<Project>().HasMany(p => p.Clips).WithOne(c => c.Project).HasForeignKey(c => c.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().HasMany(p => p.TranscriptRevisions).WithOne(r => r.Project).HasForeignKey(r => r.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().Property(p => p.Name).HasMaxLength(200);
        model.Entity<Clip>().Property(c => c.Title).HasMaxLength(200);
        model.Entity<Job>().HasIndex(j => new { j.Status, j.CreatedAt });
        model.Entity<TranscriptRevision>().Property(r => r.ContentHash).HasMaxLength(64);
        model.Entity<TranscriptRevision>().Property(r => r.SourceFingerprint).HasMaxLength(64);
        model.Entity<TranscriptRevision>().Property(r => r.Language).HasMaxLength(20);
        model.Entity<TranscriptRevision>().Property(r => r.Model).HasMaxLength(100);
        model.Entity<TranscriptRevision>().Property(r => r.IncompatibilityReason).HasMaxLength(500);
        model.Entity<TranscriptRevision>().HasIndex(r => new { r.ProjectId, r.IsCurrent }).IsUnique().HasFilter("\"IsCurrent\" = 1");
    }
}
