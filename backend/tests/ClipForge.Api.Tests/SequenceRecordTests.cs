using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The vertical Edição as it was on 24/12/2026: a sequence saved before the horizontal format and the voice treatment must keep the
/// same document, FFmpeg command, graph, captions, frames and sound. A failure says which sequence, window and line changed.
/// </summary>
/// <remarks>Never record again to make a change pass. A new case is recorded with <see cref="SequenceRecord.RecordVariable"/>
/// pointing at an empty folder, and only its own files are copied to <c>Fixtures/sequence-record</c>.</remarks>
public sealed class SequenceRecordTests : IDisposable
{
    private const string FontsFile = "fontes.txt";
    private const string RenderFile = "render-quadros-e-som.txt";
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-record-").FullName;

    public static TheoryData<string> Names => [.. SequenceRecordCases.Names, .. SequenceRecordCases.HorizontalNames, .. SequenceRecordCases.FadeNames, .. SequenceRecordCases.PictureNames, .. SequenceRecordCases.ColorNames];

    [Theory]
    [MemberData(nameof(Names))]
    public async Task TheSequenceKeepsItsDocumentItsCommandItsGraphAndItsCaptions(string name)
    {
        var item = SequenceRecordCases.Build(name);
        var document = JsonSerializer.Serialize(item.Document, StoredJson);
        var text = await SequenceRecord.CaptureAsync(item, folder);
        Record(name + ".json", document);
        Record(name + ".txt", text);
        Record(FontsFile, SequenceRecord.Fonts());
        FailAfterRecording();

        var problems = new List<string>();
        if (SequenceRecord.DocumentDifference(Recorded(name + ".json"), document) is { } change) problems.Add(change);
        problems.AddRange(SequenceRecord.Differences(Recorded(name + ".txt"), text, item.Document));
        if (problems.Count == 0) return;
        // The word captions are laid out with the widths of the installed fonts, the one thing here that belongs to the machine.
        var fonts = Recorded(FontsFile) == SequenceRecord.Fonts() ? "" :
            "\nAtenção: as fontes desta máquina têm medidas diferentes das do registro. As posições nas legendas podem vir daí, e não do código.";
        Assert.Fail($"A sequência «{name}» não sai mais como no registro.\n  {string.Join("\n  ", problems)}{fonts}\n" +
            "Se a mudança não era a intenção, ache a causa. O registro não se regrava para o teste passar.");
    }

    /// <summary>Saved revisions of every version, read as the service reads them and written as it writes them.</summary>
    [Fact]
    public void SavedDocumentsOfEveryVersionKeepTheirBytesWhenReadAndWrittenAgain()
    {
        var versions = new SortedSet<int>();
        foreach (var name in SequenceRecordCases.Names)
        {
            var stored = Recorded(name + ".json");
            using var json = JsonDocument.Parse(stored);
            var row = new EditingSequenceRevision { SequenceId = json.RootElement.GetProperty("sequenceId").GetGuid(), Name = name, DocumentJson = stored };
            var document = SequenceService.ToRevision(row).Document;
            versions.Add(document.Version);
            var problem = SequenceRecord.DocumentDifference(stored, JsonSerializer.Serialize(document, StoredJson));
            Assert.True(problem is null, $"Abrir e gravar «{name}» (v{document.Version}) muda o arquivo. {problem}");
        }
        Assert.Equal([1, 2, 3, 4, 5], versions);
    }

    /// <summary>The record is only useful if the failure leads to the place: one measure of picture, sound and caption each.</summary>
    [Theory]
    [InlineData("v3-imagem", "boxblur=20:10", "boxblur=21:10", "exportacao / grafo", "trecho «Cor»")]
    [InlineData("v3-som", "afade=t=in:ss=0:ns=16000", "afade=t=in:ss=0:ns=16001", "faixa-isolada / grafo", "trecho «Ambiente»")]
    [InlineData("v3-textos", "\\pos(481.841018006,1500)", "\\pos(480.571018006,1500)", "exportacao / words.ass", "trecho «Caixa cheia»")]
    public void AChangedMeasureIsReportedWithItsWindowAndItsStretch(string name, string was, string isNow, string part, string stretch)
    {
        var recorded = Recorded(name + ".txt");
        Assert.Contains(was, recorded);
        var problems = SequenceRecord.Differences(recorded, recorded.Replace(was, isNow, StringComparison.Ordinal), SequenceRecordCases.Build(name).Document);
        var problem = Assert.Single(problems, item => item.StartsWith(part + ":", StringComparison.Ordinal));
        Assert.Contains(stretch, problem);
        Assert.Contains(isNow, problem);
    }

