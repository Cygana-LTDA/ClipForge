using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The real lint path: the DataSound demo (<c>animation/examples/data-sound-demo.json</c>) linted by the Node renderer in
/// chrome-headless-shell, in the <c>reference</c> layout (value, year and source below y 1580: minimum safe-area errors)
/// and in the <c>safe</c> layout (no minimum safe-area error). Opt-in like the render E2E (<c>CLIPFORGE_ANIMATION_E2E=1</c>);
/// holds the shared heavy-measure lock while the browsers run. The issue lists are written to
/// <c>CLIPFORGE_LINT_E2E_OUT</c> (or a temp folder) and to the test output, for review.
/// </summary>
public sealed class AnimationLintEndToEndTests(ITestOutputHelper output)
{
    [AnimationEndToEndFact]
    [Trait("Category", "Render")]
    public async Task The_data_sound_demo_lints_with_bottom_errors_in_reference_and_none_in_safe()
    {
        var root = AnimationEndToEndFactAttribute.Root()!;
        var folder = Directory.CreateTempSubdirectory("clipforge-animation-lint-e2e-").FullName;
        var report = Environment.GetEnvironmentVariable("CLIPFORGE_LINT_E2E_OUT") is { Length: > 0 } configured
            ? configured : Path.Combine(Path.GetTempPath(), "clipforge-lint-e2e");
        Directory.CreateDirectory(report);
        try
        {
            var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var tools = new AnimationTools(root, new AnimationToolsOptions(), runner);
            var paths = new AppPaths(Path.Combine(folder, "data"));
            var factory = new AnimationSandbox.TestDbFactory(new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite("Data Source=" + Path.Combine(folder, "e2e.db") + ";Pooling=False").Options);
            await using (var db = factory.CreateDbContext()) await db.Database.EnsureCreatedAsync();
            var store = new AnimationStore(paths, new AnimationContextBuilder(tools, new FakeNarrationSource()));
            var renderer = new AnimationRendering(store, tools, factory, runner, new AnimationRendererProcess(NullLogger<AnimationRendererProcess>.Instance),
                new DownloadProgressStore());
            var demo = JsonNode.Parse(await File.ReadAllTextAsync(Path.Combine(root, "animation", "examples", "data-sound-demo.json")))!;

            async Task<AnimationLintReport> LintAsync(string layout)
            {
                var document = demo.DeepClone();
                document["scenes"]![0]!["props"]!["layout"] = layout;
                var project = await store.CreateAsync("Lint " + layout, default);
                var revision = (await store.SaveRevisionAsync(project.Id, Encoding.UTF8.GetBytes(document.ToJsonString()), false, null, default)).Revision;
                var started = DateTimeOffset.UtcNow;
                var (result, cached) = await renderer.LintAsync(project.Id, revision.Id, default);
                Assert.False(cached);
                var seconds = (DateTimeOffset.UtcNow - started).TotalSeconds;
                await File.WriteAllTextAsync(Path.Combine(report, $"lint-{layout}.json"), JsonSerializer.Serialize(new { layout, seconds, result },
                    new JsonSerializerOptions(JsonSerializerDefaults.Web) { WriteIndented = true, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping }));
                output.WriteLine($"{layout}: {result.Errors} erro(s), {result.Warnings} aviso(s), {result.LayoutFrames} quadros medidos, {seconds:0.0} s");
                foreach (var issue in result.Issues)
                    output.WriteLine($"  {issue.Severity} {issue.Code} {issue.Path} @{issue.Frame}: {issue.Message} [{issue.Actual}]");
                return result;
            }

            AnimationLintReport reference, safe;
            await using (await HeavyMeasureLock.AcquireAsync())
            {
                reference = await LintAsync("reference");
                safe = await LintAsync("safe");
            }

            Assert.True(reference.Blocking);
            Assert.Contains(reference.Issues, issue => issue is { Code: "lint.safe_area.minimum", Path: "/scenes/0/props/layout", Severity: "error" });
            Assert.DoesNotContain(safe.Issues, issue => issue.Code == "lint.safe_area.minimum");
            // The rules that do not depend on the layout prop agree between the two runs.
            static string[] Codes(AnimationLintReport lint, params string[] codes) =>
                lint.Issues.Where(issue => codes.Contains(issue.Code)).Select(issue => $"{issue.Code} {issue.Path}").Order().ToArray();
            Assert.Equal(Codes(reference, "lint.flash", "lint.hook.empty_first_frame", "lint.stroke.too_thin"),
                Codes(safe, "lint.flash", "lint.hook.empty_first_frame", "lint.stroke.too_thin"));
            Assert.DoesNotContain(safe.Issues, issue => issue.Code is "lint.flash" or "lint.hook.empty_first_frame" or "lint.text.too_small");
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            await AnimationRendering.DeleteDirectoryAsync(folder);
        }
    }
}

