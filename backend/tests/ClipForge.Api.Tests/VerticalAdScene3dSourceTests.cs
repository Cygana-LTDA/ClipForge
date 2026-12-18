using System.Text.Json;

namespace ClipForge.Api.Tests;

/// <summary>
/// sources.&lt;id&gt;.kind "scene3d" (F5 of the Cenário 3D): a room the Skill renders at build time. Its <c>file</c> is the
/// scene document, so the detail reports whether the document exists, like any file next to the edit.
/// </summary>
public sealed class VerticalAdScene3dSourceTests
{
    [Fact]
    public async Task Scene3d_source_reports_its_scene_document()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var local = Path.Combine(sandbox.OutsideFolder, "IMG_0240.MOV");
        await File.WriteAllBytesAsync(local, new byte[16]);
        var edit = JsonSerializer.Serialize(new Dictionary<string, object>
        {
            ["schema"] = "clipforge.vertical-ad-edit",
            ["version"] = 2,
            ["title"] = "Sala",
            ["brand"] = "demo",
            ["sources"] = new Dictionary<string, object>
            {
                ["cam"] = new { file = local.Replace('\\', '/') },
                ["sala"] = new { kind = "scene3d", document = "cena/scene.json", profile = "N6" },
                ["outra"] = new { kind = "scene3d", document = "cena/ausente.json", profile = "N7" },
            },
            ["frame"] = new { scale = 1.0 },
            ["intro"] = new { seconds = 1.0 },
            ["takes"] = new object[] { new { id = "R1", source = "cam", start = 0.0, end = 2.0, text = "Olha", picture = new { source = "sala", start = 0.0 } } },
            ["endCard"] = new { seconds = 1.0 },
            ["overlay"] = new { timeline = "timeline.js" },
            ["output"] = "Clips/Lote/011 - Sala.mp4",
        });
        sandbox.WriteWorkspace("sala", edit);
        var folder = Path.Combine(sandbox.WorkspaceRoot, "sala");
        Directory.CreateDirectory(Path.Combine(folder, "cena"));
        await File.WriteAllTextAsync(Path.Combine(folder, "cena", "scene.json"), "{}");

        using var detail = await sandbox.GetJsonAsync("/api/vertical-ads/sala");
        var sources = detail.RootElement.GetProperty("sources").EnumerateArray().ToDictionary(source => source.GetProperty("id").GetString()!);
        Assert.Equal("cena/scene.json", sources["sala"].GetProperty("file").GetString());
        Assert.True(sources["sala"].GetProperty("exists").GetBoolean());
        Assert.True(sources["sala"].GetProperty("verified").GetBoolean());
        Assert.False(sources["outra"].GetProperty("exists").GetBoolean());
    }
}
