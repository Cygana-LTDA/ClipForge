using System.Runtime.InteropServices;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// What the screen needs to show a grade while it is being chosen (docs/index.html#cor-previa): the picture of a segment without its
/// colour, the table of the grade, and the same picture coloured by FFmpeg, to compare with. The browser only looks the table up: the
/// formulas have one implementation. Nothing here is saved.
/// </summary>
internal static class SequenceColorPreview
{
    /// <summary>The longest side of what goes to the screen. A smaller original is never enlarged.</summary>
    internal const int Side = 1280;
    /// <summary>Two frames a second to land on when the user jumps along the video.</summary>
    internal const int KeyframeInterval = 15;
    internal const string SourceRecipe = "color-source-1280-30fps-v1", SourceFile = "cor-fonte.mp4", SourceMode = "color-source";
    internal const string TableSizeHeader = "X-Color-Table-Size";

    internal static readonly string Fit = $"scale=w='min({Side},iw)':h='min({Side},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2:flags=area";

    /// <summary>The marks of the original stay out of an image, or the browser would change numbers that are already the ones of the screen.</summary>
    internal const string Unmarked = "format=rgb24,setparams=color_primaries=unknown:color_trc=unknown";

    /// <summary>Whatever the original says, or does not say, the video leaves in BT.709 and in the range of television, and says so:
    /// without the marks, each browser guesses a matrix by the size of the picture.</summary>
    internal const string Marked = "scale=flags=bicubic:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv";

    internal static GradeDocument Read(JsonElement grade)
    {
        var read = Grading.Read(grade.GetRawText());
        Grading.Validate(read);
        return read;
    }

    /// <summary>The table the render would use at one frame of the clock of the keys: 32-bit floats, little endian, red, green and blue of
    /// each point, red changing fastest. The size is the cube root of a twelfth of the bytes, and is also in <see cref="TableSizeHeader"/>.</summary>
    internal static (int Size, byte[] Values) Table(GradeDocument grade, long clock, CancellationToken ct)
    {
        if (clock < 0) throw new ArgumentException("frame: informe o quadro do relógio da animação, a partir de 0.");
        var table = GradeTable.Bake(Grading.At(grade, clock), SequenceGrades.Size(grade), ct: ct);
        // Every machine this runs on is little endian, and so is what the browser hands to the graphics card.
        return (table.Size, MemoryMarshal.AsBytes(table.Values.Span).ToArray());
    }

    /// <summary>The item of the original that a segment shows at a frame of the sequence.</summary>
    internal static (string TrackId, SequenceItem Item, SequenceSegment Segment) Find(SequenceDocument document, Guid segmentId, long frame)
    {
        var segment = document.Segments.SingleOrDefault(item => item.Id == segmentId) ?? throw new KeyNotFoundException("Trecho não encontrado nesta versão.");
        return document.Tracks.Where(track => track.Kind == "video" && track.Id != SequenceBroll.TrackId).SelectMany(track => track.Items.Select(item => (track.Id, item, segment)))
            .FirstOrDefault(entry => entry.item.SegmentId == segmentId && entry.item.Source is not null && entry.item.Start <= frame && frame < entry.item.End) is { item: not null } found
            ? found : throw new ArgumentException($"frame: escolha um quadro de {segment.StartFrame} a {segment.EndFrame - 1}, onde este trecho tem imagem.");
    }
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>One frame of the original as a segment shows it, before the crop and the fit, with a grade or without any.</summary>
    /// <param name="table">Null leaves the colours of the original.</param>
    internal async Task<byte[]> ColorFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, GradeFile? table, string source, string work, CancellationToken ct)
    {
        const string output = "cor.png";
        var (arguments, graph) = plan.Compile(source, spec, output, video: true, audio: false, measure: false, image: true, wave: false,
            ["-map", "[still]", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1", output], sourceVideo: true, nearWindow: true);
        // Made smaller before the table, as the browser does with the picture it receives.
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit}," +
            $"{(table is null ? "" : SequenceRenderPlan.ThroughTable(table) + ",")}{SequenceColorPreview.Unmarked}[still]", ct);
        await RunGradedAsync(plan, table is null ? [] : [table], arguments, work, TimeSpan.FromMinutes(1), ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, output), ct);
    }

    /// <summary>A light video of the original as a segment shows it, without colour, text or sound, for the browser to colour.</summary>
    internal async Task<(string Name, string Type)> ColorSourceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string work, CancellationToken ct)
    {
        const string name = SequenceColorPreview.SourceFile;
        var (arguments, graph) = plan.Compile(source, spec, name, video: true, audio: false, measure: false, image: false, wave: false,
            ["-map", "[light]", "-c:v", "libx264", "-threads:v", "2", "-preset", "veryfast", "-crf", "20", "-g", $"{SequenceColorPreview.KeyframeInterval}",
                "-fps_mode", "passthrough", "-movflags", "+faststart", name], sourceVideo: true, nearWindow: true);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit},{SequenceColorPreview.Marked}[light]", ct);
        await runner.RunAsync("ffmpeg", arguments, ct, work, TimeSpan.FromMinutes(10));
        if (await ProbeAsync(work, name, ct) is not [{ Kind: "video", Codec: "h264" } video] || video.Frames != spec.EndFrame - spec.StartFrame)
            throw new InvalidDataException("O vídeo leve do trecho não cobre os quadros solicitados.");
        return (name, "video/mp4");
    }
}

public sealed partial class SequenceReviewService
{
    /// <summary>A frame of a segment without its grade, or with the one that is being chosen.</summary>
    /// <param name="frame">Of the sequence.</param>
    /// <param name="clock">Of the keys; null takes the one the saved segment has at this frame.</param>
    internal Task<byte[]> ColorFrameAsync(SequenceDocument document, Guid segmentId, long frame, GradeDocument? grade, long? clock, CancellationToken ct)
    {
        var (track, item, segment) = SequenceColorPreview.Find(document, segmentId, frame);
        if (clock < 0) throw new ArgumentException("clock: informe o quadro do relógio da animação, a partir de 0.");
        var now = clock ?? frame - segment.StartFrame + (document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segmentId)?.VideoFinish?.Offset ?? 0);
        var table = grade is null || !SequenceGrades.Acts(grade) ? null : SequenceGrades.Still(Grading.At(grade, now), SequenceGrades.Size(grade));
        // Only the original is read, so nothing else of the composition is opened or checked.
        return ImageAsync(document with { Broll = null, Graphics = null }, (plan, source, work, token) =>
            renderer.ColorFrameAsync(plan, new("frame", frame, frame + 1, [frame], track, item.Id, null), table, source, work, token),
            "Não foi possível ler este quadro do trecho.", ct);
    }
}
