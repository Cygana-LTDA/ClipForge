using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

public sealed class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<Project> Projects => Set<Project>();
    public DbSet<Clip> Clips => Set<Clip>();
    public DbSet<Job> Jobs => Set<Job>();
    public DbSet<TranscriptRevision> TranscriptRevisions => Set<TranscriptRevision>();
    public DbSet<Creator> Creators => Set<Creator>();
    public DbSet<MonitoredChannel> MonitoredChannels => Set<MonitoredChannel>();
    public DbSet<DiscoveredMedia> DiscoveredMedia => Set<DiscoveredMedia>();
    public DbSet<DiscoveryPoll> DiscoveryPolls => Set<DiscoveryPoll>();
    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<Project>().HasMany(p => p.Clips).WithOne(c => c.Project).HasForeignKey(c => c.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().HasMany(p => p.TranscriptRevisions).WithOne(r => r.Project).HasForeignKey(r => r.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().Property(p => p.Name).HasMaxLength(200);
        model.Entity<Project>().Property(p => p.ExternalProvider).HasMaxLength(30);
        model.Entity<Project>().Property(p => p.ExternalMediaId).HasMaxLength(200);
        model.Entity<Project>().HasIndex(p => new { p.ExternalProvider, p.ExternalMediaId }).IsUnique().HasFilter("\"ExternalMediaId\" IS NOT NULL");
        model.Entity<Clip>().Property(c => c.Title).HasMaxLength(200);
        model.Entity<Job>().HasIndex(j => new { j.Status, j.CreatedAt });
        model.Entity<TranscriptRevision>().Property(r => r.ContentHash).HasMaxLength(64);
        model.Entity<TranscriptRevision>().Property(r => r.SourceFingerprint).HasMaxLength(64);
        model.Entity<TranscriptRevision>().Property(r => r.Language).HasMaxLength(20);
        model.Entity<TranscriptRevision>().Property(r => r.Model).HasMaxLength(100);
        model.Entity<TranscriptRevision>().Property(r => r.IncompatibilityReason).HasMaxLength(500);
        model.Entity<TranscriptRevision>().HasIndex(r => new { r.ProjectId, r.IsCurrent }).IsUnique().HasFilter("\"IsCurrent\" = 1");
        model.Entity<Creator>().Property(c => c.Name).HasMaxLength(200);
        model.Entity<Creator>().HasMany(c => c.Channels).WithOne(c => c.Creator).HasForeignKey(c => c.CreatorId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<MonitoredChannel>().Property(c => c.Provider).HasMaxLength(30);
        model.Entity<MonitoredChannel>().Property(c => c.ExternalChannelId).HasMaxLength(200);
        model.Entity<MonitoredChannel>().Property(c => c.Name).HasMaxLength(200);
        model.Entity<MonitoredChannel>().Property(c => c.LastError).HasMaxLength(1000);
        model.Entity<MonitoredChannel>().HasIndex(c => new { c.Provider, c.ExternalChannelId }).IsUnique();
        model.Entity<MonitoredChannel>().HasIndex(c => new { c.IsActive, c.NextPollAt });
        model.Entity<MonitoredChannel>().HasMany(c => c.Media).WithOne(m => m.MonitoredChannel).HasForeignKey(m => m.MonitoredChannelId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<MonitoredChannel>().HasMany(c => c.Polls).WithOne(p => p.MonitoredChannel).HasForeignKey(p => p.MonitoredChannelId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<DiscoveredMedia>().Property(m => m.Provider).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().Property(m => m.ExternalMediaId).HasMaxLength(200);
        model.Entity<DiscoveredMedia>().Property(m => m.Title).HasMaxLength(500);
        model.Entity<DiscoveredMedia>().Property(m => m.MediaType).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().Property(m => m.LiveStatus).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().Property(m => m.EditorialState).HasMaxLength(30);
        model.Entity<DiscoveredMedia>().HasIndex(m => new { m.Provider, m.ExternalMediaId }).IsUnique();
        model.Entity<DiscoveredMedia>().HasIndex(m => new { m.EditorialState, m.Priority });
        model.Entity<DiscoveredMedia>().HasOne(m => m.Project).WithMany().HasForeignKey(m => m.ProjectId).OnDelete(DeleteBehavior.SetNull);
        model.Entity<DiscoveredMedia>().HasOne(m => m.LastJob).WithMany().HasForeignKey(m => m.LastJobId).OnDelete(DeleteBehavior.SetNull);
        model.Entity<DiscoveryPoll>().Property(p => p.Source).HasMaxLength(30);
        model.Entity<DiscoveryPoll>().Property(p => p.Status).HasMaxLength(30);
        model.Entity<DiscoveryPoll>().Property(p => p.ErrorMessage).HasMaxLength(1000);
        model.Entity<DiscoveryPoll>().HasIndex(p => new { p.MonitoredChannelId, p.StartedAt });
    }
}
