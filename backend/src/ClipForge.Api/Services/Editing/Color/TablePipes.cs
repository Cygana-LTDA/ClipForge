using System.ComponentModel;
using System.IO.Pipes;
using System.Security.Cryptography;
using System.Text;
using ClipForge.Core.Color;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>
/// The large tables of one run of FFmpeg, given by a named pipe instead of a file (docs/index.html#cor-render). FFmpeg reads the table of every <c>lut3d</c> twice: when it
/// checks the graph, whose filters it throws away, and when it opens the one that draws. The 58 MB of text of a conversion take 0.65 s each time, in every segment. Here the
/// first round gets a table of two points, and the second the real one: the picture is the same.
/// </summary>
/// <remarks>That FFmpeg reads twice is how it works today and not a promise. <see cref="ReadsTwiceAsync"/> asks the installed one, and <see cref="RequireRead"/> refuses a run
/// that did not open the real tables. After a no the files are used, as always.</remarks>
internal sealed class TablePipes : IAsyncDisposable
{
    /// <summary>FFmpeg did not open the real tables. The run is worth nothing, and the files are still there for another.</summary>
    internal sealed class NotReadException() : Exception("O FFmpeg não leu a tabela de cor do vídeo.");

    private const string Graph = "sequence.ffgraph", Served = "sequence-pipes.ffgraph", GraphOption = "-/filter_complex";
    // Black goes to white in the table of the question, and stays black in the one of the first round.
    private static readonly byte[] Small = Two("0 0 0"), White = Two("1 1 1");
    private readonly CancellationTokenSource closing = new();
    private readonly List<Task> listening = [];
    private readonly List<(Func<int> Opened, int Filters)> tables = [];

    private static byte[] Two(string black) => Encoding.ASCII.GetBytes($"LUT_3D_SIZE 2\n{black}\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n");

    /// <summary>Only a table of this size takes longer to read than to ask for it in another way.</summary>
    private static bool Large(GradeFile file) => file is { Animated: false, Content: null, Size: GradeTable.MaxSize };

    /// <summary>Opens the pipes of a graph that is ready in <paramref name="work"/>, with its tables.</summary>
    /// <param name="readsTwice">The answer of <see cref="ReadsTwiceAsync"/>, asked only when some table is large.</param>
    /// <returns>The pipes and the arguments of the same run with them, or null when there is nothing to gain.</returns>
    internal static async Task<(TablePipes Pipes, IReadOnlyList<string> Arguments)?> OpenAsync(IEnumerable<GradeFile> files, IReadOnlyList<string> arguments, string work,
        Func<Task<bool>> readsTwice, CancellationToken ct)
    {
        var large = files.Where(Large).Select(file => file.Name).Distinct().ToArray();
        if (large.Length == 0 || !await readsTwice()) return null;
        var option = arguments.ToList().IndexOf(GraphOption);
        if (option < 0 || option + 1 >= arguments.Count || arguments[option + 1] != Graph) return null;
        var text = await File.ReadAllTextAsync(Path.Combine(work, Graph), ct);
        var pipes = new TablePipes();
        try
        {
            foreach (var name in large)
            {
                var filter = $"lut3d=file={name}:";
                var parts = text.Split(filter);
                if (parts.Length == 1) continue;
                text = string.Join($"lut3d=file={pipes.Serve(await File.ReadAllBytesAsync(Path.Combine(work, name), ct), parts.Length - 1)}:", parts);
            }
            if (pipes.tables.Count > 0)
            {
                await File.WriteAllTextAsync(Path.Combine(work, Served), text, ct);
                return (pipes, [.. arguments.Select((argument, index) => index == option + 1 ? Served : argument)]);
            }
        }
        catch
        {
            await pipes.DisposeAsync();
            throw;
        }
        await pipes.DisposeAsync();
        return null;
    }

    /// <summary>Whether the installed FFmpeg reads each table exactly twice and draws with the second. Null when it did not answer in time, which says how busy the machine is and
    /// nothing about the FFmpeg.</summary>
    internal static async Task<bool?> ReadsTwiceAsync(IExternalProcessRunner runner, CancellationToken ct)
    {
        if (!OperatingSystem.IsWindows()) return false;
        await using var pipes = new TablePipes();
        // Two filters, as in a graph with two segments: the first round is of the whole graph, and not of each filter.
        var file = pipes.Serve(White, 2);
        try
        {
            var drawn = await runner.RunAsync("ffmpeg", ["-v", "error", "-nostdin", "-filter_complex",
                $"color=black:s=2x2:r=1:d=1,format=gbrp,split[a][b];[a]lut3d=file={file}[c];[b]lut3d=file={file}[d];[c][d]hstack[video]",
                "-map", "[video]", "-frames:v", "1", "-pix_fmt", "gbrp", "-f", "rawvideo", "-c:v", "rawvideo", "-f", "md5", "-"], ct, timeout: TimeSpan.FromSeconds(15));
            var white = Enumerable.Repeat((byte)255, 4 * 2 * 3).ToArray();
            return pipes.tables[0].Opened() == 4 && drawn.StandardOutput.Trim() == "MD5=" + Convert.ToHexStringLower(MD5.HashData(white));
        }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { return null; }
        catch (Exception error) when (error is ProcessFailedException or Win32Exception or IOException) { return false; }
    }

    /// <summary>To be asked when the run ends, before anybody uses what it made, or when its first picture is out: by then FFmpeg has opened the filters that draw.</summary>
    /// <exception cref="NotReadException">Some filter may be drawing with the table of the first round.</exception>
    internal void RequireRead()
    {
        if (tables.Any(table => table.Opened() < 2 * table.Filters)) throw new NotReadException();
    }

    private string Serve(byte[] table, int filters)
    {
        var name = $"clipforge-{Guid.NewGuid():N}.cube";
        var opened = 0;
        tables.Add((() => Volatile.Read(ref opened), filters));
        // One more is always waiting: FFmpeg does not try again when nobody is there.
        Listen();
        Listen();
        return "//./pipe/" + name;

        void Listen()
        {
            var pipe = new NamedPipeServerStream(name, PipeDirection.Out, NamedPipeServerStream.MaxAllowedServerInstances, PipeTransmissionMode.Byte,
                PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly, 0, 1 << 20);
            lock (listening) listening.Add(GiveAsync(pipe));
        }

        async Task GiveAsync(NamedPipeServerStream pipe)
        {
            await using (pipe)
                try
                {
                    await pipe.WaitForConnectionAsync(closing.Token);
                    // FFmpeg reads one table to the end before it opens the next, so the order of the connections is the one of the filters.
                    var turn = Interlocked.Increment(ref opened);
                    Listen();
                    await pipe.WriteAsync(turn <= filters ? Small : table, closing.Token);
                    if (OperatingSystem.IsWindows()) pipe.WaitForPipeDrain();
                }
                // Closed at the end of the run, or FFmpeg went away in the middle: the run says why.
                catch (Exception error) when (error is OperationCanceledException or IOException or ObjectDisposedException) { }
        }
    }

    public async ValueTask DisposeAsync()
    {
        await closing.CancelAsync();
        Task[] all;
        lock (listening) all = [.. listening];
        await Task.WhenAll(all);
        closing.Dispose();
    }
}
