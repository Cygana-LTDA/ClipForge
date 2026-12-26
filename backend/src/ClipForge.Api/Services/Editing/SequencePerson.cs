using System.ComponentModel;
using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>
/// The person cut out of the recording, for the masks (docs/index.html#cor-mascaras). It is made in blocks of the time of the recording, with one mask for each frame the file
/// has, and so whoever trims or moves a segment finds the blocks ready. The blocks go through the same sampling as the picture, and the mask never trails the person.
/// </summary>
/// <param name="Blocks">The files that are ready. A block with no frame of the recording has none.</param>
internal sealed record PersonCut(SequenceSource Source, (int Width, int Height) Recording, IReadOnlyDictionary<(int Stream, long Block), string?> Blocks)
{
    /// <summary>Bump when the way the network is run changes. Its weights are pinned below.</summary>
    internal const string Recipe = "/person-v2";
    /// <summary>The file the vertical ad already uses (<c>verticalad/scripts/recorte/matte.py</c>), which the program checks before it runs.</summary>
    internal const string WeightsSha256 = "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828";
    internal const int BlockSeconds = 10;
    /// <summary>The shorter side of the mask. The network looks at a picture of 270 lines whatever arrives; this is how well it draws hair.</summary>
    private const int Side = 720;
    /// <summary>What a segment needs before its first frame: in a file with frames of different lengths, the one on the screen may have started earlier.</summary>
    private const decimal Before = 1;

    /// <summary>When it is not null, what is missing is written here instead of refusing: whoever prepares a render asks first and makes the blocks after.</summary>
    internal ICollection<(int Stream, long Block)>? Asked { get; init; }

    internal static (int Width, int Height) Size((int Width, int Height) recording)
    {
        var scale = Math.Min(1, (double)Side / Math.Min(recording.Width, recording.Height));
        return (Even(recording.Width), Even(recording.Height));

        int Even(int side) => Math.Max(2, (int)Math.Round(side * scale / 2) * 2);
    }

    /// <summary>The files a stretch of the recording needs, in order.</summary>
    /// <param name="from">Frames of the item, from its first one.</param>
    internal IReadOnlyList<string> Files(SequenceSourceStream stream, SequenceSourceRange range, long from, long to)
    {
        var ticks = Ticks(stream);
        var first = Math.Max(range.StartPts + (from / (decimal)SequenceRenderPlan.Fps - Before) * ticks, 0);
        var last = Math.Min(range.StartPts + to / (decimal)SequenceRenderPlan.Fps * ticks, range.EndPts - 1);
        var files = new List<string>();
        for (var block = (long)Math.Floor(first / (BlockSeconds * ticks)); block <= (long)Math.Floor(last / (BlockSeconds * ticks)); block++)
            if (Blocks.TryGetValue((stream.Index, block), out var file)) { if (file is not null) files.Add(file); }
            else if (Asked is { } asked) asked.Add((stream.Index, block));
            else throw new SequenceMediaException(NotReady);
        return files;
    }

    internal const string NotReady = "A máscara usa a pessoa, e ela ainda não foi recortada neste trecho. Peça a revisão person-mask do trecho e tente de novo.";

    private static decimal Ticks(SequenceSourceStream stream) => (decimal)stream.TimeBase.Denominator / stream.TimeBase.Numerator;

    /// <summary>[from, to) of a block, in the clock of the stream.</summary>
    internal static (long From, long To) Range(SequenceSourceStream stream, long block) =>
        ((long)Math.Ceiling(block * BlockSeconds * Ticks(stream)), (long)Math.Ceiling((block + 1) * BlockSeconds * Ticks(stream)));

    internal string Key((int Stream, long Block) block) => SequenceReviewService.Hash(FormattableString.Invariant(
        $"{Recipe}\n{WeightsSha256}\n{Source.Sha256}\n{block.Stream} {block.Block} {BlockSeconds}\n{Size(Recording).Width} {Size(Recording).Height}"))[..32];
}

/// <summary>Runs the network over a block. It is the program of the vertical ad, on the CPU, and never downloads.</summary>
public sealed class PersonCutter(IExternalProcessRunner runner, IConfiguration? configuration = null, IWebHostEnvironment? environment = null)
{
    /// <summary>The script and everything it loads, in the folders of the repository, because they find each other by them.</summary>
    internal static readonly string[] Files = ["worker/matting/person.py", "verticalad/scripts/adpaths.py", "verticalad/scripts/recorte/matte.py", "verticalad/scripts/comum/adlib.py",
        "verticalad/scripts/comum/build_cache.py", "verticalad/scripts/comum/capstyle.py", "verticalad/scripts/comum/media_cache.py", "scheduler/scheduler.py", "scheduler/jobqueue.py",
        "scheduler/job_memory.py", "scheduler/machine_usage.py", "scheduler/whisper_lock.py", "scheduler/job-resources.json"];
    private const int NoWeights = 3;
    private const string WayOut = @"Eles ficam em %USERPROFILE%\.cache\clipforge\rvm\rvm_mobilenetv3_fp32.onnx, e o ClipForge nunca os baixa sozinho. Enquanto isso, tire a parte person da máscara ou use uma janela.";
    /// <summary>Some 600 frames, each in a tenth of a second on this desktop, and in a full second on a slow and busy machine.</summary>
    private static readonly TimeSpan Patience = TimeSpan.FromMinutes(20);

