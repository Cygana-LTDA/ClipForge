using ClipForge.Api.Models;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

internal static class VisualAssetModelConfiguration
{
    public static void Configure(ModelBuilder model)
    {
        var assets = model.Entity<VisualAsset>().ToTable("VisualAssets");
        assets.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        assets.HasIndex(row => new { row.ProductionProjectId, row.Sha256 });
        assets.Property(row => row.Title).HasMaxLength(200);
        assets.Property(row => row.Creator).HasMaxLength(200);
        assets.Property(row => row.Kind).HasMaxLength(10);
        assets.Property(row => row.Provider).HasMaxLength(10);
        assets.Property(row => row.Sha256).HasMaxLength(64);
        assets.Property(row => row.Extension).HasMaxLength(6);

        var selections = model.Entity<VisualSceneSelection>().ToTable("VisualSceneSelections");
        selections.HasOne<EnglishScriptRevision>().WithMany().HasForeignKey(row => row.ScriptRevisionId).OnDelete(DeleteBehavior.Restrict);
        selections.HasOne<VisualAsset>().WithMany().HasForeignKey(row => row.AssetId).OnDelete(DeleteBehavior.Restrict);
        selections.HasIndex(row => new { row.ScriptRevisionId, row.SceneId, row.Number }).IsUnique();
        selections.Property(row => row.Reason).HasMaxLength(1000);

        var operations = model.Entity<VisualAssetOperation>().ToTable("VisualAssetOperations");
        operations.HasKey(row => row.IdempotencyKey);
        operations.HasOne<ProductionProject>().WithMany().HasForeignKey(row => row.ProductionProjectId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<VisualAsset>().WithMany().HasForeignKey(row => row.AssetId).OnDelete(DeleteBehavior.Restrict);
        operations.HasOne<VisualSceneSelection>().WithMany().HasForeignKey(row => row.SelectionId).OnDelete(DeleteBehavior.Restrict);
        operations.Property(row => row.IdempotencyKey).HasMaxLength(128);
        operations.Property(row => row.Fingerprint).HasMaxLength(64);
        operations.Property(row => row.Action).HasMaxLength(24);
        operations.Property(row => row.RequestId).HasMaxLength(128);
        operations.Property(row => row.AgentRunId).HasMaxLength(128);
        operations.Property(row => row.Skill).HasMaxLength(128);
        operations.Property(row => row.SkillVersion).HasMaxLength(128);

        model.Entity<VisualAssetSearchCache>().ToTable("VisualAssetSearchCache").Property(row => row.Id).HasMaxLength(64);
    }
}
