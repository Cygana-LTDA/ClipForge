using System.Globalization;
using System.Text.Json;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// The finished pieces of a long horizontal export (docs/index.html#exportacao-em-pedacos), so an interruption costs one piece and
/// not the whole video. The folder has the signature of the execution as its name: another original, revision, tool, font or asset is
/// another folder. A piece is a file and, written last, its receipt; without both, in full, it does not exist.
/// </summary>
internal sealed class SequencePieces(string folder)
{
    /// <summary>What an interrupted export may leave behind: the last ones, and not for long.</summary>
    internal const int KeptFolders = 3;
    internal static readonly TimeSpan KeptFor = TimeSpan.FromDays(7);

    internal string Folder => folder;

    /// <summary>The size of the piece, when it was made from exactly these inputs and its bytes are the same. Anything else is deleted,
    /// to be made again.</summary>
    /// <param name="made">SHA-256 of everything that FFmpeg received.</param>
    internal async Task<long?> FindAsync(string name, string made, CancellationToken ct)
    {
        Directory.CreateDirectory(folder);
        var path = Path.Combine(folder, name);
        try
        {
            var receipt = JsonSerializer.Deserialize<Receipt>(await File.ReadAllTextAsync(path + ".json", ct), SequenceReviewJson.Options);
            if (receipt?.Made == made && receipt.Bytes > 0)
            {
                await using var file = File.OpenRead(path);
                if (file.Length == receipt.Bytes && await SequenceReviewService.HashAsync(file, ct) == receipt.Sha256) return receipt.Bytes;
            }
        }
        catch (Exception error) when (error is FileNotFoundException or JsonException) { }
        File.Delete(path + ".json");
        File.Delete(path);
        return null;
    }

    /// <summary>Takes a piece that FFmpeg closed and ffprobe checked.</summary>
    internal async Task<long> PutAsync(string name, string made, string finished, CancellationToken ct)
    {
        var path = Path.Combine(folder, name);
        var artifact = await SequenceReviewService.DescribeArtifactAsync(finished, name, "video/quicktime", ct);
        File.Move(finished, path);
        var receipt = path + ".json";
        await File.WriteAllTextAsync(receipt + ".tmp", SequenceReviewJson.Write(new Receipt(made, artifact.Bytes, artifact.Sha256)), ct);
        File.Move(receipt + ".tmp", receipt);
        return artifact.Bytes;
    }

    /// <summary>Deletes what other exports of the project left, except the most recent ones.</summary>
    internal static void RemoveOld(string root, string current, DateTimeOffset now, Action<string> remove)
    {
        if (!Directory.Exists(root)) return;
        var others = new DirectoryInfo(root).EnumerateDirectories().Where(item => item.FullName != Path.GetFullPath(current))
            .OrderByDescending(item => item.LastWriteTimeUtc).ToArray();
        foreach (var (item, index) in others.Select((item, index) => (item, index)))
            if (index >= KeptFolders - 1 || now - item.LastWriteTimeUtc > KeptFor) remove(item.FullName);
    }

    private sealed record Receipt(string Made, long Bytes, string Sha256);
}

/// <summary>The disk a long export needs, checked before it starts and before each piece. The pieces and the video they are joined into
/// exist at the same time.</summary>
internal static class SequencePiecesDisk
{
    /// <summary>H.264 of a noisy 1920 × 1080 recording (measured: 103 KB a frame), with room. Only used until the first piece is ready.</summary>
    internal const long FrameBytes = 130_000;
    /// <summary>The sound of a piece: two channels of 32 bits, 1600 samples a frame.</summary>
    internal const long SoundBytes = 12_800;
    /// <summary>Left free for the rest of the machine.</summary>
    internal const long Reserve = 1_000_000_000;

    /// <param name="ready">Frames whose picture is ready.</param>
    /// <param name="readyBytes">The size of those on the disk.</param>
    /// <param name="soundReady">The sound is written before the picture.</param>
    /// <param name="grain">What the grain may add to the whole picture (<see cref="SequenceEffects.Grown"/>).</param>
    internal static long Needed(long frames, long ready, long readyBytes, bool soundReady, long grain = 0)
    {
        var frame = ready == 0 ? FrameBytes + grain / Math.Max(1, frames) : readyBytes / ready + 1;
        return (frames - ready) * frame + (soundReady ? 0 : frames * SoundBytes) + frames * frame;
    }

