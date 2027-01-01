using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record SequencePauseRequest([property: JsonRequired] Guid PerceptionJobId,
    [property: JsonRequired] string AlertId, [property: JsonRequired] int MarginFrames)
{
    internal const int DefaultMarginFrames = 5;
    internal const int MinMarginFrames = 2;
    internal const int MaxMarginFrames = 30;

    internal void Validate()
    {
        if (PerceptionJobId == Guid.Empty || string.IsNullOrEmpty(AlertId) || AlertId.Length > 80 ||
            !AlertId.StartsWith("silence-", StringComparison.Ordinal) ||
            MarginFrames is < MinMarginFrames or > MaxMarginFrames)
            throw new ArgumentException("Escolha um alerta de silêncio e uma margem de 2 a 30 quadros por borda.");
    }
}

public sealed record SequencePauseReport(string Schema, int Version, Guid RevisionId, string Signature,
    Guid PerceptionJobId, string PerceptionSignature, string AlertId, Guid SegmentId, Guid TranscriptRevisionId,
    string TranscriptSha256, AssemblyWord LeftWord, AssemblyWord RightWord, int MarginFrames, long CutStartFrame,
    long CutEndFrame, long ListenStartFrame, long ListenEndFrameBefore, long ListenEndFrameAfter,
    IReadOnlyList<AssemblyOperation> Operations, SequenceReviewArtifact Before, SequenceReviewArtifact After);

internal sealed record SequencePausePlan(AssemblySegment Segment, AssemblyTranscript Transcript, AssemblyWord Left,
    AssemblyWord Right, long From, long To, long ListenStart, long ListenEnd, AssemblyOperation[] Operations);

internal static class SequencePause
{
    internal const string Schema = "clipforge.sequence-pause-cut";
    internal const string Manifest = "encurtamento-de-pausa.json";
    internal const string Before = "pausa-antes.wav";
    internal const string After = "pausa-depois.wav";
    internal const string Recipe = SequenceReviewRenderer.Recipe + "/pause-cut-v1";
    private const long ReviewContextFrames = 24;
    private const long MinRemovedFrames = 3;
    private const decimal MaxAnchorDriftSeconds = .5m;

    internal static SequenceSegment SelectSegment(SequenceDocument document, SequencePerceptionReport report, SequencePerceptionAlert alert)
    {
        const int samplesPerFrame = SequenceRenderPlan.SamplesPerFrame;
        if (alert is not { Kind: "silence", Clock: "sample", CoveredByGap: false } ||
            alert.Start <= report.StartFrame * samplesPerFrame || alert.End >= report.EndFrame * samplesPerFrame)
            throw new SequenceMediaException("O silêncio precisa estar inteiro dentro da janela e coberto por áudio de origem.");
        if (alert.Annotation.Origins is not [var origin] || origin.OutputStart != alert.Start || origin.OutputEnd != alert.End)
            throw new SequenceMediaException("O silêncio precisa pertencer a um único trecho de áudio.");
        var segment = document.Segments.SingleOrDefault(item => item.Id == origin.SegmentId);
        if (segment?.Transcript is not { } pin || pin != origin.Transcript)
            throw new SequenceMediaException("O trecho precisa de uma revisão de transcrição já vinculada com palavras indexadas.");
        return segment;
    }

