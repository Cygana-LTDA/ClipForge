using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Animation;
using ClipForge.Core.Timeline;

namespace ClipForge.Core.Tests;

public sealed class FrameFormatTests
{
    [Fact]
    public void The_table_is_the_one_of_the_shared_file()
    {
        var file = JsonNode.Parse(File.ReadAllText(RepositoryRoot.PathOf("formats", "formats.json")));
        var table = JsonSerializer.SerializeToNode(new
        {
            contract = FrameFormat.ContractName,
            version = FrameFormat.ContractVersion,
            @default = FrameFormat.Default.Name,
            formats = FrameFormat.All,
        }, JsonSerializerOptions.Web);
        Assert.True(JsonNode.DeepEquals(file, table), $"formats.json e FrameFormat.cs diferem.\nArquivo: {file!.ToJsonString()}\nTabela:  {table!.ToJsonString()}");
    }

    [Fact]
    public void Nothing_said_is_vertical_and_an_unknown_name_is_refused()
    {
        Assert.Same(FrameFormat.Vertical, FrameFormat.Get());
        Assert.Same(FrameFormat.Horizontal, FrameFormat.Get("horizontal"));
        foreach (var name in new[] { "quadrado", "", "Horizontal" })
            Assert.Equal($"Formato de vídeo desconhecido: «{name}». Use vertical ou horizontal.",
                Assert.Throws<ArgumentException>(() => FrameFormat.Get(name)).Message);
        Assert.Same(FrameFormat.Horizontal, FrameFormat.ForSize(1920, 1080));
        Assert.Null(FrameFormat.ForSize(1080, 1080));
    }

    [Fact]
    public void The_formats_fit_what_the_modules_already_accept()
    {
        var vertical = FrameFormat.Vertical;
        Assert.Equal((AnimationComposition.RequiredWidth, AnimationComposition.RequiredHeight, AnimationComposition.RequiredFps,
            AnimationComposition.MaxDurationFrames), (vertical.Width, vertical.Height, vertical.Fps, vertical.MaxFrames));
        // a horizontal piece goes into the narrative production as it is
        var horizontal = FrameFormat.Horizontal;
        Assert.Equal((TimelineDocument.Width, TimelineDocument.Height, TimelineDocument.FramesPerSecond),
            (horizontal.Width, horizontal.Height, horizontal.Fps));
        Assert.True(horizontal.MaxFrames <= TimelineDocument.MaximumSceneFrames);
        Assert.Equal((1280, 720), Size(AnimationRenderProfiles.Draft, horizontal));
        Assert.Equal((1920, 1080), Size(AnimationRenderProfiles.Lint, horizontal));
        Assert.Equal((720, 1280), Size(AnimationRenderProfiles.Draft, null));

        static (int, int) Size(string profile, FrameFormat? format)
        {
            var capture = AnimationRenderCapture.ForProfile(profile, format);
            return (capture.OutputWidth, capture.OutputHeight);
        }
    }

    [Theory]
    [InlineData(1920, 1080, 800, true)]
    [InlineData(1920, 1080, 801, false)]
    [InlineData(1080, 1920, 121, false)]
    public void An_animation_document_takes_the_scenes_of_its_format(int width, int height, int count, bool valid)
    {
        var scenes = string.Join(",", Enumerable.Range(1, count).Select(i => $$"""
            { "id": "a0000000-0000-4000-8000-{{i:000000000000}}", "name": "Cena {{i}}", "kind": "layers", "timing": { "durationFrames": 30 },
              "layers": [{ "id": "b0000000-0000-4000-8000-{{i:000000000000}}", "element": { "id": "basic.solid", "version": 1 },
                "startFrame": 0, "endFrame": 30, "z": 0, "props": { "color": "bg" } }] }
            """));
        var result = AnimationDocumentValidator.Validate(
            $$"""{"contract":"clipforge.animation-document","version":2,"width":{{width}},"height":{{height}},"fps":30,"brand":"pixel","scenes":[{{scenes}}]}""",
            Animation.AnimationFixtures.LoadContext(Animation.AnimationFixtures.FullPath("context", "formats.context.json")));
        Assert.Equal(valid ? [] : [(AnimationIssueCodes.SchemaArrayLength, "/scenes")], result.Issues.Select(issue => (issue.Code, issue.Path)));
    }
}
