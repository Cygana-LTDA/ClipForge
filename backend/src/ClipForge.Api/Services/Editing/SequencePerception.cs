using System.Buffers.Binary;
using System.Globalization;
using System.Text.RegularExpressions;
using System.Text.Json.Serialization;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed record SequencePerceptionLimits(double SceneScore, double SilenceDbfs, int MinimumSilenceSamples, int MaxAlerts);
public sealed record SequencePerceptionOrigin(string TrackId, string ItemId, Guid SegmentId, string OutputUnit,
    long OutputStart, long OutputEnd, int StreamIndex, SequenceRate TimeBase, long ItemStartPts, long ItemEndPts,
    SequenceTranscript? Transcript, WordRange? WordSelection);
public sealed record SequencePerceptionAnnotation(string Text, IReadOnlyList<SequencePerceptionOrigin> Origins,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SequenceVisualDependency>? VisualAssets = null);
public sealed record SequencePerceptionAlert(string Id, string Kind, string Priority, string Clock, long Start, long End,
    string Method, double? SceneScore, bool? CoveredByGap, SequencePerceptionAnnotation Annotation, IReadOnlyList<long> Frames);
public sealed record SequencePerceptionFrame(long Frame, string Name, long Bytes, string Sha256);
public sealed record SequencePerceptionCount(string Kind, int Detected, int Returned);
public sealed record SequencePerceptionReport(string Schema, int Version, Guid RevisionId, string Signature, string SourceSha256,
    long StartFrame, long EndFrame, int FramesPerSecond, int SamplesPerSecond, SequencePerceptionLimits Limits,
    IReadOnlyList<SequencePerceptionCount> Counts, IReadOnlyList<SequencePerceptionAlert> Alerts,
    IReadOnlyList<SequencePerceptionFrame> Frames);

internal static partial class SequencePerception
{
    internal const string Schema = "clipforge.sequence-perception";
    private static readonly SequencePerceptionLimits Limits = new(.30, -45, 19_200, 24);
    private const int Fps = SequenceRenderPlan.Fps;
    private const int SampleRate = SequenceRenderPlan.SampleRate;
    private const int SamplesPerFrame = SequenceRenderPlan.SamplesPerFrame;
    private const int BytesPerSample = 2 * sizeof(float); // Stereo mix, before encoding.

    internal static SequencePerceptionReport Inspect(SequenceDocument document, SequenceReviewSpec window, Guid revisionId,
        string signature, string[] sceneMetadata, byte[] pcm, CancellationToken ct)
    {
        var start = window.StartFrame;
        var end = window.EndFrame;
        var sampleStart = start * SamplesPerFrame;
        var sampleEnd = end * SamplesPerFrame;
        var video = document.Tracks.Where(t => t.Kind == "video").ToArray();
        var audio = document.Tracks.Where(t => t.Kind == "audio").ToArray();
        var videoGaps = Gaps(video, start, end);
        var audioGaps = Gaps(audio, sampleStart, sampleEnd);
        var alerts = new List<SequencePerceptionAlert>();
        foreach (var gap in videoGaps)
            Add("video_gap", "high", "frame", gap.Start, gap.End, "track-coverage-v1",
                "Nenhuma faixa de vídeo cobre este intervalo.", video);
        foreach (var gap in audioGaps)
            Add("audio_gap", "high", "sample", gap.Start, gap.End, "track-coverage-v1",
                "Nenhuma faixa de áudio cobre este intervalo.", audio);

        foreach (var (frame, score) in ReadSceneScores(sceneMetadata, end - start))
        {
            var position = start + frame;
            if (frame == 0 || score < Limits.SceneScore) continue;
            var touchesGap = videoGaps.Any(gap => gap.Start <= position && gap.End > position - 1);
            if (touchesGap) continue; // A known coverage boundary already has a more specific alert.
            Add("scene_cut", "medium", "frame", position, position + 1, "ffmpeg-scene-v1",
                "Mudança visual entre quadros consecutivos da composição.", video, score);
        }
        foreach (var interval in ReadSilence(pcm, sampleEnd - sampleStart, ct))
        {
            var from = sampleStart + interval.Start;
            var to = sampleStart + interval.End;
            var gap = audioGaps.Any(range => range.Start <= from && range.End >= to);
            Add("silence", gap ? "low" : "medium", "sample", from, to, "stereo-peak-silence-v1",
                gap ? "Silêncio dentro de uma lacuna de áudio." : "Mixagem abaixo do limite nos dois canais.", audio,
                coveredByGap: gap);
        }
        var ordered = alerts.OrderBy(alert => alert.Priority switch { "high" => 0, "medium" => 1, _ => 2 })
            .ThenBy(alert => alert.Clock == "sample" ? alert.Start : alert.Start * SamplesPerFrame)
            .ThenBy(alert => alert.Kind, StringComparer.Ordinal).ToArray();
        var returned = ordered.Take(Limits.MaxAlerts).ToArray();
        var counts = new[] { "scene_cut", "silence", "video_gap", "audio_gap" }.Select(kind =>
            new SequencePerceptionCount(kind, ordered.Count(alert => alert.Kind == kind), returned.Count(alert => alert.Kind == kind))).ToArray();
        return new(Schema, 1, revisionId, signature, document.Source.Sha256, start, end, Fps, SampleRate, Limits, counts, returned, []);

        void Add(string kind, string priority, string clock, long from, long to, string method, string text,
            SequenceTrack[] tracks, double? score = null, bool? coveredByGap = null)
        {
            var audioClock = clock == "sample";
            var firstFrame = audioClock ? from / SamplesPerFrame : from;
            var lastFrame = audioClock ? (to - 1) / SamplesPerFrame : to - 1;
            // A scene alert is anchored to the incoming frame. Both sides are evidence and provenance.
            var contextStart = kind == "scene_cut" ? from - 1 : from;
            var origins = Origins(document, tracks, contextStart, to);
            var visual = audioClock ? [] : (document.Broll?.Items ?? []).Where(item => item.StartFrame < to && item.EndFrame > contextStart)
                .Select(item => new SequenceVisualDependency(item.Asset.Id, item.Asset.Media.Sha256)).Distinct().ToArray();
            long[] frames = kind == "scene_cut" ? [firstFrame - 1, firstFrame] :
                firstFrame == lastFrame ? [firstFrame] : [firstFrame, lastFrame];
            var id = FormattableString.Invariant($"{kind}-{from}-{to}");
            alerts.Add(new(id, kind, priority, clock, from, to, method, score, coveredByGap,
                new(text, origins, visual.Length == 0 ? null : visual), frames));
        }
    }

