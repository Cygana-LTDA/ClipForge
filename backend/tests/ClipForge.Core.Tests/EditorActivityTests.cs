using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

public sealed class EditorActivityTests
{
    private static readonly DateTimeOffset Start = new(2026, 12, 1, 10, 0, 0, TimeSpan.Zero);
    private static readonly Guid Agent = Guid.Parse("00000000-0000-0000-0000-0000000000a1");
    private static readonly Guid Person = Guid.Parse("00000000-0000-0000-0000-0000000000a2");
    private static readonly EditorActivityRevision[] Revisions = [new(Agent, 1, "agent"), new(Person, 2, "editor")];

    [Fact]
    public void GapsUpToTheLimitAreActiveAndOnlyEditsOnAgentRevisionsAreInterventions()
    {
        var session = Guid.NewGuid();
        var report = Aggregate(60,
            Event(session, 0, 0, revision: Agent),
            Event(session, 1, 60, revision: Agent),                       // exactly the limit: still active
            Event(session, 2, 70, "command", "trim", Agent),
            Event(session, 3, 70, "command", "undo", Agent),
            Event(session, 4, 191, "refusal", "apply-batch", Person),     // 121 s without a sign: idle as a whole
            Event(session, 5, 200, "command", "split", Person));
        Assert.Equal(("clipforge.editor-activity", 1, 60), (report.Contract, report.Version, report.IdleLimitSeconds));
        Assert.Equal((79d, 121d), (report.Totals.ActiveSeconds, report.Totals.IdleSeconds));
        // The person's command on their own revision counts as a command, never as an intervention.
        Assert.Equal((3, 2, 1, 1), (report.Totals.Commands, report.Totals.Interventions, report.Totals.Undos, report.Totals.Refusals));
        Assert.Equal(new Dictionary<string, int> { ["split"] = 1, ["trim"] = 1, ["undo"] = 1 }, report.Totals.CommandsByType);

        Assert.Equal(new[] { "agent", "editor" }, report.Revisions.Select(row => row.Origin));
        // The idle gap belongs to the revision that was open when it began.
        Assert.Equal((70d, 121d), (report.Revisions[0].Totals.ActiveSeconds, report.Revisions[0].Totals.IdleSeconds));
        Assert.Equal((9d, 0d, 0), (report.Revisions[1].Totals.ActiveSeconds, report.Revisions[1].Totals.IdleSeconds, report.Revisions[1].Totals.Interventions));

        var patient = Aggregate(121, Event(session, 0, 70), Event(session, 1, 191));
        Assert.Equal((121d, 0d), (patient.Totals.ActiveSeconds, patient.Totals.IdleSeconds));
    }

    [Fact]
    public void OverlappingTabsDoNotCountTheSameMinuteTwiceAndGapsBetweenSessionsAreNotIdle()
    {
        Guid first = Guid.NewGuid(), second = Guid.NewGuid(), later = Guid.NewGuid();
        var report = Aggregate(60, Event(first, 0, 0), Event(first, 1, 40), Event(second, 0, 20), Event(second, 1, 60),
            Event(later, 0, 90_000), Event(later, 1, 90_010));
        Assert.Equal((70d, 0d), (report.Totals.ActiveSeconds, report.Totals.IdleSeconds));
        Assert.Equal(new[] { 40d, 40d, 10d }, report.Sessions.Select(row => row.Totals.ActiveSeconds));
    }

    [Fact]
    public void ReviewCommandsAndUnknownOriginsNeverBecomeInterventions()
    {
        var session = Guid.NewGuid();
        var old = Guid.NewGuid();
        var report = EditorActivity.Aggregate("timeline", Guid.NewGuid(), 60,
            [Event(session, 0, 0, "command", "render-preview", Agent), Event(session, 1, 1, "command", "approve-output", Agent),
             Event(session, 2, 2, "command", "scene-crop", old), Event(session, 3, 3, "command", "scene-motion")], Revisions);
        Assert.Equal((4, 0, 2), (report.Totals.Commands, report.Totals.Interventions, report.Totals.CommandsOnUnknownOrigin));
        Assert.All(report.Revisions.Where(row => row.RevisionId != Agent), row => Assert.Equal("unknown", row.Origin));
    }

    [Theory]
    [InlineData("split")]
    [InlineData("redo")]
    [InlineData("put-music")]
    [InlineData("grade-sequence")]
    [InlineData("fast-fade")]
    [InlineData("select-version")]
    public void EveryOperationOfTheSequenceIsACommandThatChangesTheEdit(string command)
    {
        Assert.True(EditorActivity.IsKnownCommand("sequence", command));
        Assert.Equal(1, Aggregate(60, Event(Guid.NewGuid(), 0, 0, "command", command, Agent)).Totals.Interventions);
        Assert.False(EditorActivity.IsKnownCommand("sequence", command + "-later"));
    }

    [Fact]
    public void EventsOutOfOrderAndAnEmptyProjectAreAccepted()
    {
        var session = Guid.NewGuid();
        Assert.Equal(20, Aggregate(60, Event(session, 1, 0), Event(session, 0, 20)).Totals.ActiveSeconds);
        var empty = Aggregate(60);
        Assert.Equal((0d, 0d, 0), (empty.Totals.ActiveSeconds, empty.Totals.IdleSeconds, empty.Totals.Commands));
        Assert.Throws<ArgumentOutOfRangeException>(() => Aggregate(9));
    }

    private static EditorActivityReport Aggregate(int limit, params EditorActivityEvent[] events) =>
        EditorActivity.Aggregate("sequence", Guid.NewGuid(), limit, events, Revisions);

    private static EditorActivityEvent Event(Guid session, int sequence, double second, string kind = "interaction",
        string? command = null, Guid? revision = null) => new(session, sequence, Start.AddSeconds(second), kind, command, revision);
}
