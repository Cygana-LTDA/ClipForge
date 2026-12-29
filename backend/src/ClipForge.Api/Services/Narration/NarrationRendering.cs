using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Threading.Channels;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Narration;

public sealed partial class NarrationService
{
    private const int SampleRate = 24000;

    /// <summary>Process a persisted job. A completed publication can be replayed after a crash before the queue marks success.</summary>
    public async Task ProcessJobAsync(Guid jobId, CancellationToken ct)
    {
        var setup = await WithTransactionAsync(write: false, (db, token) => ReadRenderingSetupAsync(db, jobId, token), ct);
        if (setup is null)
            return;
        await EnsureInstalledAsync(setup.Profile, ct);
        var workspace = paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "work", $"{jobId:N}-{Guid.NewGuid():N}"));
        Directory.CreateDirectory(workspace);
        try
        {
            var revisionId = Guid.NewGuid();
            var plans = new List<SegmentPlan>(setup.Paragraphs.Count);
            foreach (var paragraph in setup.Paragraphs)
            {
                ct.ThrowIfCancellationRequested();
                plans.Add(await PlanSegmentAsync(setup, paragraph, workspace, ct));
            }
            var pending = plans.Where(plan => plan.Reused is null).ToArray();
            var reusedCount = plans.Count - pending.Length;
            // One paragraph may ask for its own seed; the room tone of the master keeps the one of the revision.
            var seed = NarrationEngines.TakeSeed(setup.Profile, setup.NextNumber);
            if (pending.Length == 0) Scheduling.JobMemoryMeter.NoteReused();       // the model never opens: only the parts are joined
            IReadOnlyList<NarrationAudioMeasurement> measurements = pending.Length == 0 ? [] : await RenderPendingAsync(jobId, setup.Profile,
                pending.Select(plan => new NarrationRenderItem(plan.Row.SpokenText, plan.Path, plan.Seed)).ToArray(),
                count => 5 + 85 * (reusedCount + count) / plans.Count, ct);
            if (measurements.Count != pending.Length)
                throw new InvalidDataException("O worker não devolveu uma medição por trecho.");
            var rendered = new List<StagedSegment>(plans.Count);
            var next = 0;
            foreach (var plan in plans)
                rendered.Add(await StageSegmentAsync(setup, revisionId, plan, plan.Reused is null ? measurements[next++] : null, ct));
            await UpdateProgressAsync(jobId, 90, ct);
            var assembly = rendered.Select(item => new NarrationAssemblyPart(item.Path, item.Segment.PauseAfterMilliseconds))
                .ToArray();
            var combined = Path.Combine(workspace, "master.wav");
            // GPU-engine masters get room tone seeded like the take; Kokoro masters are assembled exactly as before.
            var finishing = seed is { } take && NarrationEngines.IsGpu(setup.Profile.ModelId) ? new NarrationFinishing(take) : null;
            var measurement = await worker.AssembleAsync(assembly, finishing, combined, ct);
            var expectedFrames = rendered.Sum(item => item.Segment.Frames + item.Segment.PauseAfterMilliseconds * (SampleRate / 1000L));
            var (loudness, peak) = RequireValidMaster(measurement, expectedFrames);
            var master = await StageAudioAsync(combined, measurement, ct);

            await WithTransactionAsync(write: true, async (db, token) =>
            {
                var work = await db.Set<NarrationWork>().Include(item => item.Job).SingleAsync(item => item.JobId == jobId, token);
                if (work.ResultRevisionId is not null)
                    return false;
                RequireRunningJob(work);
                // Keep the assembled revision hidden if the production or source approval changed during synthesis.
                await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, work.ProductionProjectId, work.ScriptRevisionId, token);
                var current = await CurrentRevisionAsync(db, work.ProductionProjectId, token);
                EnsureBase(current, work.ExpectedRevisionId);
                // Validate the whole attempt before publishing any blobs. Unreferenced whole blobs from an interrupted SQLite
                // commit can safely be reused because their names identify immutable bytes.
                foreach (var staged in rendered)
                {
                    if (staged.Audio is { } audio)
                        await RetainAudioAsync(audio, token);
                }
                await RetainAudioAsync(master, token);
                db.Set<NarrationRevision>().Add(new NarrationRevision
                {
                    Id = revisionId, ProductionProjectId = work.ProductionProjectId, ScriptRevisionId = work.ScriptRevisionId,
                    ProfileId = work.ProfileId, Number = (current?.Number ?? 0) + 1, AudioSha256 = master.Hash,
                    Frames = measurement.Frames, SampleRate = measurement.SampleRate, LoudnessLufs = loudness,
                    TruePeakDb = peak, CreatedAt = timeProvider.GetUtcNow(),
                    Segments = rendered.Select(row => row.Segment).ToList(),
                });
                work.ResultRevisionId = revisionId;
                work.Job.Progress = 98;
                // F4 "Tempo": the Whisper pass is persisted with the revision, so every published revision gets exactly one
                // queued transcription. The queue dispatches it after this job (and its TTS process) finished.
                AddTranscriptionJob(db, work.ProductionProjectId, revisionId, timeProvider.GetUtcNow());
                token.ThrowIfCancellationRequested();
                await db.SaveChangesAsync(token);
                return true;
            }, ct);
        }
        finally
        {
            // The directory belongs to this attempt only. Published blobs are content-addressed and may be shared.
            try { Directory.Delete(workspace, recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private static async Task<RenderingSetup?> ReadRenderingSetupAsync(AppDbContext db, Guid jobId, CancellationToken ct)
    {
        var work = await db.Set<NarrationWork>().AsNoTracking().Include(item => item.Job)
            .SingleOrDefaultAsync(item => item.JobId == jobId, ct)
            ?? throw new InvalidOperationException("Job de narração sem comando persistido.");
        if (work.ResultRevisionId is not null)
            return null;
        RequireRunningJob(work);
        var script = await EnglishScriptService.RequireCurrentApprovedRevisionAsync(db, work.ProductionProjectId, work.ScriptRevisionId, ct);
        var profile = ReadProfile(await FindProfileAsync(db, work.ProductionProjectId, work.ProfileId, ct));
        var current = await CurrentRevisionAsync(db, work.ProductionProjectId, ct);
        EnsureBase(current, work.ExpectedRevisionId);
        var forced = JsonSerializer.Deserialize<Guid[]>(work.RegenerateParagraphIdsJson, ProductionJson.Options)
            ?? throw new InvalidOperationException("Job sem seleção de regeneração persistida.");
        var choices = JobChoices.Read(work.ChoicesJson);
        var paragraphs = BuildParagraphs(script.Document, profile);
        var candidates = await ReusableAudioAsync(db, work.ProductionProjectId,
            paragraphs.Select(row => row.InputSha256).ToHashSet(StringComparer.Ordinal), ct);
        return new RenderingSetup(profile, paragraphs, forced.ToHashSet(), current?.Segments.ToDictionary(row => row.ParagraphId) ?? [],
            candidates, current is not null && current.ScriptRevisionId == script.Id && current.ProfileId == work.ProfileId,
            (current?.Number ?? 0) + 1, choices.Seeds.ToDictionary(choice => choice.ParagraphId, choice => choice.Seed),
            await FindTakesAsync(db, work.ProductionProjectId, choices, paragraphs, current, ct));
    }

    /// <summary>Decides whether a paragraph reuses verified audio or needs a new rendering, before any synthesis starts.</summary>
    private async Task<SegmentPlan> PlanSegmentAsync(RenderingSetup setup, RenderingParagraph row, string workspace, CancellationToken ct)
    {
        NarrationSegment? reused = null;
        if (setup.Takes.TryGetValue(row.Paragraph.Id, out var chosen))
        {
            // Asked by name: another audio in its place would be a take nobody chose.
            reused = await ArtifactMatchesAsync(chosen.AudioSha256, ct) ? chosen
                : throw new InvalidDataException($"O áudio da tomada escolhida para o parágrafo {row.Number} não está mais disponível.");
        }
        else if (!setup.Seeds.ContainsKey(row.Paragraph.Id) && !setup.Force.Contains(row.Paragraph.Id))
        {
            if (setup.Current.TryGetValue(row.Paragraph.Id, out var same) && same.InputSha256 == row.InputSha256
                && await ArtifactMatchesAsync(same.AudioSha256, ct))
                reused = same;
            else if (setup.Candidates.TryGetValue(row.InputSha256, out var match) && await ArtifactMatchesAsync(match.AudioSha256, ct))
                reused = match;
        }
        var segmentId = Guid.NewGuid();
        return new SegmentPlan(row, segmentId, reused is null ? Path.Combine(workspace, $"{segmentId:N}.wav") : ArtifactPath(reused.AudioSha256),
            reused, reused is null ? setup.Seeds.TryGetValue(row.Paragraph.Id, out var asked) ? asked : NarrationEngines.TakeSeed(setup.Profile, setup.NextNumber)
                : reused.Seed);
    }

    /// <summary>
    /// Renders every pending paragraph in one worker call. Progress is written from this task while the worker reports
    /// paragraphs; if the job stops being Running (cancelled elsewhere) the worker call is cancelled too.
    /// </summary>
    private async Task<IReadOnlyList<NarrationAudioMeasurement>> RenderPendingAsync(Guid jobId, NarrationVoiceProfileDocument profile,
        IReadOnlyList<NarrationRenderItem> items, Func<int, int> progress, CancellationToken ct)
    {
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct);
        var counts = Channel.CreateUnbounded<int>(new UnboundedChannelOptions { SingleReader = true });
        var render = Task.Run(async () =>
        {
            try { return await worker.RenderBatchAsync(profile, items, count => counts.Writer.TryWrite(count), linked.Token); }
            finally { counts.Writer.TryComplete(); }
        }, CancellationToken.None);
        try
        {
            await foreach (var count in counts.Reader.ReadAllAsync(linked.Token))
                await UpdateProgressAsync(jobId, progress(count), linked.Token);
        }
        catch
        {
            await linked.CancelAsync();
            try { await render; }
            catch (Exception) { /* The progress failure below is the cause; the worker only stopped because of it. */ }
            throw;
        }
        return await render;
    }

    private async Task<StagedSegment> StageSegmentAsync(RenderingSetup setup, Guid revisionId, SegmentPlan plan,
        NarrationAudioMeasurement? rendered, CancellationToken ct)
    {
        var row = plan.Row;
        var reused = plan.Reused;
        string audioHash;
        PreparedAudio? prepared = null;
        NarrationAudioMeasurement measurement;
        if (reused is null)
        {
            measurement = rendered ?? throw new InvalidOperationException("Trecho sem medição de renderização.");
            prepared = await StageAudioAsync(plan.Path, measurement, ct);
            audioHash = prepared.Hash;
        }
        else
        {
            audioHash = reused.AudioSha256;
            measurement = new NarrationAudioMeasurement(reused.Frames, reused.SampleRate, null, null);
        }

        NarrationSegmentReview? carried = null;
        if (setup.CarryReview && reused?.Review is { } review && setup.Current.TryGetValue(row.Paragraph.Id, out var previous)
            && previous.Id == reused.Id)
        {
            // The reviewed bytes and timing are unchanged for this paragraph. A forced regeneration requires a fresh review.
            carried = new NarrationSegmentReview
            {
                SegmentId = plan.SegmentId, Decision = review.Decision, Reason = review.Reason,
                ReviewedAt = review.ReviewedAt, InheritedFromSegmentId = reused.Id,
            };
        }

        var segment = new NarrationSegment
        {
            Id = plan.SegmentId, NarrationRevisionId = revisionId, ParagraphId = row.Paragraph.Id, Number = row.Number,
            Text = row.Paragraph.Text, PauseAfterMilliseconds = row.Paragraph.PauseAfterMilliseconds,
            InputSha256 = row.InputSha256, AudioSha256 = audioHash, Frames = measurement.Frames,
            SampleRate = measurement.SampleRate, Reused = reused is not null, Seed = plan.Seed, Review = carried,
        };
        return new StagedSegment(segment, plan.Path, prepared);
    }

    private static IReadOnlyList<RenderingParagraph> BuildParagraphs(EnglishScriptDocument script, NarrationVoiceProfileDocument profile)
    {
        Dictionary<string, string> pronunciations = new(StringComparer.OrdinalIgnoreCase);
        foreach (var entry in script.Glossary)
            pronunciations.Add(entry.Term, entry.Pronunciation);
        var pattern = pronunciations.Count == 0 ? null : new Regex(
            @"(?<![\p{L}\p{N}])(?:" + string.Join('|', pronunciations.Keys.OrderByDescending(key => key.Length).Select(Regex.Escape))
            + @")(?![\p{L}\p{N}])", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
        return script.Sections.SelectMany(section => section.Paragraphs).Select((paragraph, index) =>
        {
            var spoken = paragraph.Text.ReplaceLineEndings("\n").Trim();
            if (pattern is not null)
                spoken = pattern.Replace(spoken, match => pronunciations.GetValueOrDefault(match.Value, match.Value));
            // The hash covers exactly the synthesis input. Pauses belong to the master, so changing one is inaudible in this WAV.
            return new RenderingParagraph(paragraph, index + 1, spoken, Hash(new { synthesisVersion = 1, profile, text = spoken }));
        }).ToArray();
    }

    private static async Task<Dictionary<string, NarrationSegment>> ReusableAudioAsync(
        AppDbContext db, Guid id, HashSet<string> hashes, CancellationToken ct)
    {
        var candidates = await (from revision in db.Set<NarrationRevision>().AsNoTracking()
                                join segment in db.Set<NarrationSegment>().AsNoTracking() on revision.Id equals segment.NarrationRevisionId
                                where revision.ProductionProjectId == id && hashes.Contains(segment.InputSha256)
                                    && (segment.Review == null || segment.Review.Decision != Rejected)
                                orderby revision.Number descending, segment.Number
                                select segment).ToListAsync(ct);
        return candidates.GroupBy(item => item.InputSha256, StringComparer.Ordinal)
            .ToDictionary(group => group.Key, group => group.First(), StringComparer.Ordinal);
    }

    private async Task UpdateProgressAsync(Guid jobId, int progress, CancellationToken ct)
    {
        await using var db = await dbFactory.CreateDbContextAsync(ct);
        var updated = await db.Jobs.Where(item => item.Id == jobId && item.Status == JobStatus.Running)
            .ExecuteUpdateAsync(setters => setters.SetProperty(item => item.Progress, progress), ct);
        if (updated == 0)
            throw new InvalidOperationException("O job de narração parou antes de publicar um resultado.");
    }

    private static void RequireRunningJob(NarrationWork work)
    {
        if (work.Job.Status != JobStatus.Running || work.Job.Kind != JobKinds.Narrate)
            throw new InvalidOperationException("Job de narração fora da fila ativa.");
    }

    private static (decimal Loudness, decimal Peak) RequireValidMaster(NarrationAudioMeasurement master, long expectedFrames) =>
        master is { LoudnessLufs: >= -17.5m and <= -14.5m and var loudness, TruePeakDb: >= -90m and <= -1.2m and var peak }
            && Math.Abs((decimal)master.Frames - expectedFrames) <= 2
            ? (loudness, peak)
            : throw new InvalidDataException("A duração ou a medição de loudness da narração completa é inválida.");

    private static async Task<PreparedAudio> StageAudioAsync(string source, NarrationAudioMeasurement measurement, CancellationToken ct)
    {
        if (measurement.Frames < 1 || measurement.SampleRate != SampleRate || ReadWavFrames(source) != measurement.Frames)
            throw new InvalidDataException("O worker retornou um WAV incompatível com a medição.");
        return new PreparedAudio(source, await FileHashAsync(source, ct));
    }

    private async Task RetainAudioAsync(PreparedAudio audio, CancellationToken ct)
    {
        var destination = ArtifactPath(audio.Hash);
        Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
        ct.ThrowIfCancellationRequested();
        try { File.Move(audio.Path, destination); }
        catch (IOException) when (File.Exists(destination))
        {
            if (!await ArtifactMatchesAsync(audio.Hash, ct))
                throw new InvalidDataException("O artefato de narração existente não corresponde ao seu hash.");
        }
    }

    private string ArtifactPath(string hash)
    {
        if (hash.Length != 64 || hash.Any(character => character is not (>= '0' and <= '9' or >= 'a' and <= 'f')))
            throw new InvalidDataException("Hash de áudio de narração inválido.");
        return paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "audio", hash + ".wav"));
    }

    private async Task<bool> ArtifactMatchesAsync(string hash, CancellationToken ct)
    {
        var path = ArtifactPath(hash);
        return File.Exists(path) && await FileHashAsync(path, ct) == hash;
    }

    private static async Task<string> FileHashAsync(string path, CancellationToken ct)
    {
        await using var stream = File.OpenRead(path);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    }

    private static long ReadWavFrames(string path)
    {
        using var stream = File.OpenRead(path);
        using var reader = new BinaryReader(stream);
        const uint riff = 0x46464952;
        const uint wave = 0x45564157;
        const uint format = 0x20746d66;
        const uint data = 0x61746164;
        if (stream.Length < 44 || reader.ReadUInt32() != riff)
            return -1;
        var riffLength = reader.ReadUInt32();
        if (riffLength + 8L != stream.Length || reader.ReadUInt32() != wave)
            return -1;
        var compatible = false;
        while (stream.Position + 8 <= stream.Length)
        {
            var chunk = reader.ReadUInt32();
            var size = reader.ReadUInt32();
            var end = stream.Position + size + (size & 1);
            if (end > stream.Length)
                return -1;
            if (chunk == format)
            {
                if (size < 16)
                    return -1;
                var encoding = reader.ReadUInt16();
                var channels = reader.ReadUInt16();
                var sampleRate = reader.ReadUInt32();
                var bytesPerSecond = reader.ReadUInt32();
                var blockAlign = reader.ReadUInt16();
                var bitsPerSample = reader.ReadUInt16();
                var pcm = encoding == 1;
                if (encoding == 0xfffe && size >= 40)
                {
                    var extensionSize = reader.ReadUInt16();
                    var validBits = reader.ReadUInt16();
                    _ = reader.ReadUInt32(); // Channel mask may be absent even for a mono PCM stream.
                    var subtype = new Guid(reader.ReadBytes(16));
                    pcm = extensionSize >= 22 && validBits == 16 && subtype == new Guid("00000001-0000-0010-8000-00aa00389b71");
                }
                compatible = pcm && channels == 1 && sampleRate == SampleRate && bytesPerSecond == 2 * SampleRate
                    && blockAlign == 2 && bitsPerSample == 16;
            }
            if (chunk == data)
                return compatible && size % 2 == 0 ? size / 2L : -1;
            stream.Position = end;
        }
        return -1;
    }

    private sealed record RenderingParagraph(EnglishScriptParagraph Paragraph, int Number, string SpokenText, string InputSha256);
    private sealed record PreparedAudio(string Path, string Hash);
    private sealed record StagedSegment(NarrationSegment Segment, string Path, PreparedAudio? Audio);
    /// <param name="Seed">Of the audio this segment will have, also when it is kept from before.</param>
    private sealed record SegmentPlan(RenderingParagraph Row, Guid SegmentId, string Path, NarrationSegment? Reused, int? Seed);
    /// <param name="NextNumber">Number the published revision will get; it selects the GPU take seed.</param>
    private sealed record RenderingSetup(NarrationVoiceProfileDocument Profile, IReadOnlyList<RenderingParagraph> Paragraphs,
        HashSet<Guid> Force, Dictionary<Guid, NarrationSegment> Current, Dictionary<string, NarrationSegment> Candidates, bool CarryReview,
        int NextNumber, Dictionary<Guid, int> Seeds, Dictionary<Guid, NarrationSegment> Takes);
}
