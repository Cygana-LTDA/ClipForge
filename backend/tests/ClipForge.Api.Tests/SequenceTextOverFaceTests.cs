using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed class SequenceTextOverFaceTests
{
    [Fact]
    public void ATitleOverTheEyesIsSaidWithItsTimeAndOneUnderTheChinIsNot()
    {
        // A face from 300 to 700 down the screen.
        ShotFace[] face = [new(.35, 300 / 1920d, .3, 400 / 1920d)];
        Assert.Empty(Said(face, face, top: 690));
        Assert.Empty(Said([new(.45, .2, .05, .05)], [], top: 390));
        Assert.Empty(Said([], [], top: 420));

        var warning = Assert.Single(Said(face, [], top: 420));
        Assert.Equal((SequenceTextOverFace.Code, "titles:timed", "title:a"), (warning.Code, warning.TrackId, warning.ItemId));
        Assert.StartsWith("O título «Uma linha» cobre os olhos de um rosto (25", warning.Message);
        Assert.Contains("de 0,5 a 1,5 s do clipe", warning.Message);

        // The one that is covered by both pieces of the title has one warning, with the two stretches together.
        Assert.Contains("de 0,5 a 2,5 s do clipe", Assert.Single(Said(face, face, top: 420)).Message);

        static SequenceTextWarning[] Said(ShotFace[] first, ShotFace[] second, double top)
        {
            FramingWindow[] line = [new(200, top, 680, 100)];
            return SequenceTextOverFace.Warnings([new("titles:timed", "title:a", null, "Uma\nlinha", 30, 15, 45, line), new("titles:timed", "title:a", null, "Uma\nlinha", 60, 45, 75, line)],
                [first, second], 1080, 1920);
        }
    }
}
