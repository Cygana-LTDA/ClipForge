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
    }
}
