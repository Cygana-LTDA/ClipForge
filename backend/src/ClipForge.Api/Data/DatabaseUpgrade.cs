using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Data;

/// <summary>
/// Applies the pending migrations at startup. An existing database is first copied to <c>database/backups/</c> through
/// SQLite's online backup, which includes what is still in the WAL, and the copy must pass <c>integrity_check</c>. Without
/// a verified copy nothing is migrated (docs/index.html#dados).
/// </summary>
internal static class DatabaseUpgrade
{
    internal static async Task<string?> ApplyAsync(AppDbContext db, DateTimeOffset now, CancellationToken ct)
    {
        var path = Path.GetFullPath(db.Database.GetDbConnection().DataSource);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        string? backup = null;
        if (File.Exists(path) && (await db.Database.GetAppliedMigrationsAsync(ct)).Any()
            && (await db.Database.GetPendingMigrationsAsync(ct)).FirstOrDefault() is { } next)
            backup = await BackUpAsync(path, next, now, ct);
        await db.Database.MigrateAsync(ct);
        return backup;
    }

    private static async Task<string> BackUpAsync(string path, string migration, DateTimeOffset now, CancellationToken ct)
    {
        var folder = Path.Combine(Path.GetDirectoryName(path)!, "backups");
        Directory.CreateDirectory(folder);
        var target = Path.Combine(folder, $"{Path.GetFileNameWithoutExtension(path)}-before-{migration}-{now:yyyyMMdd-HHmmss}.db");
        var partial = target + ".partial";
        try
        {
            await using (var source = Open(path, SqliteOpenMode.ReadWrite))
            await using (var copy = Open(partial, SqliteOpenMode.ReadWriteCreate))
            {
                await source.OpenAsync(ct);
                await copy.OpenAsync(ct);
                source.BackupDatabase(copy);
                await using var check = copy.CreateCommand();
                check.CommandText = "PRAGMA integrity_check";
                if (await check.ExecuteScalarAsync(ct) is not "ok")
                    throw new InvalidDataException("A cópia do banco não passou na verificação de integridade. O banco não foi migrado.");
                // A copy that keeps the WAL mode of the source would need its -wal and -shm files next to it.
                check.CommandText = "PRAGMA journal_mode = DELETE";
                await check.ExecuteScalarAsync(ct);
            }
            // Never replaces an earlier backup: a name clash stops the startup instead.
            File.Move(partial, target, overwrite: false);
            return target;
        }
        finally { File.Delete(partial); }
    }

    private static SqliteConnection Open(string path, SqliteOpenMode mode) =>
        new(new SqliteConnectionStringBuilder { DataSource = path, Mode = mode, Pooling = false }.ToString());
}
