using System.Globalization;
using System.Text.RegularExpressions;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

public sealed record SequenceQcFinding(string Code, string Severity, string Unit, long Start, long End,
    string Evidence, string? TrackId = null, string? ItemId = null);
public sealed record SequenceQcStream(string Kind, string Codec, int? Width, int? Height,
    long? Frames, int? SampleRate, double StartSeconds, double DurationSeconds);
public sealed record SequenceQcLimits(double BlackPixelFraction, double BlackLumaFraction, double ClipDbfs,
    double SyncSeconds, int CaptionMaxCharactersPerSecond, int CaptionMaxEstimatedLines, int CaptionMinFrames);
public sealed record SequenceQcReport(string Schema, int Version, string Status, long StartFrame, long EndFrame,
    SequenceQcLimits Limits, double? MixSamplePeakDbfs, bool SilentMix, IReadOnlyList<SequenceQcStream> Streams,
    IReadOnlyList<SequenceQcFinding> Findings);

internal static partial class SequenceQuality
{
    private static readonly SequenceQcLimits Limits = new(.98, .10, 0, 1d / SequenceRenderPlan.Fps, 20, 2, 15);

    internal static SequenceQcReport Inspect(SequenceRenderPlan plan, SequenceReviewSpec window, string diagnostics,
        IReadOnlyList<SequenceQcStream> streams, IReadOnlyList<SequenceTextWarning>? contrast = null)
    {
        var findings = new List<SequenceQcFinding>();
        var duration = window.EndFrame - window.StartFrame;
        var audioRate = SequenceRenderPlan.SamplesPerFrame;
        var sourceStreams = plan.Document.Source.Streams.ToDictionary(s => s.Index);
        var audio = plan.Document.Tracks.Where(t => t.Kind == "audio").SelectMany(t => t.Items).ToLookup(i => i.SegmentId);
        var video = plan.Document.Tracks.Where(t => t.Kind == "video").SelectMany(t => t.Items).ToLookup(i => i.SegmentId);
        var videoGaps = Gaps(video.SelectMany(g => g), window.StartFrame, window.EndFrame).ToArray();
        foreach (var track in plan.Document.Tracks.Where(t => t.Kind is "video" or "audio"))
        {
            var units = track.Unit == "sample" ? audioRate : 1;
            var from = window.StartFrame * units;
            var to = window.EndFrame * units;
            var overlaps = track.Items.Where(i => i.Start < to && i.End > from).ToArray();
            if (overlaps.Length == 0)
                findings.Add(new("empty_track", "info", track.Unit, from, to, "Nenhum item nesta faixa na janela.", track.Id));
            foreach (var item in overlaps)
            {
                if (track.Id == SequenceBroll.TrackId) continue; // B-roll blobs are verified by content hash before rendering.
                if (item.Source is not { } range || !sourceStreams.TryGetValue(range.StreamIndex, out var stream) ||
                    stream.Kind != track.Kind || range.StartPts >= range.EndPts)
                    findings.Add(new("track_source", "error", track.Unit, Math.Max(item.Start, from), Math.Min(item.End, to),
                        "Stream ou intervalo PTS incompatível com o item.", track.Id, item.Id));
            }
        }
        findings.AddRange(videoGaps.Select(g => new SequenceQcFinding("video_gap", "info", "frame", g.Start, g.End,
            "Nenhuma faixa de vídeo cobre estes quadros. A base da composição é preta.")));
        findings.AddRange(Gaps(audio.SelectMany(g => g), window.StartFrame * audioRate, window.EndFrame * audioRate)
            .Select(g => new SequenceQcFinding("audio_gap", "info", "sample", g.Start, g.End,
                "Nenhuma faixa de áudio cobre estas amostras. A base da mixagem é silêncio.")));
        foreach (Match match in BlackIntervals().Matches(diagnostics))
        {
            var start = Math.Clamp(Frame(match.Groups[1].Value), 0, duration);
            var end = Math.Clamp(Frame(match.Groups[2].Value), start, duration);
            if (end == start) continue;
            var from = start + window.StartFrame;
            var to = end + window.StartFrame;
            var expected = videoGaps.Any(g => g.Start <= from && g.End >= to);
            findings.Add(new("black_frames", expected ? "info" : "warning", "frame", from, to,
                "FFmpeg blackdetect. Pelo menos 98% dos pixels têm luma abaixo de 10% da faixa."));
        }
        var peakValues = SamplePeak().Matches(diagnostics).Select(m => m.Groups[1].Value).ToArray();
        if (peakValues.Length == 0) throw new InvalidDataException("FFmpeg não forneceu a medição de pico da mixagem.");
        var silent = peakValues.All(peak => peak == "-inf");
        var peak = silent ? (double?)null : peakValues.Where(p => p != "-inf").Max(Parse);
        if (peak >= Limits.ClipDbfs)
            findings.Add(new("clipping", "warning", "sample", window.StartFrame * audioRate, window.EndFrame * audioRate,
                FormattableString.Invariant($"Pico de amostra de {peak:0.00} dBFS na mixagem float, antes da codificação AAC.")));

        foreach (var segment in plan.Document.Segments.Where(s => s.StartFrame < window.EndFrame && s.EndFrame > window.StartFrame))
        {
            var v = video[segment.Id].FirstOrDefault(item => item.Source is not null);
            var a = audio[segment.Id].FirstOrDefault();
            if (v?.Source is null || a?.Source is null) continue;
            var vOffset = SourceSeconds(v.Source) - (decimal)v.Start / SequenceRenderPlan.Fps;
            var aOffset = SourceSeconds(a.Source) - (decimal)a.Start / SequenceRenderPlan.SampleRate;
            var difference = Math.Abs(vOffset - aOffset);
            if (difference > (decimal)Limits.SyncSeconds)
                findings.Add(new("sync_mapping", "warning", "frame", Math.Max(segment.StartFrame, window.StartFrame),
                    Math.Min(segment.EndFrame, window.EndFrame),
                    FormattableString.Invariant($"Diferença de {difference * 1000:0.00} ms no vínculo PTS/saída de A/V."), ItemId: v.Id));
        }
        var timingDelta = Math.Max(Math.Abs(streams[0].StartSeconds - streams[1].StartSeconds),
            Math.Abs(streams[0].DurationSeconds - streams[1].DurationSeconds));
        if (timingDelta > Limits.SyncSeconds + .000001)
            findings.Add(new("sync_streams", "error", "frame", window.StartFrame, window.EndFrame,
                FormattableString.Invariant($"Diferença de {timingDelta * 1000:0.00} ms entre início/duração dos streams codificados.")));

        var segmentById = plan.Document.Segments.ToDictionary(s => s.Id);
        var captions = plan.Document.Tracks.Where(t => t.Kind == "captions").SelectMany(t => t.Items)
            .Where(i => i.Start < window.EndFrame && i.End > window.StartFrame).ToArray();
        foreach (var cue in captions)
        {
            var style = plan.CaptionStyle(segmentById[cue.SegmentId]);
            var custom = plan.FinishedCaptionStyle(cue.SegmentId);
            var text = custom is null && style.Uppercase ? cue.Text!.ToUpperInvariant() : cue.Text!;
            var visibleCharacters = new StringInfo(text).LengthInTextElements;
            var cps = (double)visibleCharacters * SequenceRenderPlan.Fps / (cue.End - cue.Start);
            var nominalWidth = SequenceRenderPlan.VerticalWidth - 140;
            var charsPerLine = (int)(nominalWidth / ((custom?.Size ?? style.FontSize) * 0.62 + (custom?.Tracking ?? 0)));
            var lines = text.Replace("\r\n", "\n", StringComparison.Ordinal).Split('\n')
                .Sum(line => Math.Max(1, (new StringInfo(line).LengthInTextElements + charsPerLine - 1) / charsPerLine));
            var from = Math.Max(cue.Start, window.StartFrame);
            var to = Math.Min(cue.End, window.EndFrame);
            if (cps > Limits.CaptionMaxCharactersPerSecond || cue.End - cue.Start < Limits.CaptionMinFrames ||
                lines > Limits.CaptionMaxEstimatedLines)
                findings.Add(new("caption_readability", "warning", "frame", from, to,
                    FormattableString.Invariant($"{cps:0.0} caracteres/s, {cue.End - cue.Start} quadros e {lines} linha(s) estimada(s)."),
                    "captions", cue.Id));
            var collision = captions.FirstOrDefault(other => other.Id != cue.Id && other.Start < to && other.End > from);
            if (collision is not null)
                findings.Add(new("caption_overlap", "warning", "frame", Math.Max(from, collision.Start), Math.Min(to, collision.End),
                    $"Cues simultâneos. Confira a região da legenda com {collision.Id}.", "captions", cue.Id));
        }

        foreach (var warning in SequenceTextWarnings.Find(plan.Document, plan.Edits).Concat(contrast ?? []))
        {
            // A warning belongs to a stretch, not to a frame: report the part of it that this window shows.
            var items = plan.Document.Tracks.Where(track => track.Id == warning.TrackId).SelectMany(track => track.Items)
                .Where(item => (warning.ItemId is null || item.Id == warning.ItemId) &&
                    (warning.SegmentId is null || item.SegmentId == warning.SegmentId) &&
                    item.Start < window.EndFrame && item.End > window.StartFrame).ToArray();
            if (items.Length != 0)
                findings.Add(new(warning.Code.Replace('-', '_'), "warning", "frame",
                    Math.Max(window.StartFrame, items.Min(item => item.Start)), Math.Min(window.EndFrame, items.Max(item => item.End)),
                    warning.Message, warning.TrackId, warning.ItemId));
        }

        var status = findings.Any(f => f.Severity == "error") ? "fail" : findings.Any(f => f.Severity == "warning") ? "review" : "pass";
        return new("clipforge.sequence-qc", 1, status, window.StartFrame, window.EndFrame, Limits, peak, silent, streams,
            findings.OrderBy(f => f.Unit == "sample" ? f.Start / audioRate : f.Start).ToArray());

        decimal SourceSeconds(SequenceSourceRange range)
        {
            var tb = sourceStreams[range.StreamIndex].TimeBase;
            return (decimal)range.StartPts * tb.Numerator / tb.Denominator;
        }
    }

    private static IEnumerable<(long Start, long End)> Gaps(IEnumerable<SequenceItem> items, long start, long end)
    {
        var cursor = start;
        foreach (var item in items.Where(i => i.Start < end && i.End > start).OrderBy(i => i.Start))
        {
            if (item.Start > cursor) yield return (cursor, item.Start);
            cursor = Math.Max(cursor, item.End);
        }
        if (cursor < end) yield return (cursor, end);
    }

    private static long Frame(string value) => (long)Math.Round(Parse(value) * SequenceRenderPlan.Fps);
    private static double Parse(string value) => double.Parse(value, CultureInfo.InvariantCulture);

    [GeneratedRegex(@"black_start:([-\d.e+]+) black_end:([-\d.e+]+) black_duration:")]
    private static partial Regex BlackIntervals();
    [GeneratedRegex(@"Peak level dB:\s*(-inf|[-+]?\d+(?:\.\d+)?)")]
    private static partial Regex SamplePeak();
}
