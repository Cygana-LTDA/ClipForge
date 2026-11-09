using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

public sealed class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<Project> Projects => Set<Project>();
    public DbSet<Clip> Clips => Set<Clip>();
    public DbSet<Job> Jobs => Set<Job>();
    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<Project>().HasMany(p => p.Clips).WithOne(c => c.Project).HasForeignKey(c => c.ProjectId).OnDelete(DeleteBehavior.Cascade);
        model.Entity<Project>().Property(p => p.Name).HasMaxLength(200);
        model.Entity<Clip>().Property(c => c.Title).HasMaxLength(200);
        model.Entity<Job>().HasIndex(j => new { j.Status, j.CreatedAt });
    }
}
