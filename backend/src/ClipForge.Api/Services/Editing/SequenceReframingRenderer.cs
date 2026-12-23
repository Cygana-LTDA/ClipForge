using System.ComponentModel;
using System.Globalization;
using System.Text.Json;
using System.Security.Cryptography;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

internal sealed record ReframeDetector(string Python, string Directory, string Identity, bool Available);

public sealed partial class SequenceReviewRenderer
{
    internal const string ReframingRecipe = Recipe + "/reframing-v1.1";
    /// <summary>Every script the detector loads. Their hashes are part of the review cache identity.</summary>
    internal static readonly string[] DetectorFiles = ["detect.py", "face.py", "adlib.py", "capstyle.py"];
    private const double CutScore = .30;
    private sealed record Candidate(SequenceTrack Track, SequenceItem Item, SequenceSegment Segment);
    private sealed record Detection(SequenceReframeRegion? Region, double? Confidence, string? Gap);

    internal async Task<ReframeDetector> ReframeDetectorAsync(bool manual, CancellationToken ct)
    {
        var directory = Path.Combine(AppContext.BaseDirectory, "reframing");
        if (manual) return new("", directory, "explicit-source-region-v1", true);
        var configured = configuration?["Worker:PythonExecutable"] ?? "python";
        var python = Path.IsPathFullyQualified(configured) || configured == "python" ? configured :
            Path.GetFullPath(configured, Path.GetFullPath(Path.Combine(environment?.ContentRootPath ?? ".", "../../..")));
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

    internal async Task<SequenceReframeReport> ReframeAsync(SequenceRenderPlan plan, SequenceAssembly assembly,
        SequenceReviewSpec spec, ReframeDetector detector, Guid revisionId, string signature, string sourcePath,
        string work, string publish, Func<int, Task> progress, CancellationToken ct)
    {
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
        var sourceFiles = new Dictionary<long, SequenceReviewArtifact>();
        var fullWindow = spec with { TrackId = null, ItemId = null };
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
                    var cut = SequenceService.CutFraming(edit?.Layout ?? new(), edit?.Appearance);
                    if (follow && SequenceReframing.Follow(segment.Id, entry.VideoFinish, cut, samples, start, end - start, width, height) is { } path)
                        (status, reason, operation, review) = ("proposal", null, path.Operation, path.Review);
                    else (status, reason, operation) = SequenceReframing.Suggest(segment.Id, entry.VideoFinish?.Settings, cut, samples,
                        width, height, still);
                    var firstGap = samples.FirstOrDefault(sample => sample.Gap is not null ||
                        !still && sample.Confidence < SequenceReframing.MinConfidence);
                    if (review is not null)
                    {
                        // The widest swing of the path and one sampled frame of each marked stretch.
                        var seen = samples.Where(sample => sample.Region is not null).ToArray();
                        evidence = evidence.Append(seen.MinBy(s => s.Region!.X)!.Frame).Append(seen.MaxBy(s => s.Region!.Right)!.Frame)
                            .Concat(review.Take(SequenceReframing.MaxItems).Select(mark => samples.MinBy(sample =>
                                Math.Abs(sample.Frame - (mark.StartFrame + mark.EndFrame) / 2))!.Frame)).Distinct().Order().ToArray();
                    }
                    else if (firstGap is not null) evidence = evidence.Append(firstGap.Frame).Distinct().Order().ToArray();
                    else if (samples.Length > 0)
                    {
                        var left = samples.MinBy(s => s.Region!.X)!.Frame;
                        var right = samples.MaxBy(s => s.Region!.Right)!.Frame;
                        evidence = new[] { start, left, right, end - 1 }.Distinct().Order().ToArray();
                    }
                }
                Add(status, reason, cuts, samples, evidence, operation, review);
                await SaveSourceEvidenceAsync(evidence, positions, start, folder, publish, sourceFiles, ct);
            }
            await progress(15 + 45 * (index + 1) / selected.Length);

            void Add(string status, string? reason, long[] cuts, ReframeSample[] samples, long[] frames,
                SetVideoFinish? operation = null, FollowReview[]? review = null) =>
                findings.Add(new(segment.Id, item.Id, track.Id, segment.Label, start, end, status, reason, cuts, samples, frames, operation, review));
        }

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
                    item with { Status = "gap", Reason = "historical-projection", Operation = null, Review = null }).ToList();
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
            candidates.Length - selected.Length, Math.Max(0, gaps.Length - SequenceReframing.MaxItems), textPreserved, ordered, artifacts);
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
        long[] positions, string work, SequenceReframeRegion? person, CancellationToken ct)
    {
        const string input = "bursts.json";
        await File.WriteAllTextAsync(Path.Combine(work, input),
            SequenceReviewJson.Write(bursts.Select(burst => burst.Select(frame => Array.BinarySearch(positions, frame)))), ct);
        string[] target = person is null ? [] : ["--follow", .. new[] { person.X, person.Y, person.Width, person.Height }
            .Select(value => value.ToString("R", CultureInfo.InvariantCulture))];
        // Searching the whole picture for someone who left costs about a third of a second per frame of the scan.
        var result = await runner.RunAsync(detector.Python, ["-B", Path.Combine(detector.Directory, "detect.py"), input, .. target],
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
        var (args, graph) = plan.Compile(sourcePath, spec, "", video: true, audio: false, measure: false, image: false,
            wave: false, outputArguments: outputs);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), graph +
            $";\n[video]select='{Select(frames.Select(frame => frame - spec.StartFrame))}',scale=270:480:flags=area[stills]", ct);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ass"), plan.Captions(spec), ct);
        await runner.RunAsync("ffmpeg", args, ct, work, TimeSpan.FromMinutes(4));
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
}
