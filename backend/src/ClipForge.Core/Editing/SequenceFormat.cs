namespace ClipForge.Core.Editing;

/// <summary>
/// The format of a sequence. A vertical one never writes it, so its documents keep their versions and their bytes. Any other is
/// v6, a wrapper around the v1–v5 rules: a program from before the field refuses the document instead of opening it as vertical.
/// </summary>
/// <remarks>The wrapper needs no <c>baseVersion</c>: the layers a document has say which version is underneath.</remarks>
public static class SequenceFormat
{
    public const int DocumentVersion = 6;

    /// <summary>The name a document keeps for a requested format: null for the vertical, asked for by name or not.</summary>
    /// <exception cref="ArgumentException">The name is no format. The message is for the user.</exception>
    public static string? Stored(string? requested) => FrameFormat.Get(requested) == FrameFormat.Default ? null : requested;

    /// <summary>The format of the next revision: the first one chooses, and the following keep it.</summary>
    /// <param name="current">The document of the current revision, or null when the project has no sequence yet.</param>
    /// <exception cref="ArgumentException">Unknown format, or another one than the sequence has.</exception>
    public static string? Next(SequenceDocument? current, string? requested)
    {
        if (current is null) return Stored(requested);
        if (requested is not null && Stored(requested) != current.Format)
            throw new ArgumentException($"Esta sequência é {Label(current.Format)}, e o formato não muda depois da primeira versão. " +
                "Tire o campo format para continuar nela, ou use outro projeto para o outro formato.");
        return current.Format;
    }

    /// <summary>How a message to the user names a format.</summary>
    public static string Label(string? format)
    {
        var frame = FrameFormat.Get(format);
        return $"{(frame.Width > frame.Height ? "deitada" : "vertical")} ({frame.Width} × {frame.Height})";
    }

    /// <summary>The same document by the rules of v1–v5, or null when version and format contradict each other.</summary>
    public static SequenceDocument? Unwrap(SequenceDocument document) =>
        (document.Version == DocumentVersion) != (document.Format is not null) || document.Format is null && document.Original is not null ? null
        : document.Format is not { } format ? document
        : FrameFormat.All.Any(known => known != FrameFormat.Default && known.Name == format) ? Strip(document) : null;

    internal static SequenceDocument Strip(SequenceDocument document) => document.Format is null ? document
        : document with { Version = VersionUnder(document), Format = null };

    internal static SequenceDocument Wrap(SequenceDocument document, string? format) => format is null ? document
        : document with { Version = DocumentVersion, Format = format };

    private static int VersionUnder(SequenceDocument document) => document switch
    {
        { Graphics: not null } => SequenceGraphics.DocumentVersion,
        { Broll: not null } => SequenceBroll.DocumentVersion,
        _ => BaseVersion(document)
    };

    // v2 and v3 have the same rules; a wrapped assembly is always read as v3.
    internal static int BaseVersion(SequenceDocument document) =>
        document.Assembly is null ? SequenceProjection.Version : SequenceAssembler.FinishVersion;
}
