using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>
/// The rendered overlay a graphics item composes: the completed <c>overlay</c> render job of the animation engine and the
/// exact bytes it promoted (a MOV of RGBA PNG frames). Pinned like B-roll media, so preview and export compose the same
/// bytes and a missing or changed file fails the render instead of being re-rendered silently.
/// </summary>
public sealed record SequenceGraphicsOverlay(Guid RenderJobId, string Sha256, long Bytes);

/// <summary>
/// One graphics item of <c>clipforge.sequence-document</c> v5: animation frames <c>[FromFrame, ToFrame)</c> of an immutable
/// revision shown at sequence frames <c>[StartFrame, EndFrame)</c>, one frame for one frame
/// (<c>EndFrame − StartFrame == ToFrame − FromFrame</c>).
/// </summary>
public sealed record SequenceGraphicsItem(Guid Id, Guid AnimationProjectId, Guid AnimationRevisionId, string DocumentSha256,
    int FromFrame, int ToFrame, long StartFrame, long EndFrame, SequenceGraphicsOverlay Overlay,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] double? Opacity = null);

/// <summary>The graphics track of a v5 document and the version of the projection underneath it (1–4).</summary>
public sealed record SequenceGraphicsDocument(int BaseVersion, IReadOnlyList<SequenceGraphicsItem> Items);

/// <summary>
/// What the API resolved for a <see cref="PutGraphics"/>: the revision (its fps, length and document hash) and the
/// completed overlay render of exactly <c>[OverlayStartFrame, OverlayEndFrame)</c>. The Core checks it against the
/// operation; it never reads the animation store itself.
/// </summary>
/// <param name="Format">The screen of the animation, written as in <see cref="SequenceDocument"/>: null is the vertical.</param>
public sealed record SequenceGraphicsSource(Guid AnimationProjectId, Guid AnimationRevisionId, string DocumentSha256, int Fps,
    int DurationFrames, int OverlayStartFrame, int OverlayEndFrame, SequenceGraphicsOverlay Overlay, string? Format = null);

public sealed record PutGraphics([property: JsonRequired] Guid Id, [property: JsonRequired] Guid AnimationProjectId,
    [property: JsonRequired] Guid AnimationRevisionId, [property: JsonRequired] int FromFrame, [property: JsonRequired] int ToFrame,
    [property: JsonRequired] long StartFrame, double? Opacity = null) : AssemblyOperation;

public sealed record DeleteGraphics([property: JsonRequired] Guid Id) : AssemblyOperation;

/// <summary>
/// Graphics track (F5 overlay mode, <c>docs/index.html#api-graficos-sequencia</c>). Like B-roll, items live on the absolute
/// output grid and survive segment edits; unlike B-roll they carry alpha and sit above every video layer (base video and
/// B-roll) and below captions and titles. The track never carries audio.
/// </summary>
/// <remarks>
/// Compatibility: v5 is written only while at least one graphics item exists. Removing the last item writes the
/// underlying projection again (<see cref="SequenceGraphicsDocument.BaseVersion"/>, 1–4) with its exact tracks, so
/// v1–v4 documents keep their bytes, their render graph and their review caches.
/// </remarks>
public static class SequenceGraphics
{
    public const int DocumentVersion = 5;
    public const string TrackId = "graphics:overlay";
    public const string TrackKind = "graphics";
    public const int MaxItems = 20;

    public const string IdInvalid = "sequence.graphics.id_invalid";
    public const string NotFound = "sequence.graphics.not_found";
    public const string RevisionNotFound = "sequence.graphics.revision_not_found";
    public const string OverlayMissing = "sequence.graphics.overlay_missing";
    public const string RangeInvalid = "sequence.graphics.range_invalid";
    public const string FpsMismatch = "sequence.graphics.fps_mismatch";
    public const string SizeMismatch = "sequence.graphics.size_mismatch";
    public const string PositionInvalid = "sequence.graphics.position_invalid";
    public const string Overlap = "sequence.graphics.overlap";
    public const string OpacityInvalid = "sequence.graphics.opacity_invalid";
    public const string Limit = "sequence.graphics.limit";

    /// <summary>The message format of every graphics error: Portuguese text, then the stable code in parentheses.</summary>
    public static ArgumentException Error(string code, string message) => new($"{message} ({code})");

    /// <summary>The document without its graphics track, at the version it had before the first item.</summary>
    public static SequenceDocument Strip(SequenceDocument document) => document.Graphics is not { } graphics
        ? document
        : document.Format is { } format ? SequenceFormat.Wrap(Strip(SequenceFormat.Strip(document)), format)
        : document with
        {
            Version = graphics.BaseVersion,
            Tracks = document.Tracks.Where(track => track.Id != TrackId).ToArray(),
            Graphics = null
        };

