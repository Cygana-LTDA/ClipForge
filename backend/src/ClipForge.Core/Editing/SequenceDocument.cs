using System.Text.Json.Serialization;
using ClipForge.Core.Audio;

namespace ClipForge.Core.Editing;

public sealed record SequenceRate(int Numerator, int Denominator)
{
    public decimal SecondsFor(long units) => (decimal)units * Denominator / Numerator;
    public long CeilingUnitsAt(decimal seconds) => (long)decimal.Ceiling(seconds * Numerator / Denominator);
}

public sealed record SequenceSourceStream(int Index, string Kind, SequenceRate TimeBase,
    long? StartPts, long? DurationTicks, int? SampleRate);

public sealed record SequenceSource(Guid ProjectId, string FileName, string Sha256,
    long OriginMicroseconds, long DurationMicroseconds, IReadOnlyList<SequenceSourceStream> Streams);

public sealed record SequenceTranscript(Guid RevisionId, string ContentHash, Guid? CandidateId,
    int? StartWordIndex, int? EndWordIndex);

public sealed record SequenceSegment(Guid Id, Guid? EditRevisionId, Guid? ClipId, string Label,
    decimal SourceStartSeconds, decimal SourceEndSeconds, long StartFrame, long EndFrame,
    SequenceTranscript? Transcript);

public sealed record SequenceSourceRange(int StreamIndex, long StartPts, long EndPts);

public sealed record SequenceItem(string Id, Guid SegmentId, long Start, long End,
    SequenceSourceRange? Source, string? Text,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionPosition? Position = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? AssetId = null);

public sealed record SequenceTrack(string Id, string Kind, string Unit, IReadOnlyList<SequenceItem> Items);

/// <summary>An immutable projection of ordered segments, with half-open intervals in each track's unit.</summary>
/// <remarks>Null <see cref="Broll"/>, <see cref="Graphics"/>, <see cref="Format"/> and <see cref="Original"/> are not written, so older
/// documents keep their bytes. A null format is the vertical (<see cref="SequenceFormat"/>), which never has an <see cref="Original"/>.</remarks>
public sealed record SequenceDocument(string Schema, int Version, Guid SequenceId, string Name,
    SequenceRate FrameRate, int AudioSampleRate, long DurationFrames, SequenceSource Source,
    IReadOnlyList<SequenceSegment> Segments, IReadOnlyList<SequenceTrack> Tracks,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceAssembly? Assembly = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceBrollDocument? Broll = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceGraphicsDocument? Graphics = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Format = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceOriginal? Original = null)
{
    // The projection whose clocks and rules the visual layers preserve (1–3): B-roll records it under v4 and graphics
    // under v5; with both, graphics.baseVersion is 4 and broll.baseVersion holds the assembly version.
    [JsonIgnore] public int BaseVersion => Broll?.BaseVersion ?? Graphics?.BaseVersion ??
        (Format is null ? Version : SequenceFormat.BaseVersion(this));
    [JsonIgnore] public SequenceGeometry Geometry => SequenceGeometry.For(Format);
}

public sealed record CaptionPosition([property: JsonRequired] double X, [property: JsonRequired] double Y);

public sealed record SequenceCaption(string Id, decimal StartSeconds, decimal EndSeconds, string Text,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] CaptionPosition? Position = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<CaptionWord>? Words = null);

public sealed record SequenceSegmentInput(Guid Id, Guid? EditRevisionId, Guid? ClipId, string Label,
    decimal StartSeconds, decimal EndSeconds, SequenceTranscript? Transcript, IReadOnlyList<SequenceCaption> Captions);

public static class SequenceProjection
{
    public const string Schema = "clipforge.sequence-document";
    public const int Version = 1;
    internal static readonly SequenceRate FrameRate = new(30, 1);
    internal static readonly SequenceRate AudioRate = new(AudioFormat.SampleRate, 1);
    private const decimal Microseconds = 1_000_000m;

