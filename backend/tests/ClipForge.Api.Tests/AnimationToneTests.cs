using System.Text.Json.Nodes;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Tests;

/// <summary>GET …/tone: the pitch of each frame in a file any spreadsheet opens (docs/index.html#animacao-audio).</summary>
public sealed class AnimationToneTests
{
    [Fact]
    public void The_tone_is_exported_with_one_line_per_frame()
    {
        var scene = new AnimationCompositionScene("a0000000-0000-4000-8000-000000000001", "Rede", "template", 30, 90, 60, new(60, null, null), new("cut"),
            new("data-sound.metric", 4), new JsonObject { ["dataRef"] = "rede", ["curve"] = "series" }, null);
        var series = new AnimationDataSeries("rede", "Rede", null, "linear", [new(0, 99.5), new(1, 98.25)], new("Teste", null, "https://example.org", "2026-01-01"));
        var composition = new AnimationComposition("clipforge.animation-document", 2, null, new string('0', 64), new string('0', 64), 1080, 1920, 30, 90, "pixel",
            null, null, [series], [scene])
        { Sonify = new("pitch", "range", "sine", 220, 880, 0.5) };

        var lines = AnimationEndpoints.ToneCsv(composition).TrimEnd('\n').Split('\n');

        Assert.Equal("frame,seconds,scene,metric,series,value,level,hz,volume", lines[0]);
        Assert.Equal(61, lines.Length);
        Assert.Equal("30,1,a0000000-0000-4000-8000-000000000001,0,rede,99.5,1,880,0.5", lines[1]);
        Assert.Equal("89,2.967,a0000000-0000-4000-8000-000000000001,0,rede,98.25,0,220,0.5", lines[^1]);
    }
}
