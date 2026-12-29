namespace ClipForge.Core.Editing;

/// <summary>What a saved version says about the others, without its document.</summary>
/// <param name="Parent">The version that was current when this one was written.</param>
/// <param name="RestoredFrom">Only when it was written by undo or redo: the version whose document it repeats.</param>
public sealed record SequenceVersionLink(Guid Id, Guid? Parent, Guid? RestoredFrom);

/// <summary>
/// Where undo and redo lead (docs/index.html#desfazer-refazer). Nothing is stored for them: every version stays in the history with its two links, and
/// they are enough, also for the versions written before redo existed.
/// </summary>
/// <remarks>The state of a version is the end of its <c>RestoredFrom</c> chain: the version that somebody wrote by editing. frontend/src/sequence/base/sequenceUndo.ts
/// follows the same rule to show the answer before it arrives, and both are held to the same two stacks by their tests.</remarks>
public static class SequenceUndo
{
    /// <summary>The version that undo restores, or null when there is nothing before.</summary>
    public static Guid? Undo(IReadOnlyDictionary<Guid, SequenceVersionLink> history, Guid current) => StateOf(history, current)?.Parent;

    /// <summary>The version that redo restores, or null when nothing was undone since the last edit.</summary>
    public static Guid? Redo(IReadOnlyDictionary<Guid, SequenceVersionLink> history, Guid current)
    {
        var state = StateOf(history, current)?.Id;
        // Back through the versions as they were written, while undo or redo wrote them. The nearest one that came from this state is the one
        // that was undone last. The edit where the run began is the last that can have been undone: it had already erased what was before it.
        for (var version = history.GetValueOrDefault(current); version is { RestoredFrom: not null };)
        {
            if (version.Parent is not Guid written || !history.TryGetValue(written, out version)) return null;
            if (StateOf(history, version.Id) is { Parent: Guid parent } undone && StateOf(history, parent)?.Id == state) return undone.Id;
        }
        return null;
    }

    private static SequenceVersionLink? StateOf(IReadOnlyDictionary<Guid, SequenceVersionLink> history, Guid id)
    {
        var version = history.GetValueOrDefault(id);
        while (version?.RestoredFrom is Guid origin) version = history.GetValueOrDefault(origin);
        return version;
    }
}
