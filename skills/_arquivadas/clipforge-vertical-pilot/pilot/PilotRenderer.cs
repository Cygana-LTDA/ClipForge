using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using ClipForge.Api.Services;

namespace ClipForge.VerticalPilot;

internal sealed record ContactFrame(int Frame, string[] Events);
internal sealed record PilotOutput(string File, string Sha256, long Bytes);
internal sealed record PilotOutputs(string RevisionId, int Fps, int TotalFrames, long CompositionMilliseconds,
    long ContactSheetMilliseconds, PilotOutput Preview, PilotOutput Final, PilotOutput ContactSheet, ContactFrame[] ContactFrames);

internal sealed class PilotRenderer(PilotWorkspace store, IExternalProcessRunner process)
{
    private readonly SemaphoreSlim renderSlot = new(1);
    private const int SamplesPerFrame = 48_000 / PilotWorkspace.Fps;
    private const int ContactColumns = 4;

    public async Task<PilotOutputs> RenderAsync(string id, EditRevision revision, CancellationToken ct)
    {
        await renderSlot.WaitAsync(ct);
        try
        {
            var manifest = store.OutputPath(id, "manifest.json")!;
            if (File.Exists(manifest))
                return JsonSerializer.Deserialize<PilotOutputs>(await File.ReadAllBytesAsync(manifest, ct), PilotWorkspace.Json)!;

            // Publish the complete bundle only after both encodes and the sheet are in place.
            var temporary = Directory.CreateTempSubdirectory("clipforge-vertical-pilot-");
            var stage = Path.Combine(store.OutputRoot, $".stage-{Guid.NewGuid():N}");
            try
            {
                Directory.CreateDirectory(stage);
                await store.VerifyAssetsAsync(ct);
                // Drawtext filenames are relative to avoid FFmpeg's drive-colon parsing on Windows.
                File.Copy(store.Input("font.ttf"), Path.Combine(temporary.FullName, "font.ttf"));
                var filter = await BuildCompositionAsync(temporary.FullName, revision, ct);
                var previewPath = Path.Combine(stage, "preview.mp4");
                var finalPath = Path.Combine(stage, "final.mp4");
                var contactPath = Path.Combine(stage, "contact-sheet.png");
                var stopwatch = Stopwatch.StartNew();
                await FFmpegAsync(["-i", store.Input(revision.Assets.Source.File),
                    "-stream_loop", "-1", "-i", store.Input(revision.Assets.Broll.File),
                    "-i", store.Input(revision.Assets.Music.File), "-filter_complex", filter,
                    .. Encode("preview", 22, previewPath), .. Encode("final", 17, finalPath)], temporary.FullName, ct);
                var compositionMilliseconds = stopwatch.ElapsedMilliseconds;
                var frames = ContactPoints(revision);
                stopwatch.Restart();
                // Windows can hold an FFmpeg working directory open while the process exits.
                // Keep that directory separate from the output folder we publish by rename.
                await FFmpegAsync(["-i", finalPath, "-vf", ContactFilter(frames), "-frames:v", "1", "-threads", "1",
                    "-update", "1", contactPath], temporary.FullName, ct);
                var contactMilliseconds = stopwatch.ElapsedMilliseconds;
                var outputs = new PilotOutputs(id, PilotWorkspace.Fps, revision.TotalFrames, compositionMilliseconds,
                    contactMilliseconds, await DescribeAsync(previewPath, ct), await DescribeAsync(finalPath, ct),
                    await DescribeAsync(contactPath, ct), frames);
                await File.WriteAllBytesAsync(Path.Combine(stage, "manifest.json"),
                    JsonSerializer.SerializeToUtf8Bytes(outputs, PilotWorkspace.Json), ct);
                ct.ThrowIfCancellationRequested();
                var destination = Path.GetDirectoryName(manifest)!;
                try { Directory.Move(stage, destination); }
                catch (IOException) when (File.Exists(manifest))
                {
                    // A second local host may have published the same revision while this host rendered.
                    return JsonSerializer.Deserialize<PilotOutputs>(await File.ReadAllBytesAsync(manifest, ct), PilotWorkspace.Json)!;
                }
                return outputs;
            }
            finally
            {
                temporary.Delete(recursive: true);
                if (Directory.Exists(stage)) Directory.Delete(stage, recursive: true);
            }
        }
        finally { renderSlot.Release(); }
    }

    private async Task FFmpegAsync(string[] args, string workingDirectory, CancellationToken ct) =>
        await process.RunAsync("ffmpeg", ["-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-filter_threads", "1",
            "-filter_complex_threads", "1", .. args], ct, workingDirectory, TimeSpan.FromMinutes(2));

