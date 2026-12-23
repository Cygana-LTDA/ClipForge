using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Sources;

/// <summary>What the job has to keep, frozen when it was asked for.</summary>
internal sealed record SourcePiecesPlan(decimal MarginSeconds, IReadOnlyList<SourceRange> Ranges);

/// <summary>
/// Copies stretches of an original into one smaller file, packet by packet, and proves the copy before anyone relies on it
/// (docs/index.html#fonte-trechos). It never touches the original.
/// </summary>
public sealed class SourcePiecesWriter(AppPaths paths, IExternalProcessRunner runner, SequenceSourceReader reader, ILogger<SourcePiecesWriter> logger)
{
    private readonly record struct Packet(int Stream, long Pts, UInt128 Hash);

    internal string Folder(Guid projectId, Guid retentionId) =>
        paths.SafeUnderRoot(Path.Combine(paths.Project(projectId), "source-pieces", retentionId.ToString("N")));

    internal async Task ProcessAsync(AppDbContext db, Job job, CancellationToken ct)
    {
        var retention = await db.SourceRetentions.SingleAsync(row => row.JobId == job.Id, ct);
        if (retention.ManifestJson is not null) return;
        var project = await db.Projects.AsNoTracking().SingleAsync(row => row.Id == retention.ProjectId, ct);
        if (project.KeptSourceJson is not null) throw new SequenceMediaException("A fonte deste projeto já foi liberada.");
        var plan = JsonSerializer.Deserialize<SourcePiecesPlan>(retention.RequestJson)!;
        var folder = Folder(project.Id, retention.Id);
        // Only this request writes here, and it has no manifest yet: whatever is inside is what an interrupted attempt left.
        if (Directory.Exists(folder)) Directory.Delete(folder, true);
        Directory.CreateDirectory(folder);
        try
        {
            var source = await reader.ReadAsync(project, ct);
            await ProgressAsync(25);
            var output = Path.Combine(folder, "source" + Path.GetExtension(project.SourcePath).ToLowerInvariant());
            var ranges = await CopyAsync(project.SourcePath, output, source, plan.Ranges, ProgressAsync, ct);
            await using var file = File.OpenRead(output);
            var manifest = new KeptSource(KeptSource.ContractName, KeptSource.CurrentVersion, source, new FileInfo(project.SourcePath).Length,
                Path.GetRelativePath(paths.Project(project.Id), output).Replace('\\', '/'), file.Length,
                Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct)), ranges, plan.MarginSeconds);
            retention.ManifestJson = manifest.Write();
            // An earlier copy nobody released is replaced by this one. No release can be running: it refuses while a job is active.
            var replaced = await db.SourceRetentions.Where(row => row.ProjectId == project.Id && row.Id != retention.Id && row.ReleasedAt == null).ToListAsync(ct);
            db.SourceRetentions.RemoveRange(replaced);
            await db.SaveChangesAsync(ct);
            foreach (var old in replaced.Select(row => Folder(project.Id, row.Id)).Where(Directory.Exists))
                try { Directory.Delete(old, true); }
                catch (Exception error) when (error is IOException or UnauthorizedAccessException) { logger.LogWarning(error, "A cópia antiga dos trechos ficou em {Folder}.", old); }
        }
        catch
        {
            try { Directory.Delete(folder, true); }
            catch (Exception error) { logger.LogWarning(error, "Não foi possível limpar os trechos incompletos em {Folder}.", folder); }
            throw;
        }

        async Task ProgressAsync(int value)
        {
            job.Progress = value;
            await db.SaveChangesAsync(ct);
        }
    }

    private async Task<IReadOnlyList<SourceRange>> CopyAsync(string input, string output, SequenceSource source, IReadOnlyList<SourceRange> wanted,
        Func<int, Task> progress, CancellationToken ct)
    {
        var video = source.Streams.First(stream => stream.Kind == "video");
        var keyframes = new List<long>();
        var original = await PacketsAsync(input, output, source, packet => keyframes.Add(packet), ct);
        await progress(55);
        keyframes.Sort();
        if (keyframes.Count == 0) throw new SequenceMediaException("O vídeo original não tem quadros-chave legíveis, então não dá para guardar só trechos dele.");

        // A stretch can only begin at a keyframe. The first group always stays: it holds the first timestamp of the file, and
        // every reader counts its seconds from there.
        var origin = source.OriginMicroseconds / 1_000_000m;
        var tick = (decimal)video.TimeBase.Numerator / video.TimeBase.Denominator;
        var pieces = new List<(long From, long To)> { (long.MinValue, keyframes.Count > 1 ? keyframes[1] : long.MaxValue) };
        foreach (var range in wanted)
        {
            var (start, end) = ((range.StartSeconds + origin) / tick, (range.EndSeconds + origin) / tick);
            // One more group before it. A reader that seeks to the first picture of a stretch also decodes the sound just before
            // that picture. Without it the AAC decoder reached the cut in another state and some samples changed by one level.
            var first = keyframes.FindLastIndex(pts => pts <= start);
            var from = first > 0 ? keyframes[first - 1] : long.MinValue;
            var to = keyframes.FirstOrDefault(pts => pts >= end, long.MaxValue);
            if (from <= pieces[^1].To) pieces[^1] = pieces[^1] with { To = Math.Max(pieces[^1].To, to) };
            else pieces.Add((from, to));
        }

        // Half a tick below the boundary, in seconds, says the same thing in the time base of every stream.
        string Before(long pts) => ((pts - .5m) * tick).ToString("0.############", CultureInfo.InvariantCulture);
        var keep = string.Join("+", pieces.Select(piece => (piece.From, piece.To) switch
        {
            (long.MinValue, long.MaxValue) => "1",
            (long.MinValue, var to) => $"lt(pts*tb,{Before(to)})",
            (var from, long.MaxValue) => $"gte(pts*tb,{Before(from)})",
            var (from, to) => $"gte(pts*tb,{Before(from)})*lt(pts*tb,{Before(to)})"
        }));
        var last = source.Streams.Max(stream => stream.Index);
        var container = Path.GetExtension(output);
        // A track writer that picks another clock would shift the ticks the documents store.
        string[] clock = container is ".mp4" or ".mov" ? ["-video_track_timescale", video.TimeBase.Denominator.ToString(CultureInfo.InvariantCulture)] : [];
        await FfmpegAsync(["-hide_banner", "-nostdin", "-v", "error", "-n", "-copyts", "-protocol_whitelist", "file", "-i", input,
            .. Enumerable.Range(0, last + 1).SelectMany(index => new[] { "-map", $"0:{index}" }),
            "-c", "copy", "-bsf", $"noise=drop='not({keep})'", "-avoid_negative_ts", "disabled", .. clock, output], ct);
        await progress(80);

        // The proof: the same clocks, and exactly the packets that were chosen, each with the bytes and the time it had.
        var copied = await reader.ReadAsync(new Project { Id = source.ProjectId, OriginalFileName = source.FileName, SourcePath = output }, ct);
        if (copied.OriginMicroseconds != source.OriginMicroseconds || copied.Streams.Count != source.Streams.Count ||
            copied.Streams.Zip(source.Streams).Any(pair => pair.First with { DurationTicks = null } != pair.Second with { DurationTicks = null }))
            throw Unproven();
        var rates = source.Streams.ToDictionary(stream => stream.Index, stream => (decimal)stream.TimeBase.Numerator / stream.TimeBase.Denominator);
        var bounds = pieces.Select(piece => (From: piece.From == long.MinValue ? decimal.MinValue : (piece.From - .5m) * tick,
            To: piece.To == long.MaxValue ? decimal.MaxValue : (piece.To - .5m) * tick)).ToArray();
        var chosen = original.Where(packet => packet.Pts * rates[packet.Stream] is var time && bounds.Any(bound => time >= bound.From && time < bound.To)).ToArray();
        var found = (await PacketsAsync(output, output, source, _ => { }, ct)).ToArray();
        Array.Sort(chosen, Order);
        Array.Sort(found, Order);
        if (!chosen.AsSpan().SequenceEqual(found)) throw Unproven();
        await progress(95);

        var duration = source.DurationMicroseconds / 1_000_000m;
        return SourceRanges.Merge(pieces.Select(piece => new SourceRange(piece.From == long.MinValue ? 0 : piece.From * tick - origin,
            piece.To == long.MaxValue ? duration : piece.To * tick - origin)), 0, duration);

        static int Order(Packet left, Packet right) => (left.Stream, left.Pts, left.Hash).CompareTo((right.Stream, right.Pts, right.Hash));
        static SequenceMediaException Unproven() =>
            new("A cópia dos trechos não ficou igual ao original, então foi descartada. O original continua no lugar.");
    }

    /// <summary>Every packet of the streams a sequence reads. Three hours of video are about a million of them, 32 bytes each.</summary>
    private async Task<List<Packet>> PacketsAsync(string path, string work, SequenceSource source, Action<long> keyframe, CancellationToken ct)
    {
        var video = source.Streams.First(stream => stream.Kind == "video").Index;
        var wanted = source.Streams.Select(stream => stream.Index).ToHashSet();
        var packets = new List<Packet>();
        var broken = false;
        // Written to a file: the list of a long original is too big to be kept as the output of a process.
        var list = Path.Combine(Path.GetDirectoryName(work)!, "packets.csv");
        await runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-show_data_hash", "md5",
            "-show_entries", "packet=stream_index,pts,flags,data_hash", "-of", "csv=p=0", "-o", list, path], ct, timeout: TimeSpan.FromHours(3));
        await foreach (var line in File.ReadLinesAsync(list, ct))
        {
            var fields = line.Trim().Split(',');
            if (!int.TryParse(fields[0], out var stream) || !wanted.Contains(stream)) continue;
            if (fields.Length < 4 || !long.TryParse(fields[1], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var pts) ||
                !UInt128.TryParse(fields[3].AsSpan(fields[3].IndexOf(':') + 1), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var hash))
            {
                broken = true;
                break;
            }
            packets.Add(new(stream, pts, hash));
            if (stream == video && fields[2].StartsWith('K')) keyframe(pts);
        }
        File.Delete(list);
        // A packet without a time cannot be placed in a stretch.
        if (broken || packets.Count == 0) throw new SequenceMediaException("O vídeo original tem partes sem marcação de tempo, então não dá para guardar só trechos dele.");
        return packets;
    }

    private async Task FfmpegAsync(IReadOnlyList<string> arguments, CancellationToken ct)
    {
        try { await runner.RunAsync("ffmpeg", arguments, ct, timeout: TimeSpan.FromHours(3)); }
        catch (ProcessFailedException error)
        {
            logger.LogWarning(error, "O FFmpeg não copiou os trechos do original.");
            throw new SequenceMediaException("O FFmpeg não conseguiu copiar os trechos deste arquivo. O original continua no lugar.");
        }
    }
}