    /// <exception cref="SequenceDiskException">It does not fit.</exception>
    internal static void Require(long frames, long ready, long readyBytes, bool soundReady, long free, long grain = 0)
    {
        var needed = Needed(frames, ready, readyBytes, soundReady, grain) + Reserve;
        if (free < needed)
            throw new SequenceDiskException($"Não há espaço em disco para exportar este vídeo: ele pode usar até {Gigabytes(needed)} e há {Gigabytes(free)} livres. " +
                $"Libere pelo menos {Gigabytes(needed - free)} e peça de novo.");
    }

    /// <summary>The colour tables of an animated grade, one for each frame that changes, exist only while their window is drawn.</summary>
    /// <exception cref="SequenceDiskException">They do not fit.</exception>
    internal static void RequireTables(long bytes, long free)
    {
        if (bytes > 0 && free < bytes + Reserve)
            throw new SequenceDiskException($"Não há espaço em disco para a cor animada deste vídeo: ela usa até {Gigabytes(bytes + Reserve)} durante o render e há {Gigabytes(free)} livres. " +
                $"Libere pelo menos {Gigabytes(bytes + Reserve - free)} ou encurte a animação de cor.");
    }

    /// <summary>A mask that is kept, for a frame: one gigabyte holds some twenty minutes at 60 frames a second.</summary>
    private const long MaskBytes = 15_000;

    /// <summary>The cut-out of the person writes the masks of a block with nothing compressed, and then keeps the block small.</summary>
    /// <param name="blocks">The ones still to be made.</param>
    /// <param name="rate">Frames a second of the recording. Null counts 60, for a file that does not say.</param>
    /// <exception cref="SequenceDiskException">They do not fit.</exception>
    internal static void RequirePerson((int Width, int Height) mask, int blocks, double? rate, long free)
    {
        var frames = (long)Math.Ceiling((rate ?? 60) * PersonCut.BlockSeconds);
        var needed = frames * mask.Width * mask.Height + blocks * frames * MaskBytes + Reserve;
        if (free < needed)
            throw new SequenceDiskException($"Não há espaço em disco para recortar a pessoa deste trecho: o recorte pode usar até {Gigabytes(needed)} e há {Gigabytes(free)} livres. " +
                $"Libere pelo menos {Gigabytes(needed - free)} e peça de novo. O que já foi recortado continua guardado.");
    }

    // Rounded up, so that the number asked for is always enough.
    private static string Gigabytes(long bytes) => (Math.Ceiling(bytes / 1e8) / 10).ToString("0.0", CultureInfo.GetCultureInfo("pt-BR")) + " GB";
}

internal sealed class SequenceDiskException(string message) : SequenceMediaException(message);

public sealed partial class SequenceReviewRenderer
{
    internal const string PiecesRecipe = "/pieces-v1";
    /// <summary>In the receipt of a piece of picture that is drawn in stretches, whose command is not the one that was written for it. Bump when they, or the way they are encoded, change.</summary>
    internal const string StretchesRecipe = "stretches-v1";
    private const string PieceFile = "piece.mov";
    private const string UntaggedCanvas = ",setsar=1[base]";

    /// <summary>30 seconds of picture. An interruption costs at most this much, and a video of 20 minutes has 40.</summary>
    internal const int UsualPieceFrames = 900;
    internal int PieceFrames { get; init; } = UsualPieceFrames;
    /// <summary>The sound is quick and is always read from the start of each cut, for the filters of the voice. So it goes out in stretches as
    /// long as they can be: this many cuts, each one an input of FFmpeg. Windows takes a command of some 170.</summary>
    internal const int UsualSoundCuts = 60;
    internal int SoundCuts { get; init; } = UsualSoundCuts;
    /// <summary>The free space of the disk of a folder. A test puts its own.</summary>
    internal Func<string, long> FreeBytes { get; init; } = folder => new DriveInfo(Path.GetPathRoot(Path.GetFullPath(folder))!).AvailableFreeSpace;