    private static async Task<string> BuildCompositionAsync(string directory, EditRevision revision, CancellationToken ct)
    {
        var graph = new List<string>
        {
            "[0:v]split=2[src0][src1]",
            "[0:a]aresample=48000,asplit=2[voice0][voice1]",
        };
        for (var index = 0; index < revision.Shots.Length; index++)
        {
            var shot = revision.Shots[index];
            var scale = Interpolate(shot.Framing, key => key.Scale);
            var x = Interpolate(shot.Framing, key => key.X);
            var y = Interpolate(shot.Framing, key => key.Y);
            graph.Add($"[src{index}]trim=start_frame={shot.SourceStartFrame}:end_frame={shot.SourceEndFrame}," +
                "setpts=PTS-STARTPTS,scale=1080:1920," +
                $"zoompan=z='{scale}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':d=1:s=360x640:fps=30,setsar=1[v{index}]");
            graph.Add($"[voice{index}]atrim=start_sample={shot.SourceStartFrame * SamplesPerFrame}:" +
                $"end_sample={shot.SourceEndFrame * SamplesPerFrame},asetpts=PTS-STARTPTS[a{index}]");
        }

        var broll = revision.Edit.Broll;
        var graphic = revision.Edit.Graphic;
        graph.Add("[v0][v1]concat=n=2:v=1:a=0[sequence]");
        graph.Add("[1:v]scale=132:234,setsar=1,format=yuv420p[broll]");
        graph.Add($"[sequence][broll]overlay=x=214:y=232:shortest=1:enable='{Enable(broll.StartFrame, broll.EndFrame)}'[insert]");
        await File.WriteAllTextAsync(Path.Combine(directory, "graphic.txt"), graphic.Text, ct);
        var graphicEnabled = Enable(graphic.Frames.StartFrame, graphic.Frames.EndFrame);
        var overlays = new List<string>
        {
            $"[insert]drawbox=x=18:y=56:w=324:h=56:color=0x12223f:t=fill:enable='{graphicEnabled}'",
            DrawText("graphic.txt", 20, "(w-text_w)/2", "74", "0xffdf74", graphicEnabled),
        };
        var captions = revision.Shots.SelectMany(shot => shot.Captions).ToArray();
        for (var index = 0; index < captions.Length; index++)
        {
            var caption = captions[index];
            var file = $"caption-{index}.txt";
            await File.WriteAllTextAsync(Path.Combine(directory, file), caption.Text, ct);
            var enabled = Enable(caption.StartFrame, caption.EndFrame);
            overlays.Add($"drawbox=x=24:y=528:w=312:h=72:color=0x101928:t=fill:enable='{enabled}'");
            overlays.Add(DrawText(file, 31, "(w-text_w)/2", "548", "white", enabled));
        }
        graph.Add(string.Join(',', overlays) + ",format=yuv420p,split=2[vpreview][vfinal]");
        graph.Add("[a0][a1]concat=n=2:v=0:a=1,lowpass=f=3300,asplit=2[voice][detector]");
        graph.Add($"[2:a]aresample=48000,atrim=end_sample={revision.TotalFrames * SamplesPerFrame}," +
            $"asetpts=PTS-STARTPTS,volume={Number(revision.Edit.MusicGain)}[bed]");
        graph.Add("[bed][detector]sidechaincompress=threshold=0.035:ratio=8:attack=8:release=170[ducked]");
        graph.Add("[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9:level=0:latency=1," +
            "asplit=2[apreview][afinal]");
        return string.Join(";\n", graph);
    }

    private static string Interpolate(Framing[] keys, Func<Framing, double> read)
    {
        var tail = Number(read(keys[^1]));
        for (var index = keys.Length - 2; index >= 0; index--)
        {
            var left = keys[index];
            var right = keys[index + 1];
            tail = $"if(lt(on,{right.Frame}),{Number(read(left))}+({Number(read(right) - read(left))})*" +
                $"(on-{left.Frame})/{right.Frame - left.Frame},{tail})";
        }
        return tail;
    }

    private static string Number(double value) => value.ToString("G17", CultureInfo.InvariantCulture);
    private static string Enable(int first, int end) => $"gte(n,{first})*lt(n,{end})";
    private static string DrawText(string file, int size, string x, string y, string color, string enabled) =>
        $"drawtext=fontfile=font.ttf:textfile={file}:expansion=none:fontsize={size}:x={x}:y={y}:fontcolor={color}:enable='{enabled}'";
    private static string[] Encode(string label, int crf, string path) =>
        ["-map", $"[v{label}]", "-map", $"[a{label}]", "-c:v", "libx264", "-preset", "fast", "-crf",
            crf.ToString(CultureInfo.InvariantCulture), "-threads", "2", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", path];

    private static string ContactFilter(ContactFrame[] frames)
    {
        var expression = string.Join('+', frames.Select(frame => $"eq(n,{frame.Frame})"));
        var rows = (frames.Length + ContactColumns - 1) / ContactColumns;
        return $"select='{expression}',scale=144:256,tile={ContactColumns}x{rows}:nb_frames={frames.Length}:padding=4:margin=4";
    }

    private static ContactFrame[] ContactPoints(EditRevision revision)
    {
        var events = new SortedDictionary<int, List<string>>();
        void Mark(int frame, string label)
        {
            if (frame < 0 || frame >= revision.TotalFrames) return;
            if (!events.TryGetValue(frame, out var labels)) events[frame] = labels = [];
            labels.Add(label);
        }
        void Surround(int boundary, string label)
        {
            Mark(boundary - 1, $"{label}:before");
            Mark(boundary, $"{label}:after");
        }

        Mark(0, "start");
        foreach (var shot in revision.Shots)
        {
            if (shot.StartFrame > 0) Surround(shot.StartFrame, $"{shot.Id}:cut");
            foreach (var key in shot.Framing.Skip(1))
                Surround(shot.StartFrame + key.Frame, $"{shot.Id}:keyframe");
            foreach (var caption in shot.Captions)
            {
                Surround(caption.StartFrame, $"caption:{caption.Text}:in");
                Surround(caption.EndFrame, $"caption:{caption.Text}:out");
            }
        }
        Surround(revision.Edit.Broll.StartFrame, "broll:in");
        Surround(revision.Edit.Broll.EndFrame, "broll:out");
        Surround(revision.Edit.Graphic.Frames.StartFrame, "graphic:in");
        Surround(revision.Edit.Graphic.Frames.EndFrame, "graphic:out");
        Mark(revision.TotalFrames - 1, "end");
        return events.Select(pair => new ContactFrame(pair.Key, pair.Value.ToArray())).ToArray();
    }

    private static async Task<PilotOutput> DescribeAsync(string path, CancellationToken ct) =>
        new(Path.GetFileName(path), await PilotWorkspace.DigestFileAsync(path, ct), new FileInfo(path).Length);
}
