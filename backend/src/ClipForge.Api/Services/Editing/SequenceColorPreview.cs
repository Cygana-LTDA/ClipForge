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
    /// <summary>A sixtieth of the calculation and of the bytes of 129 points: tenths of a second become a few milliseconds.</summary>
    internal const int DraftSize = 33;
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

    /// <summary>What a segment is drawn with: its own grade, or both grades as <c>{ segment, sequence }</c>, in the order of the render. Either may be null.</summary>
    internal static SequenceColorChoice ReadBoth(JsonElement body)
    {
        if (body.ValueKind != JsonValueKind.Object || !body.TryGetProperty("segment", out _) && !body.TryGetProperty("sequence", out _)) return new(Read(body), null, false);
        if (body.EnumerateObject().FirstOrDefault(field => field.Name is not ("segment" or "sequence")) is { Value.ValueKind: not JsonValueKind.Undefined } other)
            throw new ArgumentException($"Envie só segment e sequence, sem {other.Name}.");
        var whole = One("sequence");
        if (whole is not null) SequenceFinishing.RequireNoMasks(whole);
        return new(One("segment"), whole, true);

        GradeDocument? One(string name) => body.TryGetProperty(name, out var grade) && grade.ValueKind != JsonValueKind.Null ? Read(grade) : null;
    }

    /// <summary>The tables the render would use at one frame of the clock of the keys, in the order they are applied and one right after the other: 32-bit
    /// floats, little endian, red, green and blue of each point, red changing fastest. Their sizes are in <see cref="TableSizeHeader"/>, between commas.
    /// Nearly always there is one, and its size is also the cube root of a twelfth of the bytes.</summary>
    /// <param name="draft">For the moment in which the hand moves a control of the conversion itself: its table has <see cref="DraftSize"/> points, not 129.</param>
    /// <param name="reread">The picture on the screen was read as BT.601 and the render reads BT.709: the first table takes one to the other.</param>
    /// <returns>When some mask needs a picture, the tables of each of <see cref="Steps"/>, one after the other.</returns>
    internal static (int[] Sizes, byte[] Values) Tables(GradeDocument grade, long clock, IReadOnlyDictionary<string, CubeLut>? luts, CancellationToken ct, bool reread = false, bool draft = false)
    {
        if (clock < 0) throw new ArgumentException("frame: informe o quadro do relógio da animação, a partir de 0.");
        var steps = GradeSteps.HasPlaces(grade) ? GradeSteps.Of(grade).Steps : null;
        // The other matrix is put right in the first table, and a mask in the first step would mix it with a picture that was not.
        if (reread && steps is [{ Mixes: true }, ..]) throw new ArgumentException("A gravação está em Log e a primeira camada tem máscara. Ponha a conversão (log) antes dela, ou use a imagem do quadro.");
        var stages = steps?.SelectMany(step => SequenceGrades.Stages(step.Part, luts, ct)).ToArray() ?? SequenceGrades.Stages(grade, luts, ct);
        // An imported table keeps its points: with others, its corners would be cut.
        if (draft) stages = [.. stages.Select(stage => SequenceGrades.Tables(stage.Part).Any() ? stage : stage with { Size = stage.Size == GradeTable.MaxSize ? DraftSize : stage.Size })];
        var values = new byte[stages.Sum(stage => SequenceGrades.TableBytes(stage.Size))];
        var place = 0;
        foreach (var stage in stages)
        {
            // Every machine this runs on is little endian, and so is what the browser hands to the graphics card.
            var exact = Grading.Compile(Grading.At(stage.Part, clock), CubeLut.Context(SequenceGrades.Find(luts)));
            var first = reread && place == 0;
            var made = !first && stage.Made?.Size == stage.Size ? stage.Made : GradeTable.Bake(first ? colour => exact(SequenceGrades.Reread(colour)) : exact, stage.Size, ct: ct);
            var table = MemoryMarshal.AsBytes(made.Values.Span);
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

/// <summary>The colours that are being chosen for a segment and are not saved yet.</summary>
/// <param name="Whole">Both were given, and a null one is no colour. If not, the one of the sequence was not spoken of, and the finished video keeps the saved one.</param>
internal sealed record SequenceColorChoice(GradeDocument? Segment, GradeDocument? Sequence, bool Whole);

/// <summary>A grade at one frame, ready to be drawn over a still picture.</summary>
/// <param name="Halation">Null when no light spreads; everything is then in <paramref name="Tables"/>.</param>
/// <param name="After">What is applied over the halo.</param>
internal sealed record SequenceColorLook(IReadOnlyList<GradeFile> Tables, GradeEffect? Halation, IReadOnlyList<GradeFile> After);

public sealed partial class SequenceReviewRenderer
{
    /// <summary>One frame of the original as a segment shows it, before the crop and the fit, with a grade or without any.</summary>
    /// <param name="looks">Drawn one over the other: the one of the segment and the one of the sequence. With nothing in them, the colours of the original stay.</param>
    internal async Task<byte[]> ColorFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, IReadOnlyList<SequenceColorLook> looks, string source, string work, CancellationToken ct)
    {
        const string output = "cor.png";
        List<GradeFile> tables = [.. looks.SelectMany(look => look.Tables.Concat(look.After))];
        var log = tables.Any(table => SequenceGrades.FromLog(table.Grade)) && await IsSilentAsync(source, ct);
        // Sixteen bits until the end: a conversion stretches the ten of the recording, and through eight the steps would show in a sky. The picture without
        // the grade goes the same way, so that it and its table give the one with the grade.
        var (arguments, graph) = plan.Compile(source, spec, output, video: true, audio: false, measure: false, image: true, wave: false,
            ["-map", "[still]", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1", output], sourceVideo: true, nearWindow: true, pixels: "yuv420p16le");
        // Made smaller before the table, as the browser does with the picture it receives. With a halo it is made smaller at the end: a small lamp loses its light
        // when it shrinks, and the glow here has to be the one of the video. It also goes through the eight bits and the halved chroma of the video, which show on the
        // hard edge of a lamp.
        var drawn = new List<string> { graph };
        if (looks.All(look => look.Halation is null)) drawn.Add($"[video]{SequenceColorPreview.Fit},{SequenceRenderPlan.ThroughTables(tables, log)},{SequenceColorPreview.Unmarked}[still]");
        else
        {
            var line = $"[video]{SequenceRenderPlan.ThroughTables([], log)}";
            foreach (var look in looks)
            {
                line += SequenceRenderPlan.Lookups(look.Tables);
                if (look.Halation is not { } halation) continue;
                var name = $"h{drawn.Count}";
                drawn.Add($"{line}[corrected{name}]");
                drawn.AddRange(SequenceEffects.Halo(halation, $"corrected{name}", $"halo{name}", name, tables));
                line = $"[halo{name}]null{SequenceRenderPlan.Lookups(look.After)}";
            }
            drawn.Add($"{line},{SequenceColorPreview.Marked},{SequenceColorPreview.Fit},{SequenceRenderPlan.Rgb},{SequenceColorPreview.Unmarked}[still]");
        }
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), string.Join(";\n", drawn), ct);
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
    /// <param name="whole">The grade of the sequence, which comes after the one of the segment and whose keys count the frames of the sequence.</param>
    internal async Task<byte[]> ColorFrameAsync(SequenceDocument document, Guid segmentId, long frame, GradeDocument? grade, long? clock, CancellationToken ct, GradeDocument? whole = null)
    {
        var (track, item, now) = Place(document, segmentId, frame, clock);
        if (grade is not null && GradeSteps.HasPlaces(grade))
            return await MaskedAsync(document, segmentId, frame, whole is null ? [grade] : [grade, whole], GradeMasks.NeedsPerson(grade), (plan, spec, source, work, token) =>
                renderer.MaskedFrameAsync(plan, spec, whole is null ? [(grade, now)] : [(grade, now), (whole, frame)], source, work, token), ct);
        SequenceColorLook[] looks = [await LookAsync(grade, now, ct), await LookAsync(whole, frame, ct)];
        // Only the original is read, so nothing else of the composition is opened or checked: a saved colour whose imported table is not here has to be seen to be changed.
        return await ImageAsync(document with { Broll = null, Graphics = null, Assembly = Uncoloured(document.Assembly) }, (plan, source, work, token) =>
            renderer.ColorFrameAsync(plan, new("frame", frame, frame + 1, [frame], track, item.Id, null), looks, source, work, token),
            "Não foi possível ler este quadro do trecho.", ct);
    }

    private static SequenceAssembly? Uncoloured(SequenceAssembly? assembly) => assembly is null ? null : assembly with
    {
        Grade = null,
        Segments = [.. assembly.Segments.Select(segment => segment.VideoFinish is { } finish ? segment with { VideoFinish = finish with { Settings = finish.Settings with { Grade = null } } } : segment)]
    };

    /// <summary>The same frame as the finished video has it, with everything over it: the only image that shows the grain, which belongs to the screen and not to the recording.
    /// It is drawn by the graph of the export.</summary>
    /// <param name="chosen">What is being chosen; null keeps the saved ones.</param>
    internal async Task<byte[]> FinalColorFrameAsync(SequenceDocument document, Guid segmentId, long frame, SequenceColorChoice? chosen, CancellationToken ct)
    {
        SequenceColorPreview.Find(document, segmentId, frame);
        if (chosen is not null)
        {
            var assembly = document.Assembly ?? throw new ArgumentException("final: este trecho ainda não foi aberto na montagem. Grave uma versão da sequência antes.");
            var finish = assembly.Segments.Single(entry => entry.Input.Id == segmentId).VideoFinish;
            // By the operations that would save it, so a grade that shows here is one that can be saved.
            var choices = new List<AssemblyOperation>();
            if (chosen.Segment is not null || finish?.Settings.Grade is not null)
                choices.Add(new SetVideoFinish(segmentId, (finish?.Settings ?? await FramingAsync(document, segmentId, ct)) with { Grade = chosen.Segment }, finish is not null));
            if (chosen.Whole && (chosen.Sequence is not null || assembly.Grade is not null)) choices.Add(new SetSequenceGrade(chosen.Sequence));
            if (choices.Count > 0)
                document = document with
                {
                    Assembly = SequenceAssembler.Apply(assembly, choices, document.Source.Streams.Any(stream => stream.Kind == "audio"),
                        new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>(), ct)
                };
        }
        return await FinishedFrameAsync(document, frame, ct);
    }

    /// <summary>The framing that a segment without a finish gets when its first one is saved.</summary>
    private async Task<VideoFinish> FramingAsync(SequenceDocument document, Guid segmentId, CancellationToken ct)
    {
        if (document.Segments.Single(item => item.Id == segmentId).EditRevisionId is not { } edit) return SequenceService.SegmentFraming(null, document);
        await using var db = await factory.CreateDbContextAsync(ct);
        var rows = await ReadRenderEditsAsync(db, document.Source.ProjectId, [edit], ct);
        return SequenceService.SegmentFraming(EditRevisionService.Parse(rows[edit]), document);
    }

    private async Task<SequenceColorLook> LookAsync(GradeDocument? grade, long clock, CancellationToken ct)
    {
        if (grade is null || !SequenceGrades.Acts(grade)) return new([], null, []);
        var luts = await LutsAsync([grade], ct);
        if (!GradeEffects.Halates(grade)) return new(Tables(grade), null, []);
        var (before, after) = GradeEffects.Split(grade);
        return new(Tables(before), grade.Halation, Tables(after));

        IReadOnlyList<GradeFile> Tables(GradeDocument part) => !Grading.Acts(part) ? []
            : [.. SequenceGrades.Stages(part, luts, ct).Select(stage => SequenceGrades.Still(Grading.At(stage.Part, clock), stage.Size, luts))];
    }

    /// <summary>The imported tables of some grades, read and checked. A service without a catalog has none, and says which one is missing.</summary>
    /// <exception cref="SequenceMediaException">One of them is not on this computer.</exception>
    private Task<IReadOnlyDictionary<string, CubeLut>> LutsAsync(IEnumerable<GradeDocument> grades, CancellationToken ct) => ColorLuts.OpenAsync(luts, grades, ct);
}
