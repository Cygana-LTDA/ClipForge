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
    internal const string SourceRecipe = "color-source-1280-30fps-v2", SourceFile = "cor-fonte.mp4", SourceMode = "color-source";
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
        SequenceFinishing.RequireStillConversions(read);
        return read;
    }

    /// <summary>The tables the render would use at one frame of the clock of the keys, in the order they are applied and one right after the other: 32-bit
    /// floats, little endian, red, green and blue of each point, red changing fastest. Their sizes are in <see cref="TableSizeHeader"/>, between commas.
    /// Nearly always there is one, and its size is also the cube root of a twelfth of the bytes.</summary>
    /// <param name="reread">The picture on the screen was read as BT.601 and the render reads BT.709: the first table takes one to the other.</param>
    /// <returns>When some mask needs a picture, the tables of each of <see cref="Steps"/>, one after the other.</returns>
    internal static (int[] Sizes, byte[] Values) Tables(GradeDocument grade, long clock, IReadOnlyDictionary<string, CubeLut>? luts, CancellationToken ct, bool reread = false)
    {
        if (clock < 0) throw new ArgumentException("frame: informe o quadro do relógio da animação, a partir de 0.");
        var steps = GradeSteps.HasPlaces(grade) ? GradeSteps.Of(grade).Steps : null;
        // The other matrix is put right in the first table, and a mask in the first step would mix it with a picture that was not.
        if (reread && steps is [{ Mixes: true }, ..]) throw new ArgumentException("A gravação está em Log e a primeira camada tem máscara. Ponha a conversão (log) antes dela, ou use a imagem do quadro.");
        var stages = steps?.SelectMany(step => SequenceGrades.Stages(step.Part, luts, ct)).ToArray() ?? SequenceGrades.Stages(grade, luts, ct);
        var values = new byte[stages.Sum(stage => SequenceGrades.TableBytes(stage.Size))];
        var place = 0;
        foreach (var stage in stages)
        {
            // Every machine this runs on is little endian, and so is what the browser hands to the graphics card.
            var exact = Grading.Compile(Grading.At(stage.Part, clock), CubeLut.Context(SequenceGrades.Find(luts)));
            var first = reread && place == 0;
            var table = MemoryMarshal.AsBytes(GradeTable.Bake(first ? colour => exact(SequenceGrades.Reread(colour)) : exact, stage.Size, ct: ct).Values.Span);
            table.CopyTo(values.AsSpan(place));
            place += table.Length;
        }
        return ([.. stages.Select(stage => stage.Size)], values);
    }

    /// <summary>How the tables of a grade with masks join. Null without one: then they only follow each other.</summary>
    internal static ColorSteps? Steps(GradeDocument grade, IReadOnlyDictionary<string, CubeLut>? luts, CancellationToken ct)
    {
        if (!GradeSteps.HasPlaces(grade)) return null;
        var plan = GradeSteps.Of(grade);
        return new(plan.Base, [.. plan.Steps.Select(step => new ColorStep(SequenceGrades.Stages(step.Part, luts, ct).Count, step.FromBase, step.Mask is null ? null : step.LayerId, step.Strength))]);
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
    /// <param name="tables">Empty leaves the colours of the original.</param>
    internal async Task<byte[]> ColorFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, IReadOnlyList<GradeFile> tables, string source, string work, CancellationToken ct)
    {
        const string output = "cor.png";
        var log = tables.Any(table => SequenceGrades.FromLog(table.Grade)) && await IsSilentAsync(source, ct);
        // Sixteen bits until the end: a conversion stretches the ten of the recording, and through eight the steps would show in a sky. The picture without
        // the grade goes the same way, so that it and its table give the one with the grade.
        var (arguments, graph) = plan.Compile(source, spec, output, video: true, audio: false, measure: false, image: true, wave: false,
            ["-map", "[still]", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1", output], sourceVideo: true, nearWindow: true, pixels: "yuv420p16le");
        // Made smaller before the table, as the browser does with the picture it receives.
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit}," +
            $"{(tables.Count == 0 ? SequenceRenderPlan.Rgb : SequenceRenderPlan.ThroughTables(tables, log))},{SequenceColorPreview.Unmarked}[still]", ct);
        await RunGradedAsync(plan, tables, arguments, work, TimeSpan.FromMinutes(1), ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, output), ct);
    }

    /// <summary>A light video of the original as a segment shows it, without colour, text or sound, for the browser to colour.</summary>
    internal async Task<(string Name, string Type)> ColorSourceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string work, CancellationToken ct)
    {
        const string name = SequenceColorPreview.SourceFile;
        // From one matrix to another FFmpeg passes by RGB on its own, in eight bits and with the colour of the nearest sample: a third of the picture was off by
        // more than two levels. In BT.709 already, there is nothing to convert, and going to RGB and back would only lose.
        var ordinary = (await ReadColorAsync(source, ct)).Matrix == "bt709";
        var (arguments, graph) = plan.Compile(source, spec, name, video: true, audio: false, measure: false, image: false, wave: false,
            ["-map", "[light]", "-c:v", "libx264", "-threads:v", "2", "-preset", "veryfast", "-crf", "20", "-g", $"{SequenceColorPreview.KeyframeInterval}",
                "-fps_mode", "passthrough", "-movflags", "+faststart", name], sourceVideo: true, nearWindow: true, pixels: ordinary ? "yuv420p" : "yuv420p16le");
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit},{(ordinary ? "" : SequenceRenderPlan.Rgb + ",")}{SequenceColorPreview.Marked}[light]", ct);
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
    internal async Task<byte[]> ColorFrameAsync(SequenceDocument document, Guid segmentId, long frame, GradeDocument? grade, long? clock, CancellationToken ct)
    {
        if (grade is not null && GradeSteps.HasPlaces(grade))
            return await MaskedAsync(document, segmentId, frame, grade, clock, GradeMasks.NeedsPerson(grade), (plan, spec, at, source, work, token) =>
                renderer.MaskedFrameAsync(plan, spec, grade, at, source, work, token), ct);
        var (track, item, now) = Place(document, segmentId, frame, clock);
        var files = grade is null || !SequenceGrades.Acts(grade) ? [] : await TablesAsync(grade, now, ct);
        // Only the original is read, so nothing else of the composition is opened or checked.
        return await ImageAsync(document with { Broll = null, Graphics = null }, (plan, source, work, token) =>
            renderer.ColorFrameAsync(plan, new("frame", frame, frame + 1, [frame], track, item.Id, null), files, source, work, token),
            "Não foi possível ler este quadro do trecho.", ct);
    }

    private async Task<IReadOnlyList<GradeFile>> TablesAsync(GradeDocument grade, long clock, CancellationToken ct)
    {
        var luts = await LutsAsync([grade], ct);
        return [.. SequenceGrades.Stages(grade, luts, ct).Select(stage => SequenceGrades.Still(Grading.At(stage.Part, clock), stage.Size, luts))];
    }

    /// <summary>The imported tables of some grades, read and checked. A service without a catalog has none, and says which one is missing.</summary>
    /// <exception cref="SequenceMediaException">One of them is not on this computer.</exception>
    private Task<IReadOnlyDictionary<string, CubeLut>> LutsAsync(IEnumerable<GradeDocument> grades, CancellationToken ct) => ColorLuts.OpenAsync(luts, grades, ct);
}
