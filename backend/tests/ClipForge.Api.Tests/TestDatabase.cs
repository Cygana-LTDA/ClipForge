using ClipForge.Api.Data;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>The database file of a test, as the services open it. The migrations take longer than most tests, so they run once in the process and
/// <see cref="New"/> starts each database as a copy of the result. A test about an older database opens its file with the constructor and migrates it for real.</summary>
internal sealed class TestDatabase(string path, bool foreignKeys = true, Action<DbContextOptionsBuilder<AppDbContext>>? configure = null)
    : IDbContextFactory<AppDbContext>
{
    private static readonly Lazy<byte[]> Migrated = new(() =>
    {
        using var folder = new TempFolder("clipforge-migrated-");
        var file = System.IO.Path.Combine(folder.Path, "clipforge.db");
        using (var db = new TestDatabase(file).CreateDbContext())
        {
            db.Database.Migrate();
            // The copy takes one file only, so nothing may be left in the write-ahead log.
            db.Database.ExecuteSqlRaw("PRAGMA wal_checkpoint(TRUNCATE)");
        }
        return File.ReadAllBytes(file);
    });

    private readonly DbContextOptions<AppDbContext> options = Options(path, foreignKeys, configure);

    public string Path => path;

    /// <summary>A new empty database with every migration applied. Refuses a file that already exists.</summary>
    public static TestDatabase New(string path, bool foreignKeys = true, Action<DbContextOptionsBuilder<AppDbContext>>? configure = null)
    {
        Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)!);
        using (var file = new FileStream(path, FileMode.CreateNew)) file.Write(Migrated.Value);
        return new(path, foreignKeys, configure);
    }

    public AppDbContext CreateDbContext() => new(options);

    // Without the pool no connection keeps the file open, so the test deletes its folder without closing those of the other tests.
    private static DbContextOptions<AppDbContext> Options(string path, bool foreignKeys, Action<DbContextOptionsBuilder<AppDbContext>>? configure)
    {
        var builder = new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false, ForeignKeys = foreignKeys }.ToString());
        configure?.Invoke(builder);
        return builder.Options;
    }
}
