using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class SequenceUndoTests
{
    /// <summary>The versions as the API writes them: each one keeps what was current, and undo and redo keep what they restored.</summary>
    private sealed class Versions
    {
        private readonly Dictionary<Guid, SequenceVersionLink> _history = [];
        private readonly Dictionary<Guid, int> _edits = [];
        public Guid Current { get; private set; }
        public Guid Edit(int content) { var id = Write(_history.Count == 0 ? null : Current, null); _edits[id] = content; return id; }
        public bool Undo() => Restore(SequenceUndo.Undo(_history, Current));
        public bool Redo() => Restore(SequenceUndo.Redo(_history, Current));
        public void Select(Guid version) => Current = version;
        /// <summary>What is on screen: the document is copied from the version that was restored, so only the end of the chain matters.</summary>
        public int Shown { get { var id = Current; while (_history[id].RestoredFrom is Guid origin) id = origin; return _edits[id]; } }
        private bool Restore(Guid? origin) { if (origin is null) return false; Write(Current, origin); return true; }
        private Guid Write(Guid? parent, Guid? origin) { var id = Guid.NewGuid(); _history.Add(id, new(id, parent, origin)); return Current = id; }
    }

    [Theory]
    [InlineData(.34, .33)]
    [InlineData(.1, .45)]
    [InlineData(.15, .6)]
    public void AnySequenceOfEditsUndosAndRedosDoesWhatTwoStacksDo(double edits, double undos)
    {
        for (var seed = 0; seed < 150; seed++)
        {
            var random = new Random(seed);
            var versions = new Versions();
            Stack<int> behind = [], ahead = [];
            versions.Edit(0);
            var now = 0;
            for (var step = 1; step <= 60; step++)
            {
                var draw = random.NextDouble();
                if (draw < edits) { behind.Push(now); ahead.Clear(); versions.Edit(now = step); }
                else if (draw < edits + undos)
                {
                    Assert.Equal(behind.Count > 0, versions.Undo());
                    if (behind.TryPop(out var before)) { ahead.Push(now); now = before; }
                }
                else
                {
                    Assert.Equal(ahead.Count > 0, versions.Redo());
                    if (ahead.TryPop(out var after)) { behind.Push(now); now = after; }
                }
                Assert.True(now == versions.Shown, $"semente {seed}, passo {step}: esperava {now} e veio {versions.Shown}");
            }
        }
    }

    [Fact]
    public void GoingBackToAVersionIsNotAnUndo()
    {
        var versions = new Versions();
        var first = versions.Edit(1);
        versions.Edit(2);
        var third = versions.Edit(3);
        versions.Select(first);
        Assert.False(versions.Redo());
        // What was undone before still belongs to the version that undid it.
        versions.Select(third);
        Assert.True(versions.Undo());
        var undone = versions.Current;
        versions.Select(first);
        Assert.False(versions.Redo());
        versions.Select(undone);
        Assert.True(versions.Redo());
        Assert.Equal(3, versions.Shown);
        // An edit over a version that was chosen erases what there was to redo.
        versions.Select(undone);
        versions.Edit(4);
        Assert.False(versions.Redo());
        Assert.True(versions.Undo());
        Assert.Equal(2, versions.Shown);
        Assert.True(versions.Redo());
        Assert.Equal(4, versions.Shown);
    }

    [Fact]
    public void AVersionThatIsNotInTheHistoryHasNothingToUndoOrRedo()
    {
        var (lost, id) = (Guid.NewGuid(), Guid.NewGuid());
        var history = new Dictionary<Guid, SequenceVersionLink> { [id] = new(id, lost, lost) };
        Assert.Null(SequenceUndo.Undo(history, id));
        Assert.Null(SequenceUndo.Redo(history, id));
        Assert.Null(SequenceUndo.Undo(history, lost));
    }
}
