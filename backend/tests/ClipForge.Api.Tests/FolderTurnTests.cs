namespace ClipForge.Api.Tests;

/// <summary>The turn in the files of a folder, between programs (docs/index.html#dados-dois-clipforge). Each FolderTurn is a program: the lock is of the operating system.</summary>
public sealed class FolderTurnTests
{
    [Fact]
    public async Task Who_waits_behind_a_stuck_program_gives_up_together_and_the_background_goes_on_waiting()
    {
        using var folder = new TempFolder("clipforge-turn-");
        var clock = new ManualClock();
        FolderTurn Program() => new(Path.Combine(folder.Path, "writing.lock"), () => new InvalidOperationException("ocupado")) { Clock = clock };
        var mine = Program();
        var stuck = await Program().TakeAsync(default);
        var readers = Enumerable.Range(0, 3).Select(_ => mine.TakeToReadAsync(default)).ToArray();
        var background = mine.TakeHoweverLongAsync(default);

        clock.Advance(FolderTurn.Usual);
        foreach (var reader in readers)
            Assert.Equal("ocupado", (await Assert.ThrowsAsync<InvalidOperationException>(() => reader.WaitAsync(TimeSpan.FromSeconds(3)))).Message);
        clock.Advance(TimeSpan.FromHours(1));
        Assert.False(background.IsCompleted);
        stuck.Dispose();
        (await background.WaitAsync(TimeSpan.FromSeconds(3))).Dispose();
        (await mine.TakeAsync(default).WaitAsync(TimeSpan.FromSeconds(3))).Dispose();      // nobody left with the turn in its hand
    }
}
