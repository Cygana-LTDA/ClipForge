using System.ComponentModel;
using System.Globalization;
using System.Text.Json;
using System.Security.Cryptography;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed record ReframeDetector(string Python, string Directory, string Identity, bool Available);

public sealed partial class SequenceReviewRenderer
{
    internal const string ReframingRecipe = Recipe + "/reframing-v1.1";
    /// <summary>Every script the detector loads, in the folders of the repository, which the copy keeps. Their hashes are part of the review cache identity.</summary>
    internal static readonly string[] DetectorFiles = ["worker/reframing/detect.py", "media/__init__.py", "media/face.py", "media/media_tools.py"];
    private const double CutScore = .30;
    private sealed record Candidate(SequenceTrack Track, SequenceItem Item, SequenceSegment Segment);
    private sealed record Detection(SequenceReframeRegion? Region, double? Confidence, string? Gap);

    /// <summary>The Python of the application, which has what the detector and the cut-out of the person need.</summary>
    internal static string Python(IConfiguration? configuration, IWebHostEnvironment? environment)
    {
        var configured = configuration?["Worker:PythonExecutable"] ?? "python";
        return Path.IsPathFullyQualified(configured) || configured == "python" ? configured :
            Path.GetFullPath(configured, Path.GetFullPath(Path.Combine(environment?.ContentRootPath ?? ".", "../../..")));
    }