    /// <summary>The same graphs drawn by FFmpeg: a change of tool, or of anything the text does not show, appears here.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheRenderedFramesAndSamplesAreTheRecordedOnes()
    {
        var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
        var item = SequenceRecordCases.Build(SequenceRecordCases.RenderName);
        var (source, film, overlay) = (Path.Combine(folder, "fonte.mkv"), Path.Combine(folder, "broll.mp4"), Path.Combine(folder, "grafico.mov"));
        await runner.RunAsync("ffmpeg", ["-v", "error", "-nostdin",
            "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=5", "-f", "lavfi", "-i", "aevalsrc=0.4*sin(2*PI*(220+60*t)*t)|0.3*sin(2*PI*330*t):s=48000:d=5",
            "-f", "lavfi", "-i", "color=c=0x2060a0:s=320x180:r=30:d=0.2,drawbox=x=40:y=30:w=120:h=90:c=0xf0c020:t=fill",
            "-f", "lavfi", "-i", "color=c=black@0:s=1080x1920:r=30:d=0.2,format=rgba,drawbox=x=100:y=1300:w=500:h=200:c=0x30d080:t=fill:replace=1",
            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", source,
            "-map", "2:v", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", film, "-map", "3:v", "-c:v", "png", "-pix_fmt", "rgba", overlay], default);
        await using var broll = new SequenceBrollInputs();
        await using var graphics = new SequenceGraphicsInputs();
        broll.Add(Assert.Single(item.Document.Broll!.Items).Asset.Media, File.OpenRead(film));
        graphics.Add(Assert.Single(item.Document.Graphics!.Items).Overlay, File.OpenRead(overlay));
        var plan = new SequenceRenderPlan(item.Document, item.Edits, new SequenceFonts(), broll, graphics);
        var renderer = new SequenceReviewRenderer(runner);

        var movie = await RenderAsync("export");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-nostdin", "-i", movie, "-map", "0:v", "-f", "framehash", "-hash", "sha256",
            Path.Combine(folder, "quadros.txt")], default);
        var frames = (await File.ReadAllLinesAsync(Path.Combine(folder, "quadros.txt"))).Where(line => !line.StartsWith('#'))
            .Select((line, index) => $"quadro {index}: {line.Split(',')[^1].Trim()}").ToArray();
        Assert.Equal(item.Document.DurationFrames, frames.Length);
        var samples = await SamplesAsync(await RenderAsync("audio"));
        var window = await SamplesAsync(await RenderAsync("audio", 10, 14));
        // The cheap half of the promise: a preview of the sound is the same piece of the whole.
        const int frame = SequenceRenderPlan.SamplesPerFrame * 2 * sizeof(short);
        Assert.Equal(samples[(10 * frame)..(14 * frame)], window);
        var sound = samples.Chunk(frame).Select((part, index) => $"som do quadro {index}: {Convert.ToHexStringLower(SHA256.HashData(part))}").ToArray();
        Assert.Equal(item.Document.DurationFrames, sound.Length);

        var tool = (await runner.RunAsync("ffmpeg", ["-version"], default)).StandardOutput.Split('\n')[0].Split(" Copyright")[0].Trim();
        string[] now = [tool, .. frames, .. sound];
        Record(RenderFile, string.Join('\n', now) + "\n");
        FailAfterRecording();
        var recorded = Recorded(RenderFile).TrimEnd('\n').Split('\n');
        var changed = now.Skip(1).Except(recorded.Skip(1)).Select(line => line.Split(':')[0]).ToArray();
        if (changed.Length == 0 && now.Length == recorded.Length) return;
        Assert.Fail($"{changed.Length} de {now.Length - 1} trechos do render saem diferentes do registro: {string.Join(", ", changed)}.\n" +
            (tool == recorded[0] ? "O FFmpeg é o mesmo do registro. Se o texto do grafo também mudou, comece por ele."
                : $"O registro é do «{recorded[0]}» e esta máquina tem «{tool}»: os quadros não são comparáveis entre os dois."));

        async Task<string> RenderAsync(string mode, long? start = null, long? end = null)
        {
            var spec = new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), mode, start, end, null, null, null, null).Resolve(item.Document, null);
            var work = Directory.CreateDirectory(Path.Combine(folder, $"{mode}-{start}")).FullName;
            return Path.Combine(work, (await renderer.RenderAsync(plan, null, spec, source, work, _ => Task.CompletedTask, default)).Name);
        }

        async Task<byte[]> SamplesAsync(string wave)
        {
            var raw = wave + ".raw";
            await runner.RunAsync("ffmpeg", ["-v", "error", "-nostdin", "-i", wave, "-f", "s16le", "-c:a", "pcm_s16le", raw], default);
            return await File.ReadAllBytesAsync(raw);
        }
    }

    // The options SequenceService writes revisions with. They are private there, and a copy here could drift from them.
    private static readonly JsonSerializerOptions StoredJson = (JsonSerializerOptions)typeof(SequenceService)
        .GetField("Json", BindingFlags.NonPublic | BindingFlags.Static)!.GetValue(null)!;

    private static string Recorded(string name)
    {
        var path = Path.Combine(SequenceRecord.Folder, name);
        return File.Exists(path) ? File.ReadAllText(path) : throw new FileNotFoundException(
            $"Falta o registro {name}. Grave numa pasta vazia com {SequenceRecord.RecordVariable} e copie só o arquivo do caso novo.");
    }

    private static readonly string? Recording = Environment.GetEnvironmentVariable(SequenceRecord.RecordVariable);

    private static void Record(string name, string text)
    {
        if (string.IsNullOrEmpty(Recording)) return;
        Directory.CreateDirectory(Recording);
        File.WriteAllText(Path.Combine(Recording, name), text);
    }

    private static void FailAfterRecording() =>
        Assert.True(string.IsNullOrEmpty(Recording), $"Gravado em {Recording}. Isto não é uma verificação: rode de novo sem {SequenceRecord.RecordVariable}.");

    public void Dispose()
    {
        try { Directory.Delete(folder, true); }
        catch (IOException) { }
    }
}