    public static SequenceDocument Build(Guid sequenceId, string name, SequenceSource source,
        IReadOnlyList<SequenceSegmentInput> inputs, string? format = null, SequenceOriginal? original = null)
    {
        var segments = new List<SequenceSegment>(inputs.Count);
        var video = new List<SequenceItem>();
        var audio = new List<SequenceItem>();
        var captions = new List<SequenceItem>();
        var cursor = 0L;
        foreach (var input in inputs)
        {
            var length = input.EndSeconds - input.StartSeconds;
            // Append at the next output frame. Fractional tails leave at most one frame of padding;
            // audio samples are derived independently inside that frame-aligned segment.
            var endFrame = cursor + FrameRate.CeilingUnitsAt(length);
            segments.Add(new(input.Id, input.EditRevisionId, input.ClipId, input.Label,
                input.StartSeconds, input.EndSeconds, cursor, endFrame, input.Transcript));
            foreach (var stream in source.Streams)
            {
                var isVideo = stream.Kind == "video";
                var item = MapStream(source, stream, input, cursor, isVideo ? FrameRate : AudioRate);
                if (item is not null) (isVideo ? video : audio).Add(item);
            }

            foreach (var cue in input.Captions)
            {
                // Preserve the intersection with the cut, including cues shorter than one output frame.
                var start = (long)decimal.Floor(cue.StartSeconds * FrameRate.Numerator / FrameRate.Denominator);
                var end = FrameRate.CeilingUnitsAt(Math.Min(cue.EndSeconds, length));
                if (start < end)
                    captions.Add(new($"{input.Id:N}:caption:{cue.Id}", input.Id, cursor + start, cursor + end, null, cue.Text));
            }
            cursor = endFrame;
        }

        return SequenceFormat.Wrap(new(Schema, Version, sequenceId, name, FrameRate, AudioRate.Numerator, cursor, source, segments,
            [new("video", "video", "frame", video), new("audio", "audio", "sample", audio),
                new("captions", "captions", "frame", captions)], Original: original), format);
    }

    internal static SequenceItem? MapStream(SequenceSource source, SequenceSourceStream stream,
        SequenceSegmentInput segment, long startFrame, SequenceRate outputRate, bool assembly = false)
    {
        var origin = source.OriginMicroseconds / Microseconds;
        var inTime = origin + segment.StartSeconds;
        var outTime = origin + segment.EndSeconds;
        // ffprobe time_base is seconds per tick. A source PTS is never derived from its average FPS.
        var tickRate = new SequenceRate(stream.TimeBase.Denominator, stream.TimeBase.Numerator);
        var start = Math.Max(inTime, stream.StartPts is long pts ? tickRate.SecondsFor(pts) : origin);
        var end = Math.Min(outTime, origin + source.DurationMicroseconds / Microseconds);
        if (stream is { StartPts: long streamStart, DurationTicks: long duration })
            end = Math.Min(end, tickRate.SecondsFor(streamStart + duration));
        if (start >= end) return null;

        var startPts = tickRate.CeilingUnitsAt(inTime);
        if (stream.StartPts is long firstPts) startPts = Math.Max(startPts, firstPts);
        var endPts = tickRate.CeilingUnitsAt(Math.Min(outTime, origin + source.DurationMicroseconds / Microseconds));
        if (stream is { StartPts: long first, DurationTicks: long ticks }) endPts = Math.Min(endPts, first + ticks);
        if (startPts >= endPts) return null;
        // Use the exact whole-frame offset. Dividing it to seconds first could round up another sample.
        var outputOrigin = startFrame * outputRate.Numerator / FrameRate.Numerator;
        var outputStart = outputOrigin + (assembly ? AssemblyUnits(outputRate, start - inTime) : outputRate.CeilingUnitsAt(start - inTime));
        var outputEnd = outputOrigin + (assembly ? AssemblyUnits(outputRate, end - inTime) : outputRate.CeilingUnitsAt(end - inTime));
        if (outputStart >= outputEnd) return null;
        return new($"{segment.Id:N}:{stream.Kind}", segment.Id,
            outputStart, outputEnd, new(stream.Index, startPts, endPts), null);
    }

    internal static long AssemblyUnits(SequenceRate rate, decimal seconds, bool floor = false)
    {
        var units = seconds * rate.Numerator / rate.Denominator;
        var nearest = decimal.Round(units);
        // A frame divided by 30 recurs in decimal. Keep that approximation from adding an
        // extra frame or audio sample when converting back to the output grids.
        if (nearest != 0 && Math.Abs(units - nearest) < 0.0000000000001m) return (long)nearest;
        return (long)(floor ? decimal.Floor(units) : decimal.Ceiling(units));
    }
}