    internal async Task<ReframeDetector> ReframeDetectorAsync(bool manual, CancellationToken ct)
    {
        var directory = Path.Combine(AppContext.BaseDirectory, "reframing");
        if (manual) return new("", directory, "explicit-source-region-v1", true);
        var python = Python(configuration, environment);
        if (DetectorFiles.Any(file => !File.Exists(Path.Combine(directory, file))))
            return new(python, directory, "detector-scripts-unavailable", false);
        var hashes = new List<string>();
        foreach (var name in DetectorFiles)
        {
            await using var file = File.OpenRead(Path.Combine(directory, name));
            hashes.Add(Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct)));
        }
        var scriptIdentity = string.Join('/', hashes);
        try
        {
            var probe = await runner.RunAsync(python, ["-B", "-c",
                "import sys,numpy; print(sys.version); print(numpy.__version__)"], ct, directory, TimeSpan.FromSeconds(15));
            return new(python, directory, scriptIdentity + "/" + probe.StandardOutput, true);
        }
        catch (Exception error) when (error is Win32Exception or ProcessFailedException ||
            error is OperationCanceledException && !ct.IsCancellationRequested)
        {
            return new(python, directory, scriptIdentity + "/numpy-unavailable", false);
        }
    }

    /// <summary>What was seen in each item and the operation proposed for it, without applying anything.</summary>
    internal async Task<(List<ReframeFinding> Findings, int OmittedItems, int OmittedGaps)> MeasureAsync(SequenceRenderPlan plan, SequenceAssembly assembly,
        SequenceReviewSpec spec, ReframeDetector detector, string sourcePath, string work, string publish,
        Dictionary<long, SequenceReviewArtifact> sourceFiles, Func<int, Task> progress, PersonFramingOptions? framing, CancellationToken ct)
    {
        framing = SequenceHorizontalPerson.Require(plan.Document.Format, reframing: true, spec.FollowPerson == true, framing);
        var measured = new List<(int Finding, ReframeShot Shot, long[] Positions, string Folder, int Width, int Height)>();
        var document = plan.Document;
        var segments = document.Segments.ToDictionary(s => s.Id);
        var entries = assembly.Segments.ToDictionary(s => s.Input.Id);
        var allVideo = document.Tracks.Where(t => t.Kind == "video").ToArray();
        var candidates = plan.Tracks(spec.TrackId, spec.ItemId).Where(t => t.Kind == "video")
            .SelectMany(t => t.Items.Where(i => i.Source is not null && i.Start < spec.EndFrame && i.End > spec.StartFrame)
                .Select(i => new Candidate(t, i, segments[i.SegmentId])))
            .OrderBy(c => c.Item.Start).ThenBy(c => c.Item.Id, StringComparer.Ordinal).ToArray();
        var selected = candidates.Take(SequenceReframing.MaxItems).ToArray();
        var findings = new List<ReframeFinding>();
        var gaps = SequencePerception.Gaps(allVideo, spec.StartFrame, spec.EndFrame);
        foreach (var gap in gaps.Take(SequenceReframing.MaxItems))
            findings.Add(new(null, null, null, null, gap.Start, gap.End, "gap", "video-gap", [], [],
                [gap.Start], null));
        if (selected.Length == 0 && findings.Count == 0)
            findings.Add(new(null, null, null, null, spec.StartFrame, spec.EndFrame, "gap", "no-video-item", [], [],
                [spec.StartFrame], null));

        for (var index = 0; index < selected.Length; index++)
        {
            var (track, item, segment) = selected[index];
            var entry = entries[segment.Id];
            var start = Math.Max(spec.StartFrame, item.Start);
            var end = Math.Min(spec.EndFrame, item.End);
            var evidence = new[] { start, (start + end - 1) / 2, end - 1 }.Distinct().ToArray();
            if (start != segment.StartFrame || end != segment.EndFrame)
                Add("gap", "incomplete-item", [], [], evidence);
            else if (allVideo.SelectMany(lane => lane.Items).Any(other =>
                other.Id != item.Id && (other.Source is not null || other.AssetId is not null) &&
                other.Start < end && other.End > start))
                Add("gap", "overlapping-video", [], [], evidence);
            else if (entry.VideoFinish?.Settings.Transition is not null ||
                entry.Video?.Fade is { InFrames: > 0 } or { OutFrames: > 0 } ||
                HasLegacyVideoFade(plan, plan.Edits.GetValueOrDefault(segment.EditRevisionId ?? Guid.Empty)))
                Add("gap", "transition-or-fade", [], [], evidence);
            else
            {
                var folder = Path.Combine(work, $"source-{index:00}");
                Directory.CreateDirectory(folder);
                var itemSpec = spec with { StartFrame = start, EndFrame = end, TrackId = track.Id, ItemId = item.Id };
                var follow = spec.FollowPerson == true;
                // With both, the region says who to follow, as they are in the first frame, instead of holding a still detail.
                var still = spec.ReframeRegion is not null && !follow;
                var bursts = follow ? SequenceReframing.Bursts(end - start, SequenceReframing.FollowStep) : SequenceReframing.Bursts(end - start);
                var anchors = bursts.Select(Middle).ToArray();
                var positions = bursts.SelectMany(burst => burst).Concat(evidence.Select(frame => frame - start))
                    .Distinct().Order().ToArray();
                var (width, height, cuts) = await ScanSourceAsync(plan, itemSpec, positions, sourcePath, folder, ct);
                ReframeSample[] samples = [];
                var status = "gap";
                string? reason;
                SetVideoFinish? operation = null;
                FollowReview[]? review = null;
                if (cuts.Length > 0)
                {
                    reason = "internal-cut";
                    evidence = evidence.Concat([cuts[0] - 1, cuts[0]]).Distinct().Order().ToArray();
                }
                else if (!detector.Available) reason = "detector-unavailable";
                else if (Math.Min(width, height) < 24) reason = "unsupported-aspect";
                else
                {
                    if (still) samples = anchors.Select(frame => new ReframeSample(start + frame, spec.ReframeRegion, null, null)).ToArray();
                    else samples = await DetectAsync(detector, start, bursts, positions, folder, spec.ReframeRegion, ct);
                    var edit = plan.Edits.GetValueOrDefault(segment.EditRevisionId ?? Guid.Empty);
                    var cut = SequenceService.SegmentFraming(edit, document);
                    if (framing is not null)
                    {
                        var stream = document.Source.Streams.Single(one => one.Index == item.Source!.StreamIndex);
                        measured.Add((findings.Count, new(segment.Id, entry.VideoFinish, cut,
                            start, end - start, item.Source!, (double)stream.TimeBase.Denominator / stream.TimeBase.Numerator / SequenceRenderPlan.Fps, samples),
                            positions, folder, width, height));
                        Add("gap", null, cuts, samples, evidence);
                        await progress(15 + 45 * (index + 1) / selected.Length);
                        continue;
                    }
                    if (follow && SequenceReframing.Follow(segment.Id, entry.VideoFinish, cut, samples, start, end - start, width, height) is { } path)
                        (status, reason, operation, review) = ("proposal", null, path.Operation, path.Review);
                    else (status, reason, operation) = SequenceReframing.Suggest(segment.Id, entry.VideoFinish?.Settings, cut, samples,
                        width, height, still);
                    evidence = Evidence(evidence, samples, review, still);
                }
                Add(status, reason, cuts, samples, evidence, operation, review);
                await SaveSourceEvidenceAsync(evidence, positions, start, folder, publish, sourceFiles, ct);
            }
            await progress(15 + 45 * (index + 1) / selected.Length);

            void Add(string status, string? reason, long[] cuts, ReframeSample[] samples, long[] frames,
                SetVideoFinish? operation = null, FollowReview[]? review = null) =>
                findings.Add(new(segment.Id, item.Id, track.Id, segment.Label, start, end, status, reason, cuts, samples, frames, operation, review));
        }

        if (framing is not null && measured.Count > 0) await FrameAsync();
        return (findings, candidates.Length - selected.Length, Math.Max(0, gaps.Length - SequenceReframing.MaxItems));

        // The shots are framed together, because the camera goes on through a cut that the original does not have.
        async Task FrameAsync()
        {
            var manual = spec.ReframeRegion is not null && spec.FollowPerson != true;
            // The shape on the screen: the stored size is another one when the pixels are not square (SequenceOriginal).
            var (width, height) = document.Original is { } shown ? (shown.Width, shown.Height)
                : await SourceSizeAsync(sourcePath, measured[0].Width, measured[0].Height, ct);
            var results = SequenceReframing.Frame(measured.Select(item => item.Shot).ToArray(), width, height, framing, manual);
            for (var index = 0; index < results.Length; index++)
            {
                var (status, reason, message, operation, review) = results[index];
                var (place, shot, positions, folder, _, _) = measured[index];
                var window = operation?.Settings?.Framing;
                if (window is not null) review = [.. review!, .. NeighbourJumps(shot, window, width, height)];
                var evidence = Evidence(findings[place].EvidenceFrames, shot.Samples, status == "gap" ? null : review ?? [], manual);
                double? enlargement = window is null ? null : Math.Round(plan.Height / SequenceFraming.Window(window, 0, width, height).Height, 2);
                findings[place] = findings[place] with { Status = status, Reason = reason, Message = message, Operation = operation, Review = review,
                    EvidenceFrames = evidence, Enlargement = enlargement };
                await SaveSourceEvidenceAsync(evidence, positions, shot.Start, folder, publish, sourceFiles, ct);
            }
        }

        // A neighbour that is not in this analysis keeps the window it has, and the cut to it may jump.
        IEnumerable<FollowReview> NeighbourJumps(ReframeShot shot, SourceFraming window, int width, int height)
        {
            var offset = shot.Finish?.Offset ?? 0;
            foreach (var other in allVideo.SelectMany(lane => lane.Items).Where(item => item.Source is not null &&
                measured.All(one => one.Shot.SegmentId != item.SegmentId) && (item.End == shot.Start || item.Start == shot.Start + shot.Length)))
            {
                if (entries[other.SegmentId].VideoFinish is not { Settings.Framing: { } framed } finish) continue;
                var piece = new ReframeShot(other.SegmentId, finish, finish.Settings, other.Start, other.End - other.Start, other.Source!, shot.FrameTicks, []);
                var before = other.End == shot.Start;
                if (SequenceReframing.Seam(before ? piece : shot, before ? shot : piece) != PersonSeam.Same) continue;
                var at = before ? shot.Start : shot.Start + shot.Length - 1;
                if (SequenceHorizontalPerson.Jumps(window, at - shot.Start + offset, framed, (before ? piece.Length - 1 : 0) + finish.Offset, width, height))
                    yield return new(at, at + 1, SequenceHorizontalPerson.SeamJump);
            }
        }
    }

    internal async Task<SequenceReframeReport> ReframeAsync(SequenceRenderPlan plan, SequenceAssembly assembly,
        SequenceReviewSpec spec, ReframeDetector detector, Guid revisionId, string signature, string sourcePath,
        string work, string publish, Func<int, Task> progress, CancellationToken ct, PersonFramingOptions? framing = null)
    {
        var document = plan.Document;
        var fullWindow = spec with { TrackId = null, ItemId = null };
        var sourceFiles = new Dictionary<long, SequenceReviewArtifact>();
        var (findings, omittedItems, omittedGaps) = await MeasureAsync(plan, assembly, spec, detector, sourcePath, work, publish, sourceFiles, progress, framing, ct);

        var operations = findings.Select(item => item.Operation).OfType<AssemblyOperation>().ToArray();
        SequenceRenderPlan? proposed = null;
        var textPreserved = true;
        if (operations.Length != 0)
        {
            var media = document.Source.Streams.Any(stream => stream.Kind == "audio");
            var applied = SequenceAssembler.Apply(assembly, operations, media, new Dictionary<int, AssemblySegment>(),
                new Dictionary<int, AssemblyTranscript>(), ct);
            proposed = plan with { Document = SequenceAssembler.Project(document, document.Name, applied) };
            textPreserved = plan.Captions(fullWindow) == proposed.Captions(fullWindow);
            // A historical projection may round a media or cue boundary differently when
            // promoted to assembly. Do not lead the user to apply that unrelated change.
            if (!textPreserved || !SameProjection(document, proposed.Document) ||
                plan.Edits.Values.Any(edit => HasLegacyVideoFade(plan, edit)))
            {
                proposed = null;
                findings = findings.Select(item => item.Operation is null ? item :
                    item with { Status = "gap", Reason = "historical-projection", Operation = null, Review = null, Enlargement = null }).ToList();
            }
        }

        var ordered = findings.OrderBy(item => item.StartFrame).ThenBy(item => item.EndFrame).ToArray();
        var frames = ordered.SelectMany(item => item.EvidenceFrames).Distinct().Order().ToArray();
        var current = await RenderReframeEvidenceAsync(plan, fullWindow, frames, "current", sourcePath, work, publish, ct);
        await progress(75);
        var after = proposed is null ? [] : await RenderReframeEvidenceAsync(proposed, fullWindow,
            ordered.Where(item => item.Operation is not null).SelectMany(item => item.EvidenceFrames).Distinct().Order().ToArray(),
            "proposed", sourcePath, work, publish, ct);
        await progress(90);
        var artifacts = frames.Select(frame => new ReframeEvidence(frame, sourceFiles.GetValueOrDefault(frame),
            current[frame], after.GetValueOrDefault(frame))).ToArray();
        return new(SequenceReframing.Schema, 1, revisionId, signature, document.Source.Sha256, spec.StartFrame, spec.EndFrame,
            spec.ReframeRegion is null ? "single-subject-numpy-v1" : "explicit-source-region-v1", SequenceReframing.MinConfidence,
            omittedItems, omittedGaps, textPreserved, ordered, artifacts,
            SequenceHorizontalPerson.Require(document.Format, reframing: true, spec.FollowPerson == true, framing));
    }

    /// <summary>The frames worth looking at: the ends, the widest swing, the first failure and, on a path, the middle of each marked stretch.</summary>
    /// <param name="review">Null when there is no path.</param>
    private static long[] Evidence(long[] ends, IReadOnlyList<ReframeSample> samples, FollowReview[]? review, bool still)
    {
        var firstGap = samples.FirstOrDefault(sample => sample.Gap is not null || !still && sample.Confidence < SequenceReframing.MinConfidence);
        var seen = samples.Where(sample => sample.Region is not null).ToArray();
        if (review is not null && seen.Length > 0)
            return ends.Append(seen.MinBy(s => s.Region!.X)!.Frame).Append(seen.MaxBy(s => s.Region!.Right)!.Frame)
                .Concat(review.Take(SequenceReframing.MaxItems).Select(mark => samples.MinBy(sample =>
                    Math.Abs(sample.Frame - (mark.StartFrame + mark.EndFrame) / 2))!.Frame)).Distinct().Order().ToArray();
        if (firstGap is not null) return ends.Append(firstGap.Frame).Distinct().Order().ToArray();
        return samples.Count == 0 ? ends : new[] { ends[0], seen.MinBy(s => s.Region!.X)!.Frame, seen.MaxBy(s => s.Region!.Right)!.Frame, ends[^1] }
            .Distinct().Order().ToArray();
    }

    /// <summary>The original in real pixels, with the orientation of the sample, which the decoder already turned.</summary>
    private async Task<(int Width, int Height)> SourceSizeAsync(string sourcePath, int sampleWidth, int sampleHeight, CancellationToken ct)
    {
        var streams = await ProbeAsync(Path.GetDirectoryName(sourcePath)!, Path.GetFileName(sourcePath), ct);
        // The sample is up to 240 pixels wide and even, so its shape is only close. A cover inside the file has another one.
        var size = streams.Where(stream => stream is { Kind: "video", Width: > 0, Height: > 0 }).Select(stream => (Width: stream.Width!.Value, Height: stream.Height!.Value))
            .Select(size => size.Width >= size.Height == sampleWidth >= sampleHeight ? size : (Width: size.Height, Height: size.Width))
            .FirstOrDefault(size => Math.Abs((double)size.Width / size.Height * sampleHeight / sampleWidth - 1) < .05);
        return size.Width > 0 ? size : throw new InvalidDataException("O tamanho informado pelo original não combina com a imagem decodificada.");
    }

    private static bool HasLegacyVideoFade(SequenceRenderPlan plan, EditDocument? edit) =>
        // The v1 renderer borrows audio fades for video. The hydrated assembly seeds
        // audio only, so even a fade outside the analyzed item could change on promotion.
        plan.Document.BaseVersion == SequenceProjection.Version && edit?.Audio is { FadeInSeconds: > 0 } or { FadeOutSeconds: > 0 };

    private static bool SameProjection(SequenceDocument before, SequenceDocument after) =>
        before.DurationFrames == after.DurationFrames &&
        before.Segments.OrderBy(s => s.Id).SequenceEqual(after.Segments.OrderBy(s => s.Id)) &&
        Items(before).SequenceEqual(Items(after));

    private static IEnumerable<(string TrackId, SequenceItem Item)> Items(SequenceDocument doc) =>
        doc.Tracks.SelectMany(track => track.Items.Select(item => (track.Id, item)))
            .OrderBy(entry => entry.Id, StringComparer.Ordinal).ThenBy(entry => entry.item.Id, StringComparer.Ordinal);

    private async Task<(int Width, int Height, long[] Cuts)> ScanSourceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec,
        long[] positions, string sourcePath, string work, CancellationToken ct)
    {
        var (args, graph) = plan.Compile(sourcePath, spec, "", video: true, audio: false, measure: false,
            image: false, wave: false, outputArguments: ["-map", "[scores]", "-fps_mode", "passthrough", "-f", "null", "-",
                "-map", "[scan]", "-fps_mode", "passthrough", "-c:v", "ppm", "-threads:v", "1", "-start_number", "0", "scan-%03d.ppm"],
            sourceVideo: true);
        const string proxy = "scale=240:240:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=area";
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph +
            $";\n[video]{proxy},split=2[sceneinput][sampleinput];\n" +
            "[sceneinput]select='gte(scene,0)',metadata=print:file=scenes.txt[scores];\n" +
            $"[sampleinput]select='{Select(positions)}',format=rgb24[scan]", ct);
        await runner.RunAsync("ffmpeg", args, ct, work, TimeSpan.FromMinutes(2));
        if (Directory.EnumerateFiles(work, "scan-*.ppm").Count() != positions.Length)
            throw new InvalidDataException("A amostragem de origem não cobre os quadros solicitados.");
        var log = Path.Combine(work, "scenes.txt");
        var count = spec.EndFrame - spec.StartFrame;
        if (new FileInfo(log).Length > count * 256) throw new InvalidDataException("Medição de cenas excedeu o limite.");
        var cuts = SequencePerception.ReadSceneScores(await File.ReadAllLinesAsync(log, ct), count)
            .Where(observation => observation.Frame > 0 && observation.Score >= CutScore)
            .Select(observation => spec.StartFrame + observation.Frame).ToArray();
        var probe = await ProbeAsync(work, "scan-000.ppm", ct);
        if (probe is not [{ Kind: "video", Codec: "ppm", Width: >= 2 and <= 240, Height: >= 2 and <= 240 } stream])
            throw new InvalidDataException("Dimensões inválidas da amostra de origem.");
        return (stream.Width!.Value, stream.Height!.Value, cuts);
    }

    private async Task<ReframeSample[]> DetectAsync(ReframeDetector detector, long start, long[][] bursts,
        long[] positions, string work, SequenceReframeRegion? person, CancellationToken ct, long from = 0, string? before = null)
    {
        const string input = "bursts.json";
        await File.WriteAllTextAsync(Path.Combine(work, input),
            SequenceReviewJson.Write(bursts.Select(burst => burst.Select(frame => Array.BinarySearch(positions, frame)))), ct);
        string[] target = person is null ? [] : ["--follow", .. new[] { person.X, person.Y, person.Width, person.Height }
            .Select(value => value.ToString("R", CultureInfo.InvariantCulture)), .. before is null
                ? new[] { "--from", Array.BinarySearch(positions, from).ToString(CultureInfo.InvariantCulture) } : ["--before", before]];
        // Searching the whole picture for someone who left costs about a third of a second per frame of the scan.
        var result = await runner.RunAsync(detector.Python, ["-B", Path.Combine(detector.Directory, "worker", "reframing", "detect.py"), input, .. target],
            ct, work, TimeSpan.FromMinutes(person is null ? 2 : 5));
        if (result.StandardOutput.Length > bursts.Length * 512)
            throw new InvalidDataException("O detector excedeu o tamanho previsto.");
        var detected = JsonSerializer.Deserialize<Detection[]>(result.StandardOutput, SequenceReviewRequest.RequestJson);
        if (detected is null || detected.Length != bursts.Length || detected.Any(sample => sample is null ||
            sample.Region is { IsValid: false } || sample.Confidence is < 0 or > 1 ||
            sample.Region is not null && sample.Confidence is null || sample.Gap is not
                (null or "short-shot" or "no-face" or "multiple-candidates" or "source-edge" or "discontinuous-subject" or "subject-lost") ||
            sample.Region is null && sample.Gap is null))
            throw new InvalidDataException("O detector devolveu observações inválidas.");
        return detected.Select((sample, index) => new ReframeSample(start + Middle(bursts[index]), sample.Region,
            sample.Confidence, sample.Gap)).ToArray();
    }

    private async Task SaveSourceEvidenceAsync(long[] frames, long[] positions, long start, string work, string publish,
        Dictionary<long, SequenceReviewArtifact> source, CancellationToken ct)
    {
        var selected = frames.Select(frame => (frame, Index: Array.BinarySearch(positions, frame - start)))
            .Where(entry => entry.Index >= 0).ToArray();
        var args = new List<string>();
        foreach (var entry in selected) args.AddRange(["-i", $"scan-{entry.Index:000}.ppm"]);
        for (var index = 0; index < selected.Length; index++)
            args.AddRange(["-map", $"{index}:v", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1",
                ReframeName(selected[index].frame, "source")]);
        if (args.Count == 0) return;
        await RunAsync(args, work, ct);
        foreach (var entry in selected)
            source.Add(entry.frame, await SealImageAsync(work, publish, ReframeName(entry.frame, "source"), ct));
    }

    private async Task<Dictionary<long, SequenceReviewArtifact>> RenderReframeEvidenceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec,
        long[] frames, string side, string sourcePath, string work, string publish, CancellationToken ct)
    {
        if (frames.Length == 0) return [];
        var outputs = new[] { "-map", "[stills]", "-fps_mode", "passthrough", "-c:v", "png", "-threads:v", "1", side + "-%03d.png" };
        var grades = new List<GradeFile>();
        var (args, graph) = plan.Compile(sourcePath, spec, "", video: true, audio: false, measure: false, image: false,
            wave: false, outputArguments: outputs, grades: grades);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph +
            $";\n[video]select='{Select(frames.Select(frame => frame - spec.StartFrame))}',scale={plan.Width / 4}:{plan.Height / 4}:flags=area[stills]", ct);
        await plan.WriteTextAsync(spec, work, ct);
        await RunGradedAsync(plan, grades, args, work, TimeSpan.FromMinutes(4), ct);
        if (Directory.EnumerateFiles(work, side + "-*.png").Count() != frames.Length)
            throw new InvalidDataException("A composição não cobriu os quadros de evidência.");
        var artifacts = new Dictionary<long, SequenceReviewArtifact>();
        for (var index = 0; index < frames.Length; index++)
        {
            var name = ReframeName(frames[index], side);
            File.Move(Path.Combine(work, $"{side}-{index + 1:000}.png"), Path.Combine(work, name));
            artifacts.Add(frames[index], await SealImageAsync(work, publish, name, ct));
        }
        return artifacts;
    }

    private async Task<SequenceReviewArtifact> SealImageAsync(string work, string publish, string name, CancellationToken ct)
    {
        await ProbeImageAsync(work, name, ct);
        var path = Path.Combine(work, name);
        var artifact = await SequenceReviewService.DescribeArtifactAsync(path, name, "image/png", ct);
        File.Move(path, Path.Combine(publish, name));
        return artifact;
    }

    internal static string ReframeName(long frame, string side) => FormattableString.Invariant($"reframe-{side}-{frame}.png");
    private static long Middle(long[] burst) => burst[burst.Length / 2];
    private static string Select(IEnumerable<long> frames) => Select(frames.ToArray().AsSpan());

    private static string Select(ReadOnlySpan<long> frames)
    {
        if (frames.Length == 1) return FormattableString.Invariant($"eq(n,{frames[0]})");
        // FFmpeg bounds expression depth. A left-associated sum of the burst indices
        // can exceed that depth on a valid 900-frame window.
        var middle = frames.Length / 2;
        return $"({Select(frames[..middle])}+{Select(frames[middle..])})";
    }

    /// <summary>Frames between two looks at a face that is followed.</summary>
    private const int FollowEvery = 3;

    /// <summary>Follows the only face of a segment, or the one that a region marks in its first frame, and turns what was seen into keys.</summary>
    internal async Task<SequenceMaskFollowReport> FollowFaceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, ReframeDetector detector, string source, string work, Func<double, Task> progress, CancellationToken ct)
    {
        var item = plan.Tracks(spec.TrackId, spec.ItemId).SelectMany(track => track.Items).Single();
        var segment = plan.Document.Segments.Single(one => one.Id == item.SegmentId);
        var samples = new List<ReframeSample>();
        var cuts = new List<long>();
        if (!detector.Available) return Report(null, "detector-unavailable", "O detector de rosto não está disponível neste computador.");
        var place = spec.ReframeRegion;
        // The picture where the face was last seen. It may be away when the next stretch begins, and the tracker would take the wall in its place for it.
        string? before = null;
        // A stretch begins on the last frame of the one before: a cut is seen between two frames, and it may fall right there.
        for (long start = spec.StartFrame, end = 0; end < spec.EndFrame; start = end - 1)
        {
            end = Math.Min(spec.EndFrame, start + SequenceReviewRequest.MaxPreviewFrames);
            var folder = Directory.CreateDirectory(Path.Combine(work, $"rosto-{start}")).FullName;
            var length = end - start;
            // A camera may miss a nod; a window that does leaves the face outside. So the person is looked at every few frames, the first and the last included.
            var positions = Enumerable.Range(0, (int)((length - 1) / FollowEvery) + 1).Select(index => (long)index * FollowEvery).Append(length - 1).Distinct().ToArray();
            var (width, height, found) = await ScanSourceAsync(plan, spec with { StartFrame = start, EndFrame = end }, positions, source, folder, ct);
            cuts.AddRange(found);
            if (Math.Min(width, height) < 24) return Report(null, "unsupported-aspect", "A imagem é estreita demais para procurar um rosto.");
            var from = 0L;
            if (place is null)
            {
                // The detector only says where a face is, in the burst that shows it best. Following it is the work of the tracker, as with a face someone marked.
                var bursts = SequenceReframing.Bursts(length, FollowEvery * 3).Select(burst => burst.Select(frame => positions.MinBy(position => Math.Abs(position - frame))).ToArray()).ToArray();
                var faces = await DetectAsync(detector, start, bursts, positions, folder, null, ct);
                var best = faces.Where(sample => SequenceReframing.Sees(sample)).MaxBy(sample => sample.Confidence);
                (place, from) = (best?.Region, (best?.Frame ?? start) - start);
                if (best is null) samples.AddRange(faces);
            }
            if (place is not null)
            {
                var seen = await DetectAsync(detector, start, [.. positions.Select(position => new[] { position })], positions, folder, place, ct, from, before);
                samples.AddRange(seen.Where(sample => samples.Count == 0 || sample.Frame > samples[^1].Frame));
                // The end of one stretch is the beginning of the next: the face goes on from where it was last seen.
                if (seen.LastOrDefault(sample => sample.Region is not null) is { } last)
                {
                    place = last.Region;
                    before = Path.Combine(work, "rosto-visto.ppm");
                    File.Copy(Path.Combine(folder, $"scan-{Array.BinarySearch(positions, last.Frame - start):000}.ppm"), before, overwrite: true);
                }
            }
            Directory.Delete(folder, recursive: true);
            await progress((double)(end - spec.StartFrame) / (spec.EndFrame - spec.StartFrame));
        }
        if (cuts.Count > 0) return Report(null, "internal-cut", "A gravação muda de cena dentro do trecho. Divida o trecho nesse quadro e siga o rosto em cada parte.");
        var offset = plan.Document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segment.Id)?.VideoFinish?.Offset ?? 0;
        var part = MaskFollow.Plan("rosto", SequenceReframing.Observations(samples, spec.StartFrame, manual: false), spec.EndFrame - spec.StartFrame, offset + spec.StartFrame - segment.StartFrame);
        if (part is not null) return Report(part, null, null);
        if (samples.Count(sample => SequenceReframing.Sees(sample)) * 3 >= samples.Count) return Report(null, "too-many-losses", "O rosto some e volta vezes demais para uma janela só. Divida o trecho e siga o rosto em cada parte.");
        return samples.Count(sample => sample.Gap == "multiple-candidates") * 2 > samples.Count
            ? Report(null, "more-than-one", "Há mais de um rosto. Marque o rosto a seguir no primeiro quadro.")
            : Report(null, "no-face", "O rosto aparece em menos de um terço do trecho. Desenhe a janela à mão, ou marque o rosto no primeiro quadro.");

        SequenceMaskFollowReport Report(GradeMaskPart? part, string? reason, string? message) => new(SequenceMaskReview.FollowSchema, 1, segment.Id, item.Id, spec.StartFrame, spec.EndFrame,
            samples.Count, samples.Count(sample => SequenceReframing.Sees(sample)), part, reason, message, cuts);
    }
}