    private static SequencePerceptionOrigin[] Origins(SequenceDocument document, SequenceTrack[] tracks, long start, long end)
    {
        var segments = document.Segments.ToDictionary(segment => segment.Id);
        var streams = document.Source.Streams.ToDictionary(stream => stream.Index);
        var selections = document.Assembly?.Segments.Where(entry => entry.WordSelection is not null)
            .ToDictionary(entry => entry.Input.Id, entry => entry.WordSelection);
        // Native bounds belong to the linked source item. Rendering may sample or layer multiple PTS
        // into the same output frame, so do not manufacture an event-level source PTS or word interval.
        return tracks.SelectMany(track => track.Items.Where(item => item.Source is not null && item.Start < end && item.End > start)
            .Select(item => new SequencePerceptionOrigin(track.Id, item.Id, item.SegmentId, track.Unit,
                Math.Max(item.Start, start), Math.Min(item.End, end), item.Source!.StreamIndex,
                streams[item.Source.StreamIndex].TimeBase, item.Source.StartPts, item.Source.EndPts,
                segments[item.SegmentId].Transcript, selections?.GetValueOrDefault(item.SegmentId)))).ToArray();
    }

    internal static (long Start, long End)[] Gaps(SequenceTrack[] tracks, long start, long end)
    {
        var gaps = new List<(long, long)>();
        var cursor = start;
        foreach (var item in tracks.SelectMany(track => track.Items)
            .Where(item => (item.Source is not null || item.AssetId is not null) && item.Start < end && item.End > start)
            .OrderBy(item => item.Start))
        {
            if (item.Start > cursor) gaps.Add((cursor, item.Start));
            cursor = Math.Max(cursor, Math.Min(item.End, end));
        }
        if (cursor < end) gaps.Add((cursor, end));
        return gaps.ToArray();
    }

    internal static IEnumerable<(long Frame, double Score)> ReadSceneScores(string[] rows, long frameCount)
    {
        if (rows.LongLength != frameCount * 2)
            throw new InvalidDataException("A medição de cena não cobre todos os quadros da janela.");
        for (var index = 0; index < frameCount; index++)
        {
            var stamp = FrameStamp().Match(rows[2 * index]);
            var value = SceneValue().Match(rows[2 * index + 1]);
            if (!stamp.Success || !int.TryParse(stamp.Groups[1].Value, out var frame) || frame != index ||
                !int.TryParse(stamp.Groups[2].Value, out var pts) || pts != index ||
                !value.Success || !double.TryParse(value.Groups[1].Value, NumberStyles.AllowDecimalPoint,
                    CultureInfo.InvariantCulture, out var score) || score is < 0 or > 1)
                throw new InvalidDataException("O FFmpeg forneceu uma medição de cena inválida.");
            yield return (frame, score);
        }
    }

    private static IEnumerable<(long Start, long End)> ReadSilence(byte[] pcm, long sampleCount, CancellationToken ct)
    {
        if (pcm.LongLength != sampleCount * BytesPerSample)
            throw new InvalidDataException("A medição de silêncio não cobre todas as amostras da janela.");
        var threshold = Math.Pow(10, Limits.SilenceDbfs / 20);
        var start = 0;
        for (var sample = 0; sample < sampleCount; sample++)
        {
            if (sample % SampleRate == 0) ct.ThrowIfCancellationRequested();
            var offset = sample * BytesPerSample;
            var left = BinaryPrimitives.ReadSingleLittleEndian(pcm.AsSpan(offset, sizeof(float)));
            var right = BinaryPrimitives.ReadSingleLittleEndian(pcm.AsSpan(offset + sizeof(float), sizeof(float)));
            if (!float.IsFinite(left) || !float.IsFinite(right))
                throw new InvalidDataException("A amostra medida não é finita.");
            if (Math.Abs(left) <= threshold && Math.Abs(right) <= threshold) continue;
            if (sample - start >= Limits.MinimumSilenceSamples) yield return (start, sample);
            start = sample + 1;
        }
        if (sampleCount - start >= Limits.MinimumSilenceSamples) yield return (start, sampleCount);
    }

    [GeneratedRegex(@"^frame:\s*(\d+)\s+pts:\s*(\d+)\s+pts_time:")]
    private static partial Regex FrameStamp();

    [GeneratedRegex(@"^lavfi\.scene_score=(\d+(?:\.\d+)?)$")]
    private static partial Regex SceneValue();
}
