using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Opportunities;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Publication;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Radar;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Api.Services.Motion;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Api.Services.Library;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Api.Services.Sources;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api;

/// <summary>
/// What the API registers. It lives outside Program.cs so a test that maps endpoints by hand starts from the same list
/// and replaces only what it fakes: a service added here never leaves such a test reading it as a request body.
/// </summary>
internal static class ClipForgeServices
{
    /// <summary>
    /// <c>--contentRoot</c> (or <c>ASPNETCORE_CONTENTROOT</c>) as typed, relative to where the command runs. ASP.NET
    /// resolves a relative one against the folder of the binaries, and the data, the animation manifest and the tools
    /// were then looked for under <c>bin/</c>. Null keeps the default.
    /// </summary>
    public static string? ContentRoot(string[] args)
    {
        var configured = new ConfigurationBuilder().AddEnvironmentVariables("ASPNETCORE_").AddCommandLine(args).Build()["contentRoot"];
        return string.IsNullOrWhiteSpace(configured) ? null : Path.GetFullPath(configured);
    }

    public static IServiceCollection AddClipForgeServices(this IServiceCollection services, IConfiguration configuration,
        string dataRoot)
    {
        services.Configure<StorageOptions>(configuration.GetSection("Storage"));
        services.AddSingleton(new AppPaths(dataRoot));
        services.AddDbContextFactory<AppDbContext>(o => o.UseSqlite($"Data Source={Path.Combine(dataRoot, "database", "clipforge.db")}"));
        services.AddSingleton<ProcessRunner>();
        services.AddSingleton<IExternalProcessRunner>(sp => sp.GetRequiredService<ProcessRunner>());
        services.AddSingleton<MediaService>();
        services.AddSingleton<TranscriptionAudioCache>();
        services.AddSingleton<RenderValidationService>();
        services.AddSingleton<TranscriptService>();
        services.AddSingleton<TranscriptRevisionService>();
        services.AddSingleton<TranscriptionRequests>();
        services.AddSingleton<YoutubeDownloadService>();
        // Each kind of job is described beside the services that make it (docs/index.html#fila-tipos), and the queue follows the description.
        services.AddSingleton<TranscriptionJobRunner>().AddSingleton(sp => sp.GetRequiredService<TranscriptionJobRunner>().Definition);
        services.AddSingleton<ClipRenderJob>().AddSingleton(sp => sp.GetRequiredService<ClipRenderJob>().Definition);
        services.AddSingleton<YtDlpHealthStore>();
        services.AddHostedService<YtDlpHealthMonitor>();
        services.AddSingleton<DownloadedVideoStorage>();
        services.AddSingleton<DownloadProgressStore>();
        services.AddSingleton<DownloadJobs>();
        services.AddSingleton(sp => sp.GetRequiredService<DownloadJobs>().Video);
        services.AddSingleton(sp => sp.GetRequiredService<DownloadJobs>().Audio);
        services.AddSingleton<DownloadCoordinator>();
        services.AddSingleton<DownloadImportCoordinator>();
        services.AddSingleton<DownloadBatchService>();
        services.AddHostedService(sp => sp.GetRequiredService<DownloadBatchService>());
        services.AddSingleton<ITranscriptSnapshotReader, TranscriptSnapshotReader>();
        services.AddSingleton<ICandidateParserValidator, CandidateParserValidator>();
        services.AddSingleton<IBoundaryRefiner, BoundaryRefiner>();
        services.AddSingleton<ICandidateDeduplicator, CandidateDeduplicator>();
        services.AddSingleton<AnalysisExchangeService>();
        services.AddSingleton(RetiredAnalysisJob.Definition);
        services.AddSingleton<CandidateReviewService>();
        services.AddSingleton<EditorialQualityService>();
        services.AddSingleton<EditRevisionService>();
        services.AddSingleton<SequenceSourceReader>();
        services.AddSingleton<SourcePiecesWriter>();
        services.AddSingleton(sp => new JobDefinition(JobKinds.SourcePieces, JobLane.Renders, sp.GetRequiredService<SourcePiecesWriter>().ProcessAsync)
            { Demand = new(JobWeight.Slot, "api-ffmpeg-render", "source-pieces"), ProjectsAsync = RecordedJobProjects.Find });
        services.AddSingleton<SourcePiecesService>();
        services.AddSingleton<LocalSourceImporter>();
        services.AddSingleton<SequenceService>();
        services.AddSingleton<EditorActivityService>();
        services.AddSingleton<SequenceBrollAssets>();
        services.AddSingleton<SequenceMusicAssets>();
        services.AddSingleton<ColorLuts>();
        services.AddSingleton<ColorStyles>();
        services.AddSingleton<SequenceGraphicsAssets>();
        services.AddSingleton<VoiceCleaner>();
        services.AddSingleton<FaceFinder>();
        services.AddSingleton<SourceShots>();
        services.AddSingleton<SequenceReviewRenderer>();
        services.AddSingleton<SequenceReviewService>();
        services.AddSingleton(sp => SequenceReviewQueue.Definition(sp.GetRequiredService<SequenceReviewService>()));
        services.AddSingleton<SequenceColorService>();
        services.AddSingleton<SequenceColorMeasure>();
        services.AddSingleton<SequenceAccountVariantMedia>();
        services.AddSingleton<SequenceAccountVariantService>();
        services.AddSingleton<ClipProductionService>();
        services.AddSingleton<WaveformService>();
        services.AddSingleton<PerformanceImportService>();
        services.AddSingleton<SandboxPerformanceProviderService>();
        services.AddSingleton<EditorialPreparationService>();
        services.AddSingleton<ProjectDeletionService>();
        services.AddSingleton<ProductionArtifactStore>();
        services.AddSingleton<ProductionProjectService>();
        services.AddOpportunities(configuration);
        services.AddSingleton<VideoPlanService>();
        services.AddSingleton<ResearchDossierService>();
        services.AddSingleton<RadarStore>();
        services.AddSingleton<RadarReferenceService>();
        services.AddSingleton<RadarReferenceDownload>().AddSingleton(sp => sp.GetRequiredService<RadarReferenceDownload>().Definition);
        services.AddHostedService(sp => sp.GetRequiredService<RadarReferenceService>());
        services.AddSingleton<EnglishScriptService>();
        services.AddSingleton<INarrationWorker, NarrationWorker>();
        services.AddSingleton<INarrationTranscriber, WhisperNarrationTranscriber>();
        services.AddSingleton<NarrationService>();
        services.AddSingleton(sp => NarrationJobs.Narrate(sp.GetRequiredService<NarrationService>()));
        services.AddSingleton(sp => NarrationJobs.Transcribe(sp.GetRequiredService<NarrationService>(), sp.GetRequiredService<IConfiguration>()));
        services.AddSingleton(sp => NarrationJobs.Test(sp.GetRequiredService<NarrationService>()));
        services.AddSingleton(sp => NarrationJobs.TestTranscribe(sp.GetRequiredService<NarrationService>(), sp.GetRequiredService<IConfiguration>()));
        services.AddVisualAssets();
        services.AddSingleton<INarrativeRenderer, NarrativeRenderer>();
        services.AddSingleton<TimelineService>();
        services.AddSingleton(sp => new JobDefinition(JobKinds.NarrativeRender, JobLane.NarrativeRenders,
            (_, job, ct) => sp.GetRequiredService<TimelineService>().ProcessJobAsync(job.Id, ct))
            { Demand = new(JobWeight.Slot, "api-ffmpeg-render", "narrative"), ProjectsAsync = TimelineService.JobProjectsAsync });
        services.AddSingleton<IApprovedTimelineOutput>(sp => sp.GetRequiredService<TimelineService>());
        services.AddProductionPublication();
        services.AddVerticalAds(configuration);
        services.AddMotion();
        services.AddAnimation();
        services.AddLibrary();
        services.AddSingleton(TimeProvider.System);
        // Machine scheduler (docs/index.html#agendador-regras): the API's heavy jobs take the CPU and GPU slots of this computer
        // through the same files as the ClipForge scripts. An invalid machine.json or job-resources.json throws here, when the
        // JobQueue is created at startup, so the API never runs with a guessed machine profile.
        services.AddSingleton(sp =>
        {
            var logger = sp.GetRequiredService<ILogger<MachineScheduler>>();
            var scheduler = MachineScheduler.FromEnvironment(logger);
            logger.LogInformation("Agendador da máquina em {Directory}: {Profile}", scheduler.Directory, scheduler.Profile.Describe());
            return scheduler;
        });
        services.AddSingleton<JobList>();
        services.AddSingleton<JobQueue>();
        services.AddHostedService(sp => sp.GetRequiredService<JobQueue>());
        return services;
    }
}