    internal static SequencePausePlan Plan(SequenceDocument document, SequenceAssembly assembly, SequencePerceptionReport report,
        SequencePerceptionAlert alert, SequencePauseRequest request, AssemblyTranscript transcript, Guid revisionId)
    {
        var selected = SelectSegment(document, report, alert);
        var segment = assembly.Segments.Single(item => item.Input.Id == selected.Id);
        if (selected.Transcript is not { } pin || transcript.RevisionId != pin.RevisionId || transcript.ContentHash != pin.ContentHash)
            throw new SequenceMediaException("O hash ou o ID da transcrição não corresponde ao vínculo da sequência.");
        // Both anchors come from the immutable source clock. Perception supplies the observed
        // quiet interval and the projected segment, but never supplies word timestamps.
        var sourceStart = ToSourceSeconds(alert.Start);
        var sourceEnd = ToSourceSeconds(alert.End);
        var midpoint = (sourceStart + sourceEnd) / 2;
        var left = transcript.Words.Where(word => word.EndSeconds <= midpoint).MaxBy(word => word.Index);
        var right = transcript.Words.FirstOrDefault(word => word.StartSeconds >= midpoint);
        // A seam on the frame grid is up to 33 ms after the word that starts there, which is still of this segment.
        left = left is null ? null : SequenceSeams.Inside(segment, left);
        right = right is null ? null : SequenceSeams.Inside(segment, right);
        if (left is null || right is null || right.Index != left.Index + 1 ||
            left.EndSeconds <= left.StartSeconds || right.EndSeconds <= right.StartSeconds ||
            Math.Abs(left.EndSeconds - sourceStart) > MaxAnchorDriftSeconds ||
            Math.Abs(right.StartSeconds - sourceEnd) > MaxAnchorDriftSeconds ||
            transcript.Words.Any(word => word.Index != left.Index && word.Index != right.Index &&
                word.StartSeconds < right.StartSeconds && word.EndSeconds > left.EndSeconds))
            throw new SequenceMediaException("Não há duas palavras consecutivas e inequívocas da revisão fixada nas bordas desta pausa.");
        var leftEdge = Math.Max(left.EndSeconds, sourceStart);
        var rightEdge = Math.Min(right.StartSeconds, sourceEnd);
        // Round toward the interior. The kept margin is a minimum even when a syllable
        // or the quiet boundary lands between frames.
        var from = segment.StartFrame + (long)decimal.Ceiling(ToLocalFrames(leftEdge)) + request.MarginFrames;
        var to = segment.StartFrame + (long)decimal.Floor(ToLocalFrames(rightEdge)) - request.MarginFrames;
        if (from <= segment.StartFrame || to >= segment.EndFrame || to - from < MinRemovedFrames)
            throw new SequenceMediaException("Com esta margem a pausa não tem três quadros seguros para remover.");
        if (segment.Audio is null || segment.Video is null ||
            segment.Audio.Fade is { } fade && (from - segment.StartFrame < fade.InFrames || segment.EndFrame - to < fade.OutFrames) ||
            segment.Video.Fade is { } videoFade && (from - segment.StartFrame < videoFade.InFrames || segment.EndFrame - to < videoFade.OutFrames) ||
            segment.VideoFinish?.Settings.Transition is { } transition && from - segment.StartFrame < transition.Frames)
            throw new SequenceMediaException("As bordas precisam estar no mesmo trecho de áudio e vídeo, fora de fades e transições.");
        var leftFrame = segment.StartFrame + (long)decimal.Floor(ToLocalFrames(left.StartSeconds));
        var rightFrame = segment.StartFrame + (long)decimal.Ceiling(ToLocalFrames(right.EndSeconds));
        var audio = document.Tracks.Where(track => track.Kind == "audio").SelectMany(track => track.Items)
            .Where(item => item.Source is not null && item.Start < rightFrame * SequenceRenderPlan.SamplesPerFrame &&
                item.End > leftFrame * SequenceRenderPlan.SamplesPerFrame).ToArray();
        if (audio is not [var item] || item.SegmentId != segment.Input.Id ||
            item.Start > leftFrame * SequenceRenderPlan.SamplesPerFrame || item.End < rightFrame * SequenceRenderPlan.SamplesPerFrame)
            throw new SequenceMediaException("As palavras das duas bordas exigem cobertura contínua e sem áudio sobreposto.");

        var middleId = Id("silence");
        var followingId = Id("following");
        AssemblyOperation[] operations = [new SplitSegment(segment.Input.Id, middleId, from),
            new SplitSegment(middleId, followingId, to), new DeleteSegment(middleId, "close")];
        var listenStart = Math.Max(segment.StartFrame, Math.Min(from - ReviewContextFrames, leftFrame));
        var listenEnd = Math.Min(segment.EndFrame, Math.Max(to + ReviewContextFrames, rightFrame));
        return new(segment, transcript, left, right, from, to, listenStart, listenEnd, operations);

        decimal ToSourceSeconds(long sample) => segment.Input.StartSeconds +
            (sample - segment.StartFrame * SequenceRenderPlan.SamplesPerFrame) / (decimal)SequenceRenderPlan.SampleRate;
        decimal ToLocalFrames(decimal seconds) => (seconds - segment.Input.StartSeconds) * SequenceRenderPlan.Fps;
        Guid Id(string role)
        {
            var seed = FormattableString.Invariant($"{revisionId:N}/{alert.Id}/{from}/{to}/{role}");
            return new Guid(SHA256.HashData(Encoding.UTF8.GetBytes(seed)).AsSpan(0, 16));
        }
    }
}

public sealed partial class SequenceReviewRenderer
{
    internal async Task<SequencePauseReport> ComparePauseAsync(SequenceRenderPlan original, SequenceRenderPlan proposed,
        SequenceReviewSpec spec, SequencePausePlan pause, SequenceReviewReceipt perception, Guid revisionId, string signature,
        string source, string work, string publish, Func<int, Task> progress, CancellationToken ct)
    {
        var start = pause.ListenStart;
        var end = pause.ListenEnd;
        var endAfter = end - (pause.To - pause.From);
        var before = await RenderWaveAsync(original, SequencePause.Before, end);
        await progress(65);
        var after = await RenderWaveAsync(proposed, SequencePause.After, endAfter);
        return new(SequencePause.Schema, 1, revisionId, signature, spec.Pause!.PerceptionJobId, perception.Signature,
            spec.Pause.AlertId, pause.Segment.Input.Id, pause.Transcript.RevisionId, pause.Transcript.ContentHash,
            pause.Left, pause.Right, spec.Pause.MarginFrames, pause.From, pause.To, start, end, endAfter,
            pause.Operations, before, after);

        async Task<SequenceReviewArtifact> RenderWaveAsync(SequenceRenderPlan plan, string name, long stop)
        {
            var sample = spec with { Mode = "audio", StartFrame = start, EndFrame = stop };
            await RenderGraphAsync(plan, sample, source, work, name, wave: true, ct: ct);
            var wav = Path.Combine(work, name);
            var artifact = await DescribeReviewWaveAsync(work, wav, name, sample, ct);
            File.Move(wav, Path.Combine(publish, name));
            return artifact;
        }
    }
}
