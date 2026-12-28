using System.ComponentModel;
using System.Globalization;
using ClipForge.Api.Services.Editing.Color;

namespace ClipForge.Api.Services.Editing;

/// <summary>What a plan with colour needs on the disk before FFmpeg opens it: the tables and the cut-out of the person. Every image and every video passes by here.</summary>
public sealed partial class SequenceReviewRenderer
{
    /// <summary>Takes the raw pictures of a run.</summary>
    /// <param name="tablesRead">To be called with the first picture out and before anybody gets it: it throws when the run is not drawing with the real tables of colour, and then the
    /// run is made again.</param>
    internal delegate Task PictureReader(Stream pictures, Action tablesRead, CancellationToken ct);

    /// <summary>What the FFmpeg of this machine answered to <see cref="TablePipes.ReadsTwiceAsync"/>. Null while nobody asked.</summary>
    private bool? readsTwice;

    private async Task<bool> ReadsTwiceAsync(CancellationToken ct)
    {
        if (readsTwice is { } known) return known;
        // Without an answer this run uses the file, and the next one asks again.
        if (await TablePipes.ReadsTwiceAsync(runner, ct) is not { } answer) return false;
        if (!answer)
            logger?.LogWarning("O FFmpeg desta máquina não lê a tabela de cor como o programa espera. Até a API reiniciar, a tabela vai por arquivo, e o vídeo com HDR ou Log demora mais.");
        // Another run may have been refused in the meantime.
        return readsTwice ??= answer;
    }

    /// <summary>Runs a compiled plan with the colour tables it names. The tables of an animated grade go away with the run, also when it
    /// fails or is cancelled.</summary>
    /// <param name="watch">Told how much of the frames is ready while they are drawn. Null for what takes a moment.</param>
    /// <param name="read">Takes the pictures as they come out, for who does not write them in a file. It leaves no output to say how much is ready. It may be called again, if
    /// its question about the tables is refused.</param>
    /// <exception cref="SequenceDiskException">The tables do not fit.</exception>
    internal async Task<ProcessResult> RunGradedAsync(SequenceRenderPlan plan, IReadOnlyCollection<GradeFile> grades, IReadOnlyList<string> arguments,
        string work, TimeSpan timeout, CancellationToken ct, DrawWatch? watch = null, PictureReader? read = null)
    {
        if (grades.Count == 0) return await DrawAsync(arguments);
        SequencePiecesDisk.RequireTables(grades.DistinctBy(file => file.Name).Sum(file => file.Bytes), FreeBytes(work));
        try
        {
            await SequenceGrades.WriteAsync(grades, work, plan.GradeCache, ct);
            if (await TablePipes.OpenAsync(grades, arguments, work, () => ReadsTwiceAsync(ct), ct) is not var (pipes, served)) return await DrawAsync(arguments);
            await using (pipes)
            {
                var there = Directory.GetFiles(work).ToHashSet();
                try
                {
                    var result = await DrawAsync(served, pipes.RequireRead);
                    pipes.RequireRead();
                    return result;
                }
                catch (TablePipes.NotReadException)
                {
                    // Nobody has a picture of this run: what it wrote goes away here, and who reads the pictures asks before taking the first one.
                    foreach (var made in Directory.GetFiles(work).Where(path => !there.Contains(path))) File.Delete(made);
                    readsTwice = false;
                    logger?.LogWarning("O FFmpeg não abriu a tabela de cor que o programa entregou. O desenho foi refeito com o arquivo, que passa a ser usado até a API reiniciar.");
                }
            }
            return await DrawAsync(arguments);
        }
        finally { SequenceGrades.RemoveMoving(grades, work); }

        Task<ProcessResult> DrawAsync(IReadOnlyList<string> arguments, Action? tablesRead = null) => read is not null
            ? runner.RunPipedAsync("ffmpeg", arguments, null, (pictures, reading) => read(pictures, tablesRead ?? (() => { }), reading), ct, work, timeout) : watch is null ? runner.RunAsync("ffmpeg", arguments, ct, work, timeout)
            : FfmpegProgress.RunAsync(runner, arguments, watch, work, timeout, ct);
    }

    /// <summary>Some twenty minutes of recording at 60 frames a second.</summary>
    private const long MaxPersonBytes = 1L << 30;

    /// <summary>Finds the cut-out of the person for what a plan draws, and makes what is missing.</summary>
    /// <param name="ask">Draws the plan without running anything, so that it says what it needs.</param>
    /// <param name="folder">Of the project. The blocks that are not used for longest go away.</param>
    /// <param name="make">False refuses instead: a screen does not wait minutes for a picture.</param>
    internal async Task<SequenceRenderPlan> CutPeopleAsync(SequenceRenderPlan plan, Action<SequenceRenderPlan> ask, string source, string folder, string work, bool make, Func<double, Task>? progress, CancellationToken ct)
    {
        var people = new PersonCut(plan.Document.Source, plan.Recording ?? throw new InvalidOperationException("A máscara precisa do tamanho da gravação."), new Dictionary<(int, long), string?>());
        var asked = new List<(int Stream, long Block)>();
        ask(plan with { People = people with { Asked = asked } });
        var kept = new DerivedFiles(folder, ".nut", MaxPersonBytes);
        kept.ForgetOldest();
        var ready = new Dictionary<(int, long), string?>();
        var missing = new List<(int Stream, long Block)>();
        foreach (var block in asked.Distinct().Order())
            if (await kept.FindAsync(people.Key(block), ct) is { } path) ready[block] = Named(path);
            else missing.Add(block);
        if (missing.Count > 0 && !make) throw PersonCut.NotReady();
        var rate = missing.Count > 0 ? await FrameRateAsync(source, missing[0].Stream, ct) : null;
        for (var index = 0; index < missing.Count; index++)
        {
            var block = missing[index];
            SequencePiecesDisk.RequirePerson(PersonCut.Size(people.Recording), missing.Count - index, rate, FreeBytes(work));
            var stream = plan.Document.Source.Streams.Single(one => one.Index == block.Stream);
            var bytes = await cutter.RunAsync(source, stream, plan.Document.Source.OriginMicroseconds, PersonCut.Range(stream, block.Block), PersonCut.Size(people.Recording), work, ct);
            // An empty file says that the network has nothing to look at there, and is not asked again.
            await kept.KeepAsync(people.Key(block), bytes ?? [], work, ct);
            ready[block] = Named(await kept.FindAsync(people.Key(block), ct) ?? throw new IOException("O recorte de pessoa não ficou no disco."));
            if (progress is not null) await progress((index + 1d) / missing.Count);
        }
        return plan with { People = people with { Blocks = ready } };

        static string? Named(string path) => new FileInfo(path).Length == 0 ? null : path;
    }

    /// <summary>Frames a second of the recording. It only says how much room to ask for, so a file that does not tell, or tells nonsense, stops nothing: null.</summary>
    private async Task<double?> FrameRateAsync(string source, int stream, CancellationToken ct)
    {
        try
        {
            var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-select_streams", stream.ToString(CultureInfo.InvariantCulture),
                "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", source], ct, timeout: TimeSpan.FromSeconds(30));
            return probe.StandardOutput.Trim().Split('/') is [var frames, var seconds] && double.TryParse(frames, CultureInfo.InvariantCulture, out var count) &&
                double.TryParse(seconds, CultureInfo.InvariantCulture, out var time) && count / time is > 0 and <= 1000 and var rate ? rate : null;
        }
        catch (Exception error) when (error is ProcessFailedException or Win32Exception || error is OperationCanceledException && !ct.IsCancellationRequested) { return null; }
    }
}
