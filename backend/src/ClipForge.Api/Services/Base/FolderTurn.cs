using ClipForge.Api.Services.Scheduling;

namespace ClipForge.Api.Services.Base;

/// <summary>
/// One at a time in the files of a folder, also with two ClipForges open on the same data (docs/index.html#dados-dois-clipforge). The turn between programs is a
/// lock of the operating system on an empty file beside them: when a program dies, its lock goes with it, and the file that stays means nothing.
/// </summary>
/// <param name="place">The file of the lock. Whoever holds one turn may take another, always in the same order.</param>
/// <param name="busy">What to say when another program did not leave in time. It is an answer of the area, 409: who asked may ask again.</param>
internal sealed class FolderTurn(string place, Func<Exception> busy)
{
    /// <summary>What is protected takes far less than a second. More than this is a program that stopped with the turn in its hand.</summary>
    internal static readonly TimeSpan Usual = TimeSpan.FromSeconds(5);
    internal TimeSpan Patience { get; init; } = Usual;
    internal TimeProvider Clock { get; init; } = TimeProvider.System;
    // The lock of the system is asked for again and again. Inside this program the turn is given in order, without asking.
    private readonly SemaphoreSlim inside = new(1, 1);

    /// <exception cref="Exception">The one of <c>busy</c>: another program did not leave in time.</exception>
    internal Task<IDisposable> TakeAsync(CancellationToken ct) => TakeAsync(makesFolder: true, Patience, ct);

    /// <summary>For who only reads: asking for what is not here makes no folder.</summary>
    internal Task<IDisposable> TakeToReadAsync(CancellationToken ct) => TakeAsync(makesFolder: false, Patience, ct);

    /// <summary>For work in the background, that nobody waits for and that would lose what it did: it waits as long as the other program takes.</summary>
    internal Task<IDisposable> TakeHoweverLongAsync(CancellationToken ct) => TakeAsync(makesFolder: false, Timeout.InfiniteTimeSpan, ct);

    private async Task<IDisposable> TakeAsync(bool makesFolder, TimeSpan patience, CancellationToken ct)
    {
        // From the arrival: behind a program that stopped, those who wait here give up together, and not one after the other.
        using var limit = new CancellationTokenSource(patience, Clock);
        using var either = CancellationTokenSource.CreateLinkedTokenSource(limit.Token, ct);
        FileStream? held = null;
        var entered = false;
        try
        {
            await inside.WaitAsync(either.Token);
            entered = true;
            if (makesFolder) Directory.CreateDirectory(Path.GetDirectoryName(place)!);
            else if (!Directory.Exists(Path.GetDirectoryName(place))) return new Turn(null, inside);
            held = FileLocks.OpenForLock(place);
            while (!FileLocks.TryLockExclusive(held)) await Task.Delay(15, either.Token);
            return new Turn(held, inside);
        }
        catch (Exception error)
        {
            held?.Dispose();
            if (entered) inside.Release();
            if (error is OperationCanceledException && !ct.IsCancellationRequested) throw busy();
            throw;
        }
    }

    private sealed class Turn(FileStream? held, SemaphoreSlim inside) : IDisposable
    {
        public void Dispose()
        {
            if (held is not null)
            {
                FileLocks.Unlock(held);
                held.Dispose();
            }
            inside.Release();
        }
    }
}