/// <summary>
/// The shared lock of heavy browser/GPU measurements on this machine
/// (<c>~/.cache/clipforge/animation-f0/heavy-measure.lock</c>): exclusive create, 2 s polling, stale after 3 h.
/// Under <c>scheduler.py --measure</c> the lock of the measurement covers the test, and is left in place.
/// </summary>
internal sealed class HeavyMeasureLock : IAsyncDisposable
{
    private static readonly string File_ = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache", "clipforge",
        "animation-f0", "heavy-measure.lock");
    private const string Owner = "f2-lint";
    public const string HeldVariable = "CLIPFORGE_HEAVY_MEASURE_HELD";
    private readonly string? _file;                     // null: covered by the measurement around the test

    private HeavyMeasureLock(string? file) => _file = file;

    public static async Task<HeavyMeasureLock> AcquireAsync(string? path = null)
    {
        var file = path ?? File_;
        Directory.CreateDirectory(Path.GetDirectoryName(file)!);
        while (true)
        {
            try
            {
                await using var stream = new FileStream(file, FileMode.CreateNew, FileAccess.Write);
                await stream.WriteAsync(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
                {
                    owner = Owner, pid = Environment.ProcessId, timestamp = DateTimeOffset.UtcNow,
                })));
                return new HeavyMeasureLock(file);
            }
            catch (IOException) when (File.Exists(file))
            {
                if (HeldByCaller(file)) return new HeavyMeasureLock(null);
                if (DateTime.UtcNow - File.GetLastWriteTimeUtc(file) > TimeSpan.FromHours(3)) File.Delete(file);
                else await Task.Delay(2000);
            }
        }
    }

    private static bool HeldByCaller(string file)
    {
        if (!int.TryParse(Environment.GetEnvironmentVariable(HeldVariable), out var held)) return false;
        try
        {
            using var document = JsonDocument.Parse(File.ReadAllText(file));
            return document.RootElement.TryGetProperty("pid", out var pid) && pid.TryGetInt32(out var value) && value == held;
        }
        catch (Exception error) when (error is IOException or JsonException) { return false; }
    }

    public ValueTask DisposeAsync()
    {
        try
        {
            if (_file is not null && File.Exists(_file)
                && File.ReadAllText(_file).Contains($"\"owner\":\"{Owner}\"", StringComparison.Ordinal)) File.Delete(_file);
        }
        catch (IOException) { }
        return ValueTask.CompletedTask;
    }
}

public sealed class HeavyMeasureLockTests
{
    [Fact]
    public async Task The_lock_of_the_measurement_around_the_test_is_not_waited_for_nor_removed()
    {
        var folder = Path.Combine(Path.GetTempPath(), "cf-heavy-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);
        var file = Path.Combine(folder, "heavy-measure.lock");
        var before = Environment.GetEnvironmentVariable(HeavyMeasureLock.HeldVariable);
        try
        {
            const string held = "{\"owner\":\"scheduler-measure\",\"pid\":333}";
            await File.WriteAllTextAsync(file, held);
            Environment.SetEnvironmentVariable(HeavyMeasureLock.HeldVariable, "333");
            await using (await HeavyMeasureLock.AcquireAsync(file).WaitAsync(TimeSpan.FromSeconds(10))) { }
            Assert.Equal(held, await File.ReadAllTextAsync(file));
        }
        finally
        {
            Environment.SetEnvironmentVariable(HeavyMeasureLock.HeldVariable, before);
            Directory.Delete(folder, recursive: true);
        }
    }
}
