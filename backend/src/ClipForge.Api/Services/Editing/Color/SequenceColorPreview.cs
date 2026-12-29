using System.Runtime.InteropServices;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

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
        // A draft does not say where its clock starts, and that of a stretched segment starts before zero. Saving checks it.
        Grading.Validate(read, first: -SequenceAssembler.MaxFrame);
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
        if (clock < 0) throw EditRefusal.Field("frame", "Informe o quadro do relógio da animação, a partir de 0.");
        var steps = GradeSteps.HasPlaces(grade) ? GradeSteps.Of(grade).Steps : null;
        // The other matrix is put right in the first table, and a mask in the first step would mix it with a picture that was not.
        if (reread && steps is [{ Mixes: true }, ..]) throw EditRefusal.Of(EditRefusal.LogUnderMask, "A gravação está em Log e a primeira camada tem máscara. Ponha a conversão (log) antes dela, ou use a imagem do quadro.");
        var stages = steps?.SelectMany(step => SequenceGrades.Stages(step.Part, luts, ct)).ToArray() ?? SequenceGrades.Stages(grade, luts, ct);
        // An imported table keeps its points: with others, its corners would be cut.
        if (draft) stages = [.. stages.Select(stage => SequenceGrades.Tables(stage.Part).Any() ? stage : stage with { Size = stage.Size == GradeTable.MaxSize ? DraftSize : stage.Size })];
        var values = new byte[stages.Sum(stage => GradeMotion.Bytes(stage.Size))];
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
            ? found : throw EditRefusal.Field("frame", $"Escolha um quadro de {segment.StartFrame} a {segment.EndFrame - 1}, onde este trecho tem imagem.");
    }
}

/// <summary>The colours that are being chosen for a segment and are not saved yet.</summary>
/// <param name="Whole">Both were given, and a null one is no colour. If not, the one of the sequence was not spoken of, and the finished video keeps the saved one.</param>
internal sealed record SequenceColorChoice(GradeDocument? Segment, GradeDocument? Sequence, bool Whole);

/// <summary>A grade at one frame, ready to be drawn over a still picture.</summary>
/// <param name="Halation">Null when no light spreads; everything is then in <paramref name="Tables"/>.</param>
/// <param name="After">What is applied over the halo.</param>
internal sealed record SequenceColorLook(IReadOnlyList<GradeFile> Tables, GradeEffect? Halation, IReadOnlyList<GradeFile> After);
