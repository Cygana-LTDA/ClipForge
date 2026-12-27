using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

/// <summary>What the program itself says of each kind of job, so that no test writes a lane or a weight of its own.</summary>
internal static class JobTestSupport
{
    private static readonly Lazy<IServiceProvider> Program = new(() =>
    {
        // Under the folder of the process, that is deleted when it ends: nothing here opens the database or starts background work.
        var root = Directory.CreateDirectory(Path.Combine(SchedulerTestEnvironment.Root, "jobs")).FullName;
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = root, EnvironmentName = "Testing" });
        builder.Logging.ClearProviders();
        builder.Services.AddClipForgeServices(builder.Configuration, root);
        return builder.Build().Services;
    });

    private static readonly Lazy<Dictionary<string, JobDefinition>> ByKind = new(() => Program.Value.GetServices<JobDefinition>().ToDictionary(job => job.Kind));

    internal static IReadOnlyCollection<JobDefinition> All => ByKind.Value.Values;

    internal static Task<IDisposable> AcquireAsync(this HeavyWorkGate gate, string kind, CancellationToken ct, string? description = null, JobTurn? asked = null) =>
        gate.AcquireAsync(ByKind.Value[kind].Demand, ct, description, asked);

    /// <param name="configuration">For the kinds whose turn depends on it.</param>
    internal static Task<JobTurn> TurnAsync(AppDbContext db, Job job, IConfiguration? configuration = null)
    {
        var narration = Program.Value.GetRequiredService<NarrationService>();
        var definition = configuration is null ? ByKind.Value[job.Kind] : job.Kind switch
        {
            JobKinds.Transcribe => ActivatorUtilities.CreateInstance<TranscriptionJob>(Program.Value, configuration).Definition,
            JobKinds.NarrationTranscribe => NarrationJobs.Transcribe(narration, configuration),
            JobKinds.NarrationTestTranscribe => NarrationJobs.TestTranscribe(narration, configuration),
            _ => throw new ArgumentException($"A vez de {job.Kind} não depende da configuração.")
        };
        return definition.TurnAsync!(db, job, default);
    }
}
