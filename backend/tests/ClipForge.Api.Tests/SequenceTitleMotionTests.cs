using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>Titles that move, from the request to the text FFmpeg draws (docs/index.html#titulo-tempo-proprio).</summary>
public sealed class SequenceTitleMotionTests
{
    private static readonly FinishType Style = new(Size: 90, X: 450, Y: 400);

    [Fact]
    public void ATitleIsOneEventPerFrameWhileItMovesAndOnlyOneWhileItRests()
    {
        var document = Document(new PutTitle(Guid.NewGuid(), "Gancho", 10, 100, Style, FadeOutFrames: 5,
            Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, -400, "speed(0.1,0.35)"), new(20, 450)] }));
        var plan = new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>());
        var events = plan.Text(new("export", 0, 120, [], null, null, null)).Events;
        // 20 frames of movement, the rest until the fade, and the frames of the fade that change.
        Assert.Equal(Enumerable.Range(10, 20).Select(frame => ((long)frame, frame + 1L)).Append((30, 96)), events.Take(21).Select(item => (item.Start, item.End)));
        Assert.Contains(@"{\pos(-400,400)", events[0].Dialogue(10, 11));
        Assert.Contains(@"{\pos(450,400)", events[20].Dialogue(30, 96));
        // A review that opens in the middle draws the same places.
        var part = plan.Text(new("preview", 15, 25, [], null, null, null)).Events;
        Assert.Equal(events.Where(item => item.Start is >= 15 and < 25).Select(item => item.Dialogue(0, 1)), part.Select(item => item.Dialogue(0, 1)));
    }

    [Fact]
    public void TheSizeOfTheTextIsReadFromTheFontAndSaysWhetherItRestsInside()
    {
        TimedTitle Title(string text, double x) => new(Guid.NewGuid(), text, 0, 90, Style with { X = x });
        var one = SequenceTitleMotion.Size(Title("Gancho", 450));
        Assert.Equal(98, one.Height);
        Assert.InRange(one.Width, 250, 400);
        Assert.Equal(188, SequenceTitleMotion.Size(Title("Gancho\nde novo", 450)).Height);
        Assert.InRange(SequenceTitleMotion.Size(Title("Um título comprido que precisa quebrar em mais linhas", 450)).Width, 700, 948);

        string? Problem(double rest) => SequenceTitleMotion.Problem(Document(new PutTitle(Id, "Gancho", 0, 90, Style, Keys:
            new Dictionary<string, FinishKey[]> { ["x"] = [new(0, -400, "ease-out"), new(20, rest)] })), Id);
        Assert.Null(Problem(450));
        Assert.Contains("da margem da esquerda", Problem(100));
        Assert.Null(SequenceTitleMotion.Problem(Document(new PutTitle(Id, "Parado", 0, 90, Style with { X = 0 })), Id));
    }

    private static readonly Guid Id = Guid.NewGuid();

    [Theory]
    [InlineData("repeat", "repetição")]
    [InlineData("wobble", "tremor")]
    [InlineData("path", "caminho")]
    [InlineData("formula", "fórmula")]
    public void WhatTheEditorDoesNotHaveYetIsRefusedByName(string field, string expected)
    {
        var point = $$"""{ "frame": 0, "value": 0, "{{field}}": 1 }""";
        var operations = JsonDocument.Parse($$"""
            { "contract": "clipforge.sequence-operations", "version": 1, "requestId": "{{Guid.NewGuid()}}", "expectedCurrentRevisionId": "{{Guid.NewGuid()}}", "name": "x",
              "operations": [{ "op": "finish-video", "segmentId": "{{Guid.NewGuid()}}", "settings": { "keys": { "x": [{{point}}] } } }] }
            """).RootElement;
        var error = Assert.Throws<AssemblyOperationException>(() => SequenceAssemblyContract.Parse(operations));
        Assert.Contains($"A Edição ainda não tem {expected}", error.Message);
        Assert.Contains("speed(a,b)", error.Message);
        var montage = JsonDocument.Parse($$"""{ "expectedCurrentRevisionId": null, "titles": [{ "text": "a", "keys": { "x": [{ "seconds": 1, "value": 2, "{{field}}": 1 }] } }] }""").RootElement;
        Assert.Contains(expected, Assert.Throws<MontageException>(() => SequenceMontageContract.Parse(montage)).Problems.Single().Message);
    }

    private static SequenceDocument Document(PutTitle title)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", "hash", 0, 4_000_000, [new(0, "video", new(1, 15_360), 0, 61_440, null)]);
        var entry = SequenceAssembler.FromCut(new(Guid.NewGuid(), null, null, "Fonte", 0, 4, null, []), 0, false, false);
        var assembly = SequenceAssembler.Apply(new(entry.EndFrame, SequenceAssembler.DefaultTracks, [entry]), [title], false,
            new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>());
        return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", source, []), "Teste", assembly);
    }
}
