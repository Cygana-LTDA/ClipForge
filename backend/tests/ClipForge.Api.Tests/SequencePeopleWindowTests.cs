using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed class SequencePeopleWindowTests
{
    /// <summary>The proposal is for the second segment, which has no mask, and the evidence shows the first one leaving under the dissolve. Without its
    /// person cut out before, the drawing of the evidence would refuse.</summary>
    [Fact]
    public void TheEvidenceOfAReframingAlsoCutsThePersonOfTheSegmentThatLeaves()
    {
        var document = SequenceRecordCases.PersonLeavingInADissolve();
        var track = document.Tracks.Single(entry => entry.Kind == "video");
        var spec = new SequenceReviewSpec(SequenceReviewRequest.ReframingMode, 30, 60, [], track.Id, track.Items[1].Id, null);
        Assert.NotEmpty(Asked(SequenceReviewService.ReviewSteps.Of(spec.Mode)));
        Assert.Empty(Asked(SequenceReviewService.ReviewSteps.Of("frame"))); // the item alone has nobody to cut out

        List<(int Stream, long Block)> Asked(SequenceReviewService.ReviewSteps steps)
        {
            var asked = new List<(int Stream, long Block)>();
            var plan = new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>())
            {
                Color = new("bt709", "tv"),
                Recording = (1920, 1080),
                People = new PersonCut(document.Source, (1920, 1080), new Dictionary<(int Stream, long Block), string?>()) { Asked = asked },
            };
            plan.Compile("fonte.mp4", steps.PeopleWindow(spec), "", video: true, audio: false, measure: false, image: false, wave: false, [], grades: new List<GradeFile>());
            return asked;
        }
    }
}

internal static partial class SequenceRecordCases
{
    internal static SequenceDocument PersonLeavingInADissolve() => Graded("Pessoa", null, null,
        new(Grade: Grade(Exposure(.3, "pessoa") with { Mask = new([Part(GradeMasks.Person)]) })), new(Transition: new("dissolve", 6)));
}