    /// <summary>Only the horizontal is divided: the vertical goes out in one run, with the bytes it always had.</summary>
    internal bool InPieces(SequenceDocument document, SequenceReviewSpec spec) => InPieces(document, spec, PieceFrames);
    internal static bool InPieces(SequenceDocument document, SequenceReviewSpec spec, int frames) =>
        spec.Mode == "export" && SequenceHorizontal.Is(document.Format) && spec.EndFrame - spec.StartFrame > frames;

    /// <summary>
    /// Draws each window as a preview of it would, with the picture already encoded and the sound still in 32-bit floats, and joins them:
    /// the picture is copied and the sound is encoded once. The AAC is the one of an export in one run, byte for byte.
    /// </summary>
    internal async Task<(string Name, string Type)> ExportPiecesAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source,
        string work, SequencePieces pieces, Func<int, Task> progress, CancellationToken ct, int from = ProgressSpan.Prepared)
    {
        const string name = "sequencia.mp4";
        var frames = spec.EndFrame - spec.StartFrame;
        var grain = SequenceEffects.Grown(plan.Document).Most;
        SequencePiecesDisk.Require(frames, 0, 0, false, FreeBytes(work), grain);
        var canvas = await CanvasColorAsync(plan, source, ct);
        // The sound is quick; the picture is nearly all of the wait.
        var (hearing, drawing) = (new ProgressSpan(progress, from, from + 10), new ProgressSpan(progress, from + 10, ProgressSpan.Drawn));
        var sounds = new List<string>();
        foreach (var window in SoundWindows(plan.Document, spec))
        {
            sounds.Add($"s{sounds.Count:000}.mov");
            await PieceAsync(sounds[^1], window, sound: true, hearing);
        }
        var (ready, readyBytes, pictures) = (0L, 0L, new List<string>());
        foreach (var window in Windows(spec, PieceFrames))
        {
            SequencePiecesDisk.Require(frames, ready, readyBytes, true, FreeBytes(work), grain);
            pictures.Add($"v{pictures.Count:000}.mov");
            readyBytes += await PieceAsync(pictures[^1], window, sound: false, drawing);
            ready += window.EndFrame - window.StartFrame;
        }
        SequencePiecesDisk.Require(frames, ready, readyBytes, true, FreeBytes(work), grain);
        await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-loglevel", "error", "-xerror", "-n",
            .. await ListAsync("pictures.txt", pictures), .. await ListAsync("sounds.txt", sounds), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            .. SequenceRenderPlan.SoundCodec(SequenceRenderPlan.HeardMusic(plan.Document, spec) is not null), "-movflags", "+faststart",
            Path.Combine(work, name)], ct, pieces.Folder, TimeSpan.FromHours(1));
        await progress(94);
        ValidateMovie(plan.Geometry, spec, await ProbeAsync(work, name, ct));
        return (name, "video/mp4");

        async Task<long> PieceAsync(string piece, SequenceReviewSpec window, bool sound, ProgressSpan span)
        {
            var folder = Path.Combine(work, piece);
            Directory.CreateDirectory(folder);
            var grades = new List<GradeFile>();
            var arguments = await PreparePieceAsync(plan, window, source, canvas, sound, folder, ct, grades);
            var stretches = sound ? [] : Stretches(plan, window);
            var made = await MadeFromAsync(stretches.Count > 1 ? [.. arguments, StretchesRecipe] : arguments, folder, ct);
            if (await pieces.FindAsync(piece, made, ct) is not { } bytes)
            {
                Task DrawnAsync(double share) => ReachedAsync(window.StartFrame + share * (window.EndFrame - window.StartFrame));
                if (stretches.Count > 1)
                    await DrawInStretchesAsync(plan, window, stretches, source, canvas, folder, [], false, PieceOutput(window), DrawnAsync, ct);
                else await RunGradedAsync(plan, grades, arguments, folder, TimeSpan.FromHours(4), ct, new(window.EndFrame - window.StartFrame, sound, DrawnAsync));
                ValidatePiece(plan.Geometry, window, sound, await ProbeAsync(folder, PieceFile, ct));
                bytes = await pieces.PutAsync(piece, made, Path.Combine(folder, PieceFile), ct);
            }
            else Scheduling.JobMemoryMeter.NoteReused();       // nobody knows here whether it was the heavy one
            Directory.Delete(folder, recursive: true);
            await ReachedAsync(window.EndFrame);
            return bytes;

            Task ReachedAsync(double frame) => span.AtAsync((frame - spec.StartFrame) / frames);
        }

        async Task<string[]> ListAsync(string list, IEnumerable<string> names)
        {
            await File.WriteAllLinesAsync(Path.Combine(pieces.Folder, list), names.Select(piece => $"file '{piece}'"), ct);
            return ["-protocol_whitelist", "file", "-f", "concat", "-i", list];
        }
    }

    internal static IEnumerable<SequenceReviewSpec> Windows(SequenceReviewSpec spec, int frames)
    {
        for (var from = spec.StartFrame; from < spec.EndFrame; from += frames)
            yield return spec with { StartFrame = from, EndFrame = Math.Min(spec.EndFrame, from + frames) };
    }

    /// <summary>Whole pieces of picture, together while they have at most <see cref="SoundCuts"/>. One with more than that is divided where its cuts start.</summary>
    internal IReadOnlyList<SequenceReviewSpec> SoundWindows(SequenceDocument document, SequenceReviewSpec spec)
    {
        var windows = new List<SequenceReviewSpec>();
        foreach (var next in Windows(spec, PieceFrames).SelectMany(Divided))
        {
            if (windows.Count > 0 && windows[^1] with { EndFrame = next.EndFrame } is var together && Cuts(together) <= SoundCuts) windows[^1] = together;
            else windows.Add(next);
        }
        return windows;

        int Cuts(SequenceReviewSpec window) => document.Segments.Count(segment => segment.StartFrame < window.EndFrame && segment.EndFrame > window.StartFrame);
        IEnumerable<SequenceReviewSpec> Divided(SequenceReviewSpec window)
        {
            if (Cuts(window) <= SoundCuts) return [window];
            var starts = document.Segments.Select(segment => segment.StartFrame).Where(start => start > window.StartFrame && start < window.EndFrame)
                .Append(window.StartFrame).Distinct().Order().ToArray();
            return starts.Select((start, index) => window with { StartFrame = start, EndFrame = index + 1 < starts.Length ? starts[index + 1] : window.EndFrame });
        }
    }

    /// <summary>Writes what the command of a piece reads and returns it. The picture is the one of any export: only the sound changes,
    /// because an AAC cannot be cut and joined without a gap.</summary>
    internal static async Task<IReadOnlyList<string>> PreparePieceAsync(SequenceRenderPlan plan, SequenceReviewSpec window, string source,
        string canvas, bool sound, string folder, CancellationToken ct, ICollection<GradeFile>? grades = null)
    {
        // Opened at the start of each cut, one take of 20 minutes would be decoded whole for the 30 seconds of its last piece.
        var (arguments, graph) = plan.Compile(source, window, PieceFile, video: !sound, audio: sound, measure: false, image: false, wave: false,
            sound ? ["-map", "[audio]", "-c:a", "pcm_f32le", "-f", "mov", PieceFile] : null, nearWindow: !sound, grades: grades);
        if (sound)
        {
            await plan.WriteMusicAsync(window, folder, ct);
            plan.BringCleanVoices(arguments, folder);
        }
        else
        {
            var end = arguments.ToList().IndexOf("-c:a");
            if (end < 0) throw NotDivided();
            graph = OnCanvas(graph, canvas);
            arguments = [.. arguments.Take(end), .. PieceOutput(window)];
            await plan.WriteTextAsync(window, folder, ct);
        }
        await File.WriteAllTextAsync(Path.Combine(folder, "sequence.ffgraph"), graph, ct);
        return arguments;
    }

    /// <summary>A MOV with no sound counts its length in thousandths of a second, and one frame in three does not end in one: with some pictures the file says that it is up to 0.3 ms
    /// shorter, and is refused. Only the last piece has such a length, so the others keep the command that they had.</summary>
    private static string[] PieceOutput(SequenceReviewSpec window) =>
        [.. (window.EndFrame - window.StartFrame) % 3 == 0 ? Array.Empty<string>() : ["-movie_timescale", "15360"], "-f", "mov", PieceFile];

    /// <summary>A graph whose canvas says the matrix and the range of the whole video.</summary>
    private static string OnCanvas(string graph, string canvas) =>
        graph.IndexOf(UntaggedCanvas, StringComparison.Ordinal) is >= 0 and var place ? graph.Insert(place, canvas) : throw NotDivided();
    private static InvalidOperationException NotDivided() => new("O plano de exportação mudou de forma e não pode ser dividido.");

    /// <summary>The command and every file written for it: a change in the program that moves one of them makes the piece again.</summary>
    private static async Task<string> MadeFromAsync(IReadOnlyList<string> arguments, string folder, CancellationToken ct)
    {
        var parts = new List<string>(arguments);
        foreach (var path in Directory.EnumerateFiles(folder).Order(StringComparer.Ordinal))
        {
            await using var file = File.OpenRead(path);
            parts.Add($"{Path.GetFileName(path)} {await SequenceReviewService.HashAsync(file, ct)}");
        }
        return SequenceReviewService.Hash(string.Join('\n', parts));
    }

    private static void ValidatePiece(SequenceGeometry screen, SequenceReviewSpec window, bool sound, SequenceQcStream[] streams)
    {
        if (streams is not [var stream] || stream.StartSeconds != 0 || Math.Abs(stream.DurationSeconds - ExpectedSeconds(window)) > .000002 ||
            !(sound ? stream is { Kind: "audio", Codec: "pcm_f32le", SampleRate: SequenceRenderPlan.SampleRate }
                : stream is { Kind: "video", Codec: "h264" } && stream.Width == screen.Width && stream.Height == screen.Height &&
                    stream.Frames == window.EndFrame - window.StartFrame))
            throw new InvalidDataException("Um pedaço da exportação não corresponde aos quadros ou às amostras dele.");
    }

    /// <summary>
    /// FFmpeg gives the whole composition one matrix and one range: the first ones it finds, from the bottom layer up. A window of black
    /// or only of B-roll would settle on others, and the color would change at the joint. So the canvas of every piece says the ones of
    /// the whole video.
    /// </summary>
    internal async Task<string> CanvasColorAsync(SequenceRenderPlan plan, string source, CancellationToken ct)
    {
        if (plan.Marks is { Converted: true }) return ",format=color_spaces=bt709:color_ranges=tv";
        string? matrix = null, range = plan.FullRange ? "pc" : null;
        var pictures = plan.Document.Tracks.Where(track => track.Id == SequenceBroll.TrackId).SelectMany(track => track.Items)
            .Select(item => plan.VisualInputs!.PathFor(plan.Document.Broll!.Items.Single(broll => broll.Id == item.SegmentId).Asset.Media)).Distinct();
        foreach (var path in pictures.Prepend(source))
        {
            if (matrix is not null && range is not null) break;
            var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-select_streams", "V:0", "-of", "json",
                "-show_entries", "stream=color_space,color_range", path], ct, timeout: TimeSpan.FromMinutes(1));
            using var json = JsonDocument.Parse(probe.StandardOutput);
            if (json.RootElement.GetProperty("streams").EnumerateArray().FirstOrDefault() is not { ValueKind: JsonValueKind.Object } stream) continue;
            // A picture in RGB takes whatever the others have.
            if (Value(stream, "color_space") == "gbr") continue;
            matrix ??= Mark(stream, "color_space");
            range ??= Mark(stream, "color_range");
        }
        var tags = string.Join(':', new[] { matrix is null ? null : $"color_spaces={matrix}", range is null ? null : $"color_ranges={range}" }.OfType<string>());
        // «format» asks for them before the canvas is drawn. A mark put on it afterwards would leave its black with the level of the other range.
        return tags.Length == 0 ? "" : $",format={tags}";

    }

    /// <summary>A mark of colour that a file says. It goes into a filter or a command: the output of ffprobe is not trusted to be a name.</summary>
    private static string? Mark(JsonElement stream, string key) =>
        Value(stream, key) is { } value && value is not ("unknown" or "unspecified") && value.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_') ? value : null;
}
