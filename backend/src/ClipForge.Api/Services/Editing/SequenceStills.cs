using System.Globalization;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>Which frames of a clip one request may ask to see drawn.</summary>
internal static class SequenceStills
{
    /// <summary>The answer carries them all at once. This is the only place with the number: whoever calls reads it in the capabilities (<c>montage.maxStills</c>).</summary>
    internal const int MaxFrames = 24;

    internal static long[] Read(string list)
    {
        var parts = list.Split(',');
        var frames = new long[parts.Length];
        if (parts.Length > MaxFrames || parts.Select((part, index) => long.TryParse(part, NumberStyles.None, CultureInfo.InvariantCulture, out frames[index]))
            .Any(read => !read))
            throw new ArgumentException($"frames: envie de 1 a {MaxFrames} quadros separados por vírgula, como 0,45,90.");
        return frames;
    }
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>How many frames one FFmpeg call draws. Every distinct instant of the source is one more decoder open, so a
    /// long list is drawn in batches to keep the memory of the machine bounded. Measured with 1080p (docs/index.html#api-montagem-clipe):
    /// one frame peaks near 180 MiB, 4 near 500 MiB and 8 near 930 MiB, for little more speed.</summary>
    internal const int StillBatch = 4;

    /// <summary>Finished frames, in the given order, with captions and titles. Each one has the pixels it would have alone.</summary>
    internal async Task<byte[][]> FinishedFramesAsync(SequenceRenderPlan plan, IReadOnlyList<long> frames, string source, string work, CancellationToken ct)
    {
        var pictures = new List<byte[]>(frames.Count);
        foreach (var batch in frames.Chunk(StillBatch))
        {
            var name = $"quadros-{pictures.Count}-";
            await StillsAsync(plan, batch, source, work, name + "%03d.png", "null", ["-f", "image2", "-start_number", "0"], ct);
            for (var index = 0; index < batch.Length; index++)
                pictures.Add(await File.ReadAllBytesAsync(Path.Combine(work, FormattableString.Invariant($"{name}{index:D3}.png")), ct));
        }
        return pictures.ToArray();
    }

    private async Task StillsAsync(SequenceRenderPlan plan, IReadOnlyList<long> frames, string source, string work, string output,
        string filter, string[] format, CancellationToken ct)
    {
        // Only a picture that shows a mask with the person asks for the cut-out, and nobody waits minutes for a picture: without it, the answer says how to make it.
        if (plan is { PeopleFolder: { } people, NeedsPeople: true })
            plan = await CutPeopleAsync(plan, one => one.CompileStills(source, frames, filter, [], new List<GradeFile>()), source, people, work, make: false, null, ct);
        var grades = new List<GradeFile>();
        var (arguments, graph) = plan.CompileStills(source, frames, filter, ["-frames:v", $"{frames.Count}", "-threads:v", "1", .. format, output], grades);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph, ct);
        await plan.WriteTextAsync(new("frame", frames.Min(), frames.Max() + 1, frames, null, null, null), work, ct);
        await RunGradedAsync(plan, grades, arguments, work, TimeSpan.FromMinutes(1), ct);
    }
}

internal sealed partial record SequenceRenderPlan
{
    /// <summary>Several frames, in the given order, from one FFmpeg call. Each one keeps the graph it would have alone, so the
    /// pixels are the same; what they share is the reading of the video, which is what takes time.</summary>
    internal (IReadOnlyList<string> Arguments, string Graph) CompileStills(string source, IReadOnlyList<long> frames, string filter, IReadOnlyList<string> output,
        ICollection<GradeFile>? grades = null)
    {
        var arguments = new List<string>();
        var graphs = new List<string>();
        var opened = new Dictionary<string, int>(StringComparer.Ordinal);
        for (var index = 0; index < frames.Count; index++)
        {
            var (own, graph) = Compile(source, new("frame", frames[index], frames[index] + 1, [frames[index]], null, null, null),
                "", true, false, false, true, false, [], grades: grades);
            var list = own.ToList();
            var from = list.IndexOf("-filter_complex_threads") + 2;
            if (index == 0) arguments.AddRange(list[..from]);
            var places = new List<int>();
            for (var end = list.IndexOf("-i", from); end >= 0; from = end + 2, end = list.IndexOf("-i", from))
            {
                // The same file opened at the same instant is decoded once, for every layer and frame that reads it.
                var input = list[from..(end + 2)];
                var key = string.Join('\n', input);
                if (opened.TryAdd(key, opened.Count))
                {
                    if (input[0] == "-threads") input[1] = "4";
                    arguments.AddRange(input);
                }
                places.Add(opened[key]);
            }
            // [0:0] and [1:V:0] name an input and are renumbered; every other label is private to its frame.
            graphs.Add(Label().Replace(graph, match => match.Groups[1].Success
                ? $"[{places[int.Parse(match.Groups[1].Value, CultureInfo.InvariantCulture)]}:{match.Groups[2].Value}]" : $"[q{index}{match.Groups[3].Value}]"));
        }
        graphs.Add($"{string.Concat(frames.Select((_, index) => $"[q{index}video]"))}concat=n={frames.Count},{filter}[still]");
        arguments.AddRange(["-/filter_complex", "sequence.ffgraph", "-map", "[still]", "-fps_mode", "passthrough", .. output]);
        return (arguments, string.Join(";\n", graphs));
    }

