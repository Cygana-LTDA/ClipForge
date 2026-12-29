using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class SequenceReframingScriptsTests
{
    /// <summary>Runs the published copy, not the one in the repository: a missing import only shows up there.</summary>
    [PythonSchedulerFact]
    public async Task ThePublishedDetectorStartsWithEveryScriptItImports()
    {
        var directory = Path.Combine(AppContext.BaseDirectory, "reframing");
        Assert.Equal(SequenceReviewRenderer.DetectorFiles.Order(StringComparer.Ordinal),
            Directory.GetFiles(directory, "*.py", SearchOption.AllDirectories).Select(file => Path.GetRelativePath(directory, file).Replace('\\', '/')).Order(StringComparer.Ordinal));
        var input = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(input, "[]");
            var result = await new ProcessRunner(NullLogger<ProcessRunner>.Instance).RunAsync(SchedulerRepository.Python,
                ["-B", Path.Combine(directory, "worker", "reframing", "detect.py"), input], default, timeout: TimeSpan.FromMinutes(1));
            Assert.Equal("[]", result.StandardOutput.Trim());
        }
        finally { File.Delete(input); }
    }
}
