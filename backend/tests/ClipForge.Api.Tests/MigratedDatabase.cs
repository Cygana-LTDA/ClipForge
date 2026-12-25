using ClipForge.Api.Data;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>An empty database with every migration applied once per test class. Each test starts from its own copy, because the
/// migrations take longer than most of the tests that need them.</summary>
public sealed class MigratedDatabase : IAsyncLifetime
{
    private readonly DirectoryInfo folder = Directory.CreateTempSubdirectory("clipforge-migrated-");
    private string File => Path.Combine(folder.FullName, "clipforge.db");

    public async Task InitializeAsync()
    {
        var connection = new SqliteConnectionStringBuilder { DataSource = File, Pooling = false };
        await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        await db.Database.MigrateAsync();
        // The copy takes one file only, so nothing may be left in the write-ahead log.
        await db.Database.ExecuteSqlRawAsync("PRAGMA wal_checkpoint(TRUNCATE)");
    }

    public void CopyTo(string path)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        System.IO.File.Copy(File, path);
    }

    public Task DisposeAsync()
    {
        folder.Delete(recursive: true);
        return Task.CompletedTask;
    }
}
