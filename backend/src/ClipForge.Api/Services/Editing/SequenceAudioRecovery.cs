using System.Text.Json;

namespace ClipForge.Api.Services.Editing;

public sealed record SequenceAudioRecoveryReport(string Schema, int Version, Guid RevisionId, string Signature,
    long StartSample, long EndSample, int SampleRate, string Method, int ReductionDb, int NoiseFloorDb,
    SequenceReviewArtifact Before, SequenceReviewArtifact After);

public sealed partial class SequenceReviewRenderer
{
    internal const string AudioRecoveryRecipe = Recipe + "/audio-recovery-v1";
    internal const string AudioRecoverySchema = "clipforge.sequence-audio-recovery";
    private const string RecoveryMethod = "afftdn";
    private const int ReductionDb = 12;
    private const int NoiseFloorDb = -42;
    private const int DelaySamples = 1200;
    internal const int ContextFrames = 2;
    internal const string BeforeRecovery = "antes.wav";
    internal const string AfterRecovery = "reduzido.wav";

    internal async Task<SequenceAudioRecoveryReport> RecoverAudioAsync(SequenceRenderPlan plan, SequenceReviewSpec spec,
        Guid revisionId, string signature, string source, string work, string publish, Func<int, Task> progress, CancellationToken ct)
    {
        var start = spec.StartFrame * SequenceRenderPlan.SamplesPerFrame;
        var end = spec.EndFrame * SequenceRenderPlan.SamplesPerFrame;
        var context = spec with
        {
            StartFrame = Math.Max(0, spec.StartFrame - ContextFrames),
            EndFrame = spec.EndFrame + Math.Min(ContextFrames, plan.Document.DurationFrames - spec.EndFrame)
        };
        var offset = start - context.StartFrame * SequenceRenderPlan.SamplesPerFrame;
        var length = end - start;
        var (arguments, graph) = plan.Compile(source, context, "", video: false, audio: true,
            measure: false, image: false, wave: true, outputArguments:
            ["-map", "[before]", "-c:a", "pcm_s16le", BeforeRecovery, "-map", "[after]", "-c:a", "pcm_s16le", AfterRecovery]);

        // afftdn emits two 600-sample hops of latency at 48 kHz. Feed nearby context and
        // flush at EOF, then remove the delay before comparing positions on the sequence clock.
        var filter = FormattableString.Invariant(
            $"[audio]asplit[plain][restore];[plain]{Trim(offset)}[before];[restore]apad=pad_len={2 * DelaySamples},{RecoveryMethod}=nr={ReductionDb}:nf={NoiseFloorDb}:tn=0:gs=5,{Trim(offset + DelaySamples)}[after]");
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph + ";\n" + filter, ct);
        await runner.RunAsync("ffmpeg", arguments, ct, work, TimeSpan.FromMinutes(3));
        await progress(75);
        return new(AudioRecoverySchema, 1, revisionId, signature, start, end, SequenceRenderPlan.SampleRate,
            RecoveryMethod, ReductionDb, NoiseFloorDb, await ConfirmWaveAsync(BeforeRecovery), await ConfirmWaveAsync(AfterRecovery));

        string Trim(long first) => FormattableString.Invariant($"atrim=start_sample={first}:end_sample={first + length},asetpts=N/SR/TB");

        async Task<SequenceReviewArtifact> ConfirmWaveAsync(string name)
        {
            var streams = await ProbeAsync(work, name, ct);
            if (streams is not [{ Kind: "audio", Codec: "pcm_s16le", SampleRate: SequenceRenderPlan.SampleRate } stream] ||
                Math.Abs(stream.DurationSeconds - ExpectedSeconds(spec)) > .000001)
                throw new InvalidDataException("Os WAV da comparação devem cobrir as mesmas amostras.");
            var path = Path.Combine(work, name);
            var artifact = await SequenceReviewService.DescribeArtifactAsync(path, name, "audio/wav", ct);
            File.Move(path, Path.Combine(publish, name));
            return artifact;
        }
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>The same stretch without and with the noise taken away.</summary>
    private sealed class AudioRecoverySteps : ReviewSteps
    {
        internal override async Task<(string Name, string Type)> MakeAsync(ReviewRun run) => await run.WriteReportAsync("recuperacao-de-audio.json",
            await run.Renderer.RecoverAudioAsync(run.Plan, run.Spec, run.RevisionId, run.Signature, run.Source, run.Scratch, run.Publish, run.ProgressAsync, run.Ct));

        internal override async Task<bool> IsWholeAsync(SequenceReviewService service, SequenceReviewReceipt receipt, Stream file, CancellationToken ct)
        {
            var report = await ReadAudioRecoveryAsync(file, receipt, ct);
            await using (await service.OpenRecoveryWaveAsync(receipt, report.Before, ct)) { }
            await using (await service.OpenRecoveryWaveAsync(receipt, report.After, ct)) { }
            return true;
        }
    }

    internal async Task<(FileStream Stream, SequenceReviewArtifact Artifact)> OpenAudioRecoveryAsync(Guid projectId, Guid revisionId,
        Guid jobId, string side, CancellationToken ct)
    {
        var (stream, receipt) = await OpenAsync(projectId, revisionId, jobId, ct);
        await using (stream)
        {
            if (receipt.Spec.Mode != SequenceReviewRequest.AudioRecoveryMode)
                throw new KeyNotFoundException("A execução não contém uma comparação de áudio.");
            var report = await ReadAudioRecoveryAsync(stream, receipt, ct);
            var artifact = side switch
            {
                "before" => report.Before,
                "after" => report.After,
                _ => throw new KeyNotFoundException("Versão da escuta não encontrada.")
            };
            return (await OpenRecoveryWaveAsync(receipt, artifact, ct), artifact);
        }
    }

    private static async Task<SequenceAudioRecoveryReport> ReadAudioRecoveryAsync(Stream file, SequenceReviewReceipt receipt,
        CancellationToken ct)
    {
        SequenceAudioRecoveryReport? report;
        try { report = await JsonSerializer.DeserializeAsync<SequenceAudioRecoveryReport>(file, SequenceReviewJson.Options, ct); }
        catch (JsonException) { throw new SequenceMediaException("O manifesto da comparação de áudio está inválido."); }
        if (report is not { Schema: SequenceReviewRenderer.AudioRecoverySchema, Version: 1 } ||
            report.RevisionId != receipt.RevisionId || report.Signature != receipt.Signature ||
            report.SampleRate != SequenceRenderPlan.SampleRate ||
            report.StartSample != receipt.Spec.StartFrame * SequenceRenderPlan.SamplesPerFrame ||
            report.EndSample != receipt.Spec.EndFrame * SequenceRenderPlan.SamplesPerFrame ||
            report.Before is not { Name: SequenceReviewRenderer.BeforeRecovery, ContentType: "audio/wav" } ||
            report.After is not { Name: SequenceReviewRenderer.AfterRecovery, ContentType: "audio/wav" })
            throw new SequenceMediaException("O manifesto da comparação de áudio está inválido.");
        return report;
    }

    private Task<FileStream> OpenRecoveryWaveAsync(SequenceReviewReceipt receipt, SequenceReviewArtifact artifact, CancellationToken ct) =>
        VerifiedFile.OpenAsync(Path.Combine(ResultFolder(receipt.ProjectId, receipt.OwnerJobId), artifact.Name),
            artifact.Bytes, artifact.Sha256, "O WAV confirmado está ausente ou alterado. Solicite outra comparação da mesma janela.", ct);
}