    /// <returns>Null when the recording has no frame in the block.</returns>
    /// <exception cref="SequenceMediaException">With what is missing on this computer.</exception>
    internal async Task<byte[]?> RunAsync(string source, SequenceSourceStream stream, long origin, (long From, long To) range, (int Width, int Height) size, string work, CancellationToken ct)
    {
        var folder = Path.Combine(AppContext.BaseDirectory, "person");
        var output = Path.Combine(work, "pessoa.nut");
        var start = (double)range.From * stream.TimeBase.Numerator / stream.TimeBase.Denominator - origin / 1e6;
        try
        {
            // Two seconds before what the network warms up with, as every reading of the original: the seek lands on a frame before the place.
            var result = await runner.RunAsync(SequenceReviewRenderer.Python(configuration, environment), ["-B", Path.Combine(folder, "worker", "matting", "person.py"), source, output,
                "--stream", Text(stream.Index), "--time-base", $"{stream.TimeBase.Numerator}/{stream.TimeBase.Denominator}", "--from-pts", Text(range.From), "--to-pts", Text(range.To),
                "--size", $"{size.Width}x{size.Height}", "--seek", Math.Max(0, start - 3).ToString("0.######", CultureInfo.InvariantCulture)], ct, work, Patience);
            using var said = JsonDocument.Parse(result.StandardOutput);
            var frames = said.RootElement.GetProperty("frames").GetInt64();
            return frames == 0 ? null : await File.ReadAllBytesAsync(output, ct);
        }
        catch (ProcessFailedException error) when (error.Result.ExitCode == NoWeights)
        {
            throw new SequenceMediaException($"Os pesos do recorte de pessoa não estão neste computador, ou não são os que foram testados (SHA-256 diferente). {WayOut}");
        }
        catch (Win32Exception) { throw new SequenceMediaException("O Python do ClipForge não abriu, e o recorte de pessoa precisa dele. Rode a instalação de novo."); }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { throw new SequenceMediaException("O recorte de pessoa passou do tempo-limite. Tente de novo com a máquina mais livre."); }
        catch (Exception error) when (error is ProcessFailedException or JsonException or KeyNotFoundException or InvalidOperationException or FormatException or FileNotFoundException)
        {
            throw new SequenceMediaException("O recorte de pessoa falhou neste trecho. Tente de novo, ou tire a parte person da máscara.");
        }
        finally
        {
            // The folder of the job goes away with what is in it. What ended the run is what has to be heard, and not a file that the stopped program still holds.
            try { File.Delete(output); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }

        static string Text(long number) => number.ToString(CultureInfo.InvariantCulture);
    }
}

internal sealed partial record SequenceRenderPlan
{
    /// <summary>Read by <see cref="SequenceReviewRenderer.CutPeopleAsync"/> when a mask uses the person.</summary>
    internal PersonCut? People { get; init; }
    /// <summary>Where a picture of the composition looks for a cut-out that is ready. Null when <see cref="People"/> is read before the plan is drawn.</summary>
    internal string? PeopleFolder { get; init; }

    /// <summary>Reads the blocks of the cut-out that a stretch of a segment needs.</summary>
    /// <param name="sampled">The filters that choose the frames of the picture.</param>
    private PersonStream Person(List<string> graph, SequenceItem item, IReadOnlyDictionary<int, SequenceSourceStream> streams, SequenceSegment segment, long from, long to, string sampled, Func<string[], int> open)
    {
        var people = People ?? throw new SequenceMediaException(PersonCut.NotReady);
        var (stream, lead) = (streams[item.Source!.StreamIndex], item.Start - segment.StartFrame);
        var (width, height) = PersonCut.Size(people.Recording);
        var label = $"person{graph.Count}";
        var inputs = people.Files(stream, item.Source, from - lead, to - lead).Select(file => open(["-threads", "1", "-protocol_whitelist", "file", "-f", "nut", "-i", file])).ToArray();
        // Nobody to cut out where the recording has no picture: the first frame of the segment would be held there anyway.
        graph.Add(inputs.Length == 0 ? $"color=c=black:s={width}x{height}:r={Fps},format=gray,trim=end_frame={to - from},setsar=1[{label}]"
            : inputs.Length == 1 ? $"[{inputs[0]}:0]{sampled},setsar=1[{label}]"
            : $"{string.Concat(inputs.Select(input => $"[{input}:0]"))}interleave=nb_inputs={inputs.Length}:duration=longest,{sampled},setsar=1[{label}]");
        return new(label, width, height);
    }

    internal bool NeedsPeople => SequenceGrades.Of(Document).Any(grade => GradeSteps.HasPlaces(grade) && GradeMasks.NeedsPerson(grade));
}

public sealed partial class SequenceReviewRenderer
{
    /// <summary>Some twenty minutes of recording at 60 frames a second.</summary>
    private const long MaxPersonBytes = 1L << 30;

    /// <summary>The Python of the application, which has what the detector and the cut-out of the person need.</summary>
    internal static string Python(IConfiguration? configuration, IWebHostEnvironment? environment)
    {
        var configured = configuration?["Worker:PythonExecutable"] ?? "python";
        return Path.IsPathFullyQualified(configured) || configured == "python" ? configured :
            Path.GetFullPath(configured, Path.GetFullPath(Path.Combine(environment?.ContentRootPath ?? ".", "../../..")));
    }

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
        if (missing.Count > 0 && !make) throw new SequenceMediaException(PersonCut.NotReady);
        for (var index = 0; index < missing.Count; index++)
        {
            var block = missing[index];
            SequencePiecesDisk.RequirePerson(PersonCut.Size(people.Recording), missing.Count - index, FreeBytes(work));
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
}
