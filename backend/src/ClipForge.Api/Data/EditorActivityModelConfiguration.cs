using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class EditorActivityModelConfiguration
{
    internal static void Configure(ModelBuilder model)
    {
        var session = model.Entity<EditorActivitySessionRow>().ToTable("EditorActivitySessions");
        session.HasKey(row => row.Id);
        session.Property(row => row.Surface).HasMaxLength(20);
        // Deleting a project takes its activity along: the events have no meaning without the revisions they name.
        session.HasOne<Project>().WithMany().HasForeignKey(row => row.ProjectId).OnDelete(DeleteBehavior.Cascade);
        session.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Cascade);

        var item = model.Entity<EditorActivityEventRow>().ToTable("EditorActivityEvents");
        item.HasKey(row => new { row.SessionId, row.Sequence });
        item.Property(row => row.Kind).HasMaxLength(20);
        item.Property(row => row.Command).HasMaxLength(40);
        item.HasOne<EditorActivitySessionRow>().WithMany().HasForeignKey(row => row.SessionId).OnDelete(DeleteBehavior.Cascade);
    }
}