    [GeneratedRegex(@"\[(?:(\d+):([\w:]+)|(\w+))\]")]
    private static partial Regex Label();
}

public sealed partial class SequenceReviewService
{
    /// <summary>One picture is drawn at a time: each one opens the video again.</summary>
    private readonly SemaphoreSlim pictureSlot = new(1, 1);

    /// <summary>One frame of a clip, saved or only simulated.</summary>
    internal async Task<byte[]> FinishedFrameAsync(SequenceDocument document, long frame, CancellationToken ct) =>
        frame < 0 || frame >= document.DurationFrames
            ? throw new ArgumentException($"frame: escolha um quadro de 0 a {document.DurationFrames - 1}.")
            : (await FinishedFramesAsync(document, [frame], ct))[0];

    /// <summary>Several frames of a clip from one reading of the project and of its video.</summary>
    internal Task<byte[][]> FinishedFramesAsync(SequenceDocument document, IReadOnlyList<long> frames, CancellationToken ct) =>
        frames.Any(frame => frame < 0 || frame >= document.DurationFrames)
            ? throw new ArgumentException($"frames: escolha quadros de 0 a {document.DurationFrames - 1}.")
            : ImageAsync(document, (plan, source, work, token) => renderer.FinishedFramesAsync(plan, frames, source, work, token),
                "Não foi possível montar estes quadros.", ct, StillDeadline + TimeSpan.FromSeconds(3) * frames.Count);

    private static readonly TimeSpan StillDeadline = TimeSpan.FromSeconds(90);

    internal async Task<T> ImageAsync<T>(SequenceDocument document, Func<SequenceRenderPlan, string, string, CancellationToken, Task<T>> read,
        string failure, CancellationToken ct, TimeSpan? limit = null)
    {
        try { return await OverPictureAsync(document, read, ct, limit); }
        catch (Exception error) when (!ct.IsCancellationRequested && error is IOException or UnauthorizedAccessException or ProcessFailedException or OperationCanceledException)
        {
            logger.LogWarning(error, "Falha ao ler quadros da montagem do projeto {ProjectId}.", document.Source.ProjectId);
            throw new SequenceMediaException(failure);
        }
    }

    // The original is not hashed here: these pixels only advise, and a long file would take minutes.
    private async Task<T> OverPictureAsync<T>(SequenceDocument document, Func<SequenceRenderPlan, string, string, CancellationToken, Task<T>> read, CancellationToken ct,
        TimeSpan? limit = null)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(limit ?? StillDeadline);
        await pictureSlot.WaitAsync(deadline.Token);
        var work = Directory.CreateTempSubdirectory("clipforge-stills-").FullName;
        try
        {
            var projectId = document.Source.ProjectId;
            await using var db = await factory.CreateDbContextAsync(deadline.Token);
            var project = await db.Projects.AsNoTracking().SingleAsync(row => row.Id == projectId, deadline.Token);
            var edits = await ReadRenderEditsAsync(db, projectId, document.Segments.Select(item => item.EditRevisionId).OfType<Guid>().Distinct().ToArray(), deadline.Token);
            await using var visual = await brollAssets.VerifyAsync(document.Broll?.Items ?? [], deadline.Token);
            await using var graphics = await SequenceGraphicsAssets.VerifyAsync(graphicsAssets, document.Graphics?.Items ?? [], deadline.Token);
            var plan = new SequenceRenderPlan(document, edits.ToDictionary(row => row.Key, row => EditRevisionService.Parse(row.Value)),
                new SequenceFonts(), visual, graphics) { Kept = KeptSource.Of(project)?.Ranges };
            plan = await renderer.ReadRangeAsync(plan, project.SourcePath, deadline.Token) with { Luts = await ColorLuts.OpenAsync(luts, SequenceGrades.Of(document), deadline.Token), PeopleFolder = PersonCut.Folder(paths, projectId) };
            return await read(plan, project.SourcePath, work, deadline.Token);
        }
        finally
        {
            pictureSlot.Release();
            RemoveScratch(work);
        }
    }
}