    public static SequenceDocument Project(SequenceDocument basis, string name, IReadOnlyList<SequenceGraphicsItem>? items)
    {
        if (basis.Format is { } format)
            return SequenceFormat.Wrap(Project(SequenceFormat.Strip(basis), name, items), format);
        var under = Strip(basis) with { Name = name };
        if (items is not { Count: > 0 }) return under;
        var ordered = items.OrderBy(item => item.StartFrame).ToArray();
        var layer = new SequenceTrack(TrackId, TrackKind, "frame", ordered.Select(item =>
            new SequenceItem($"graphics:{item.Id:N}", item.Id, item.StartFrame, item.EndFrame, null, null)).ToArray());
        var tracks = under.Tracks.ToList();
        // After the last video track (B-roll included): the render plan composes tracks in this order.
        tracks.Insert(tracks.FindLastIndex(track => track.Kind == "video") + 1, layer);
        return under with { Version = DocumentVersion, Tracks = tracks, Graphics = new(under.Version, ordered) };
    }

    /// <param name="format">The screen of the sequence, as in its document. It never changes after the first revision, so an item
    /// is compared with it only when it comes in.</param>
    internal static void Change(List<SequenceGraphicsItem> items, AssemblyOperation operation, SequenceGraphicsSource? source, string? format)
    {
        if (operation is DeleteGraphics delete)
        {
            var removed = items.RemoveAll(item => item.Id == delete.Id);
            if (removed == 0) throw Error(NotFound, "Item de gráfico não encontrado.");
            return;
        }

        var put = (PutGraphics)operation;
        if (put.Id == Guid.Empty || put.AnimationProjectId == Guid.Empty || put.AnimationRevisionId == Guid.Empty)
            throw Error(IdInvalid, "Informe IDs válidos para o item, o projeto e a revisão de animação.");
        if (source is null || source.AnimationRevisionId != put.AnimationRevisionId || source.AnimationProjectId != put.AnimationProjectId)
            throw Error(RevisionNotFound, "A revisão de animação não foi encontrada neste projeto de animação.");
        if (source.Fps != SequenceProjection.FrameRate.Numerator || SequenceProjection.FrameRate.Denominator != 1)
            throw Error(FpsMismatch, $"A animação roda a {source.Fps} fps e a sequência a 30 fps; o gráfico não reamostra o tempo.");
        // The overlay covers the screen pixel for pixel: another size would be stretched, cropped or left with bars.
        if (FrameFormat.Get(source.Format) is var drawing && FrameFormat.Get(format) is var screen && drawing != screen)
            throw Error(SizeMismatch, $"A animação é {Name(drawing)} e a sequência é {Name(screen)}. O gráfico entra do tamanho exato da " +
                "tela: use uma revisão da animação no formato da sequência.");
        if (put.FromFrame < 0 || put.ToFrame <= put.FromFrame || put.ToFrame > source.DurationFrames)
            throw Error(RangeInvalid, $"Escolha quadros da animação em [início, fim) dentro de 0–{source.DurationFrames}.");
        if (source.OverlayStartFrame != put.FromFrame || source.OverlayEndFrame != put.ToFrame)
            throw Error(OverlayMissing, "Renderize o overlay deste trecho da animação antes de inseri-lo (POST …/renders com profile overlay).");
        if (put.Opacity is { } opacity && !(double.IsFinite(opacity) && opacity > 0 && opacity <= 1))
            throw Error(OpacityInvalid, "A opacidade precisa estar em (0, 1]; omita o campo para 1.");
        if (put.StartFrame < 0 || put.StartFrame > SequenceAssembler.MaxFrame)
            throw Error(PositionInvalid, "O início do gráfico precisa estar na grade de saída da sequência.");
        // Opacity 1 is the default and is never written, so re-staging an item does not change its bytes.
        var item = new SequenceGraphicsItem(put.Id, put.AnimationProjectId, put.AnimationRevisionId, source.DocumentSha256,
            put.FromFrame, put.ToFrame, put.StartFrame, put.StartFrame + (put.ToFrame - put.FromFrame), source.Overlay,
            put.Opacity is 1 ? null : put.Opacity);
        var index = items.FindIndex(existing => existing.Id == put.Id);
        if (index >= 0) items[index] = item;
        else items.Add(item);
    }

    private static string Name(FrameFormat format) =>
        $"{(format == FrameFormat.Horizontal ? "deitada" : "vertical")} ({format.Width} × {format.Height})";

    internal static void Validate(IReadOnlyList<SequenceGraphicsItem> items, long duration)
    {
        if (items.Count > MaxItems) throw Error(Limit, $"A faixa de gráficos aceita até {MaxItems} itens.");
        long previousEnd = 0;
        foreach (var item in items.OrderBy(item => item.StartFrame))
        {
            if (item.StartFrame < 0 || item.EndFrame - item.StartFrame != item.ToFrame - item.FromFrame || item.EndFrame > duration)
                throw Error(PositionInvalid, "O gráfico precisa caber inteiro na sequência, com fim exclusivo até o último quadro.");
            if (item.StartFrame < previousEnd)
                throw Error(Overlap, "Os itens da faixa de gráficos não podem se sobrepor.");
            previousEnd = item.EndFrame;
        }
    }
}
