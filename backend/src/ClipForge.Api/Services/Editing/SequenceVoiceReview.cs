using System.Text.Json;

namespace ClipForge.Api.Services.Editing;

/// <summary><c>clipforge.sequence-voice-comparison</c> v1: the same samples of the mix without and with the treatment of the voice.</summary>
/// <param name="BeforeLufs">Loudness of the window as it is without the treatment; null when there is too little sound to measure.</param>
/// <param name="AfterLufs">The same with the treatment.</param>
/// <param name="BeforeGainDb">What was taken from this side so that both play at the same loudness. The louder one comes down, so
/// listening never clips; one of the two gains is always 0, and none of them exists in the video.</param>
public sealed record SequenceVoiceComparisonReport(string Schema, int Version, Guid RevisionId, string Signature, long StartSample,
    long EndSample, int SampleRate, decimal? BeforeLufs, decimal? AfterLufs, decimal BeforeGainDb, decimal AfterGainDb,
    SequenceReviewArtifact Before, SequenceReviewArtifact After);

public sealed partial class SequenceReviewRenderer
{
    internal const string VoiceComparisonRecipe = Recipe + "/voice-comparison-v1";
    internal const string VoiceComparisonSchema = "clipforge.sequence-voice-comparison";
    internal const string VoiceComparisonManifest = "comparacao-de-voz.json";
    internal const string BeforeVoice = "voz-antes.wav";
    internal const string AfterVoice = "voz-depois.wav";

    internal async Task<SequenceVoiceComparisonReport> CompareVoiceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, Guid revisionId,
        string signature, string source, string work, string publish, Func<int, Task> progress, CancellationToken ct)
    {
        const string plain = "voice-before-float.wav", treated = "voice-after-float.wav";
        await RenderAsync(plan with { WithoutVoice = true }, plain);
        await progress(45);
        await RenderAsync(plan, treated);
        await progress(65);
        var before = (await MeasureLevelAsync(work, plain, ct)).IntegratedLufs;
        var after = (await MeasureLevelAsync(work, treated, ct)).IntegratedLufs;
        var difference = before - after ?? 0;
        var (beforeGain, afterGain) = (Math.Min(0, -difference), Math.Min(0, difference));
        return new(VoiceComparisonSchema, 1, revisionId, signature, spec.StartFrame * SequenceRenderPlan.SamplesPerFrame,
            spec.EndFrame * SequenceRenderPlan.SamplesPerFrame, SequenceRenderPlan.SampleRate, before, after, beforeGain, afterGain,
            await PublishAsync(plain, BeforeVoice, beforeGain), await PublishAsync(treated, AfterVoice, afterGain));

        async Task RenderAsync(SequenceRenderPlan side, string name)
        {
            // Floats, so that a peak above full scale is only cut after the volumes are matched.
            var (arguments, graph) = side.Compile(source, spec, "", video: false, audio: true, measure: false, image: false, wave: true,
                outputArguments: ["-map", "[audio]", "-c:a", "pcm_f32le", name]);
            await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph, ct);
            await runner.RunAsync("ffmpeg", arguments, ct, work, TimeSpan.FromMinutes(10));
        }

        async Task<SequenceReviewArtifact> PublishAsync(string input, string name, decimal gain)
        {
            var path = Path.Combine(publish, name);
            await RunAudioLevelAsync(["-i", input, "-af", FormattableString.Invariant($"volume={gain}dB"), "-c:a", "pcm_s16le", path], work, ct);
            return await DescribeReviewWaveAsync(work, path, name, spec, ct);
        }
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>The mix without and with the treatment of the voice.</summary>
    private sealed class VoiceComparisonSteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync(SequenceReviewRenderer.VoiceComparisonManifest,
            await run.Renderer.CompareVoiceAsync(run.Plan, run.Spec, run.RevisionId, run.Signature, run.Source, run.Scratch, run.Publish, run.ProgressAsync, run.Ct));

        internal override async Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct)
        {
            var report = await ReadVoiceComparisonAsync(file, receipt, ct);
            await using (await service.OpenRecoveryWaveAsync(receipt, report.Before, ct)) { }
            await using (await service.OpenRecoveryWaveAsync(receipt, report.After, ct)) { }
            return true;
        }
    }

    internal async Task<(FileStream Stream, SequenceReviewArtifact Artifact)> OpenVoiceComparisonAsync(Guid projectId, Guid revisionId,
        Guid jobId, string side, CancellationToken ct)
    {
        var (stream, receipt) = await OpenAsync(projectId, revisionId, jobId, ct);
        await using (stream)
        {
            if (receipt.Spec.Mode != SequenceReviewRequest.VoiceComparisonMode)
                throw new KeyNotFoundException("A execução não contém uma comparação do tratamento de voz.");
            var report = await ReadVoiceComparisonAsync(stream, receipt, ct);
            var artifact = side switch
            {
                "before" => report.Before,
                "after" => report.After,
                _ => throw new KeyNotFoundException("Versão da escuta não encontrada.")
            };
            return (await OpenRecoveryWaveAsync(receipt, artifact, ct), artifact);
        }
    }

    private static async Task<SequenceVoiceComparisonReport> ReadVoiceComparisonAsync(Stream file, SequenceReviewReceipt receipt,
        CancellationToken ct)
    {
        const string invalid = "O manifesto da comparação do tratamento de voz está inválido.";
        SequenceVoiceComparisonReport? report;
        try { report = await JsonSerializer.DeserializeAsync<SequenceVoiceComparisonReport>(file, SequenceReviewJson.Options, ct); }
        catch (JsonException) { throw new SequenceMediaException(invalid); }
        return report is { Schema: SequenceReviewRenderer.VoiceComparisonSchema, Version: 1, SampleRate: SequenceRenderPlan.SampleRate,
                Before: { Name: SequenceReviewRenderer.BeforeVoice, ContentType: "audio/wav" },
                After: { Name: SequenceReviewRenderer.AfterVoice, ContentType: "audio/wav" } } &&
            report.RevisionId == receipt.RevisionId && report.Signature == receipt.Signature &&
            report.StartSample == receipt.Spec.StartFrame * SequenceRenderPlan.SamplesPerFrame &&
            report.EndSample == receipt.Spec.EndFrame * SequenceRenderPlan.SamplesPerFrame
            ? report : throw new SequenceMediaException(invalid);
    }
}
