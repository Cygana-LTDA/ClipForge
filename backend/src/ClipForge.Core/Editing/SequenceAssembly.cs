using System.Diagnostics.CodeAnalysis;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ClipForge.Core.Color;

namespace ClipForge.Core.Editing;

public sealed record AssemblyTrack(string Id, string Kind, string Name,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] TrackMix? Mix = null);
public sealed record AssemblyFade(long InFrames, long OutFrames);
public sealed record AssemblyRoute(string TrackId, AssemblyFade? Fade = null);
public sealed record TimedFinish<T>(T Settings, long Offset = 0);
public sealed record AssemblySegment(SequenceSegmentInput Input, long StartFrame, AssemblyRoute? Video,
    AssemblyRoute? Audio, bool CaptionsEnabled, WordRange? WordSelection = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] TimedFinish<VideoFinish>? VideoFinish = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] TimedFinish<AudioFinish>? AudioFinish = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] TimedFinish<TextFinish>? TextFinish = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? FastFade = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SegmentRest? Rest = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<SegmentSeam>? Seams = null)
{
    [JsonIgnore] public long Length => SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, Input.EndSeconds - Input.StartSeconds);
    [JsonIgnore] public long EndFrame => StartFrame + Length;
}

/// <summary>The editable decisions behind the v2 and v3 projections. Media and saved cut revisions are pinned by reference.</summary>
/// <remarks><see cref="Broll"/> and <see cref="Graphics"/> travel with the assembly while operations run but are stored in
/// the document's own <c>broll</c> and <c>graphics</c> objects, never inside <c>assembly</c>. So do <see cref="Format"/>, which says
/// on which screen the operations are checked, and <see cref="Original"/>, the shape of the picture on it.</remarks>
/// <param name="FastFade">How the segments without a choice of their own fade: see <see cref="SetFastFade"/>.</param>
/// <param name="Grade">The colour of the whole sequence: see <see cref="SetSequenceGrade"/>.</param>
public sealed record SequenceAssembly(long DurationFrames, IReadOnlyList<AssemblyTrack> Tracks, IReadOnlyList<AssemblySegment> Segments,
    [property: JsonIgnore] IReadOnlyList<SequenceBrollPlacement>? Broll = null,
    [property: JsonIgnore] IReadOnlyList<SequenceGraphicsItem>? Graphics = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<TimedTitle>? Titles = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] SequenceLoudness? Loudness = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MusicBed? Music = null,
    [property: JsonIgnore] string? Format = null,
    [property: JsonIgnore] SequenceOriginal? Original = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? FastFade = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] GradeDocument? Grade = null)
{
    /// <summary>The segment wins over the project; without either, the way that never changed a pixel.</summary>
    public bool FadesFast(AssemblySegment segment) => segment.FastFade ?? FastFade ?? false;
}
public sealed record WordRange([property: JsonRequired] Guid TranscriptRevisionId,
    [property: JsonRequired] string ContentHash, [property: JsonRequired] int StartWordIndex,
    [property: JsonRequired] int EndWordIndex);
public sealed record AssemblyWord(int Index, decimal StartSeconds, decimal EndSeconds, string Text);
public sealed record AssemblyTranscript(Guid RevisionId, string ContentHash, IReadOnlyList<AssemblyWord> Words);

[JsonPolymorphic(TypeDiscriminatorPropertyName = "op")]
[JsonDerivedType(typeof(SplitSegment), "split")]
[JsonDerivedType(typeof(TrimSegment), "trim")]
[JsonDerivedType(typeof(ExtendSegment), "extend")]
[JsonDerivedType(typeof(MoveSegment), "move")]
[JsonDerivedType(typeof(InsertSegment), "insert")]
[JsonDerivedType(typeof(DeleteSegment), "delete")]
[JsonDerivedType(typeof(AddTrack), "add-track")]
[JsonDerivedType(typeof(RouteSegment), "route")]
[JsonDerivedType(typeof(SetFade), "fade")]
[JsonDerivedType(typeof(SetCaptions), "captions")]
[JsonDerivedType(typeof(PutCaption), "put-caption")]
[JsonDerivedType(typeof(LayoutCaption), "layout-caption")]
[JsonDerivedType(typeof(DeleteCaption), "delete-caption")]
[JsonDerivedType(typeof(WordCaptions), "word-captions")]
[JsonDerivedType(typeof(SetVideoFinish), "finish-video")]
[JsonDerivedType(typeof(ZoomSegment), "zoom")]
[JsonDerivedType(typeof(SetAudioFinish), "finish-audio")]
[JsonDerivedType(typeof(SetTextFinish), "finish-text")]
[JsonDerivedType(typeof(SetTrackMix), "mix-track")]
[JsonDerivedType(typeof(PutBroll), "put-broll")]
[JsonDerivedType(typeof(DeleteBroll), "delete-broll")]
[JsonDerivedType(typeof(PutGraphics), "put-graphics")]
[JsonDerivedType(typeof(DeleteGraphics), "delete-graphics")]
[JsonDerivedType(typeof(PutTitle), "put-title")]
[JsonDerivedType(typeof(DeleteTitle), "delete-title")]
[JsonDerivedType(typeof(PutMusic), "put-music")]
[JsonDerivedType(typeof(DeleteMusic), "delete-music")]
[JsonDerivedType(typeof(SetFastFade), "fast-fade")]
[JsonDerivedType(typeof(SetSequenceGrade), "grade-sequence")]
[JsonDerivedType(typeof(UndoAssembly), "undo")]
[JsonDerivedType(typeof(RedoAssembly), "redo")]
public abstract record AssemblyOperation;

public sealed record SplitSegment(Guid SegmentId, Guid NewSegmentId, long AtFrame) : AssemblyOperation;
public sealed record TrimSegment(Guid SegmentId, long? FromFrame, long? ToFrame, WordRange? Words, string Gap) : AssemblyOperation;
public sealed record MoveSegment(Guid SegmentId, [property: JsonRequired] long AtFrame) : AssemblyOperation;
public sealed record InsertSegment(Guid NewSegmentId, [property: JsonRequired] Guid? EditRevisionId,
    [property: JsonRequired] long AtFrame, string Placement, WordRange? Words = null) : AssemblyOperation;
public sealed record DeleteSegment(Guid SegmentId, string Gap) : AssemblyOperation;
public sealed record AddTrack(string TrackId, string Kind, string Name) : AssemblyOperation;
public sealed record RouteSegment(Guid SegmentId, string Kind, [property: JsonRequired] string? TrackId) : AssemblyOperation;
public sealed record SetFade(Guid SegmentId, string Kind, [property: JsonRequired] long InFrames,
    [property: JsonRequired] long OutFrames) : AssemblyOperation;
public sealed record SetCaptions(Guid SegmentId, [property: JsonRequired] bool Enabled) : AssemblyOperation;
public sealed record PutCaption(Guid SegmentId, string CueId, long? FromFrame, long? ToFrame,
    string Text) : AssemblyOperation;
public sealed record LayoutCaption(Guid SegmentId, string CueId, string? Text, CaptionPosition? Position,
    bool ClearPosition = false) : AssemblyOperation;
public sealed record DeleteCaption(Guid SegmentId, string CueId) : AssemblyOperation;
public sealed record SetVideoFinish(Guid SegmentId, [property: JsonRequired] VideoFinish? Settings,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool PreserveClock = false) : AssemblyOperation
{
    public const string FitField = "fit", BackgroundField = "background", AspectField = "framing.aspect";
    /// <summary>The fields above that the request left out. Their defaults are those of the vertical, so the horizontal has to know
    /// (<see cref="SequenceHorizontalPicture.Settle"/>). Null, as in an operation made by the program, says everything was written.</summary>
    [JsonIgnore] public IReadOnlyCollection<string>? Unsaid { get; init; }
}
public sealed record SetAudioFinish(Guid SegmentId, [property: JsonRequired] AudioFinish? Settings,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool PreserveClock = false) : AssemblyOperation;
public sealed record SetTextFinish(Guid SegmentId, [property: JsonRequired] TextFinish? Settings) : AssemblyOperation;
public sealed record SetTrackMix(string TrackId, [property: JsonRequired] TrackMix? Settings) : AssemblyOperation;
/// <summary>How the transparency of the picture is drawn (docs/index.html#transparencia-rapida): one value for the whole frame, which
/// exports faster, or pixel by pixel. An option of each project and segment, never decided here.</summary>
/// <param name="SegmentId">Null chooses for the whole project.</param>
/// <param name="Fast">Null takes the choice back.</param>
public sealed record SetFastFade([property: JsonRequired] Guid? SegmentId, [property: JsonRequired] bool? Fast) : AssemblyOperation;
/// <summary>The colour of the whole sequence (docs/index.html#cor-sequencia): over every segment of the recording, after the colour of the segment and
/// before the background, the texts and the graphics. B-roll and inserted images keep their own colour.</summary>
/// <param name="Settings">Its keys count the frames of the sequence, and stay where they are when a segment moves. Null takes the colour away.</param>
public sealed record SetSequenceGrade([property: JsonRequired] GradeDocument? Settings) : AssemblyOperation;
/// <summary>Undo and redo go through the versions already saved (<see cref="SequenceUndo"/>), so each one is alone in its request.</summary>
public sealed record UndoAssembly : AssemblyOperation;
public sealed record RedoAssembly : AssemblyOperation;

public sealed class AssemblyOperationException(int index, string message, Exception? cause = null) : Exception(message, cause)
{
    public int Index { get; } = index;
}

public static partial class SequenceAssembler
{
    public const int Version = 2;
    public const int FinishVersion = 3;
    public const string TitleTrackId = "finish:titles";
    /// <summary>Changing the order of <see cref="MaxSegments"/> segments takes up to 56 (docs/index.html#gestos-linha-do-tempo). The screen has the same number
    /// (<c>mostOperations</c>, in frontend/src/sequence/base/sequenceAssembly.ts).</summary>
    public const int MaxOperations = 64;
    public const int MaxSegments = 50;
    public const int MaxTracksPerKind = 8;
    public const int MaxCues = 500;
    public const int MaxCueText = 500;
    public const int MaxTrackName = 60;
    // Keep frames and their 48 kHz sample coordinates exactly representable in browser JSON.
    public const long MaxFrame = 9_007_199_254_740_991L / 1600;
    public static IReadOnlyList<AssemblyTrack> DefaultTracks { get; } =
        Array.AsReadOnly<AssemblyTrack>([new("video", "video", "Vídeo"), new("audio", "audio", "Áudio")]);

    /// <param name="recordingSeconds">How long the original is: how far a segment can be stretched.</param>
    /// <param name="pinned">The transcripts the segments have, by revision: where the captions beyond an edge come from.</param>
    public static SequenceAssembly Apply(SequenceAssembly original, IReadOnlyList<AssemblyOperation> commands,
        bool hasAudio, IReadOnlyDictionary<int, AssemblySegment> insertions, IReadOnlyDictionary<int, AssemblyTranscript> transcripts,
        CancellationToken ct = default, IReadOnlyDictionary<Guid, VideoFinish>? cutFraming = null,
        Action<int, AssemblySegment, ZoomFrames>? reportZoom = null,
        IReadOnlyDictionary<int, SequenceBrollAsset>? visualAssets = null,
        IReadOnlyDictionary<int, SequenceGraphicsSource>? graphicsSources = null,
        IReadOnlyDictionary<int, SequenceMusicAsset>? musicAssets = null, decimal? recordingSeconds = null,
        IReadOnlyDictionary<Guid, AssemblyTranscript>? pinned = null)
    {
        var geometry = SequenceGeometry.For(original.Format);
        var tracks = original.Tracks.ToList();
        var segments = original.Segments.ToList();
        var broll = (original.Broll ?? []).ToList();
        var graphics = (original.Graphics ?? []).ToList();
        var timedTitles = (original.Titles ?? []).ToList();
        var music = new SequenceMusicEdit(original.Music, original.DurationFrames);
        var usedIds = segments.Select(s => s.Input.Id).ToHashSet();
        var duration = original.DurationFrames;
        var fastFade = original.FastFade;
        var grade = original.Grade;
        for (var index = 0; index < commands.Count; index++)
        {
            ct.ThrowIfCancellationRequested();
            try
            {
                transcripts.TryGetValue(index, out var transcript);
                switch (commands[index])
                {
                    case SplitSegment split:
                        RequireNewId(usedIds, split.NewSegmentId);
                        var entry = Find(segments, split.SegmentId);
                        var boundary = split.AtFrame - entry.StartFrame;
                        if (split.AtFrame < 0 || split.AtFrame > MaxFrame || boundary <= 0 || boundary >= entry.Length)
                            throw Invalid("A divisão precisa estar dentro do segmento.");
                        var point = SourceAt(entry, boundary);
                        Replace(segments, Half(entry, new(entry.Input.StartSeconds, point), left: true, Source(entry)));
                        var right = Half(entry, new(point, entry.Input.EndSeconds), left: false, Source(entry));
                        segments.Add(right with { StartFrame = split.AtFrame, Input = right.Input with { Id = split.NewSegmentId } });
                        break;
                    case TrimSegment trim:
                        duration -= Trim(segments, trim, transcript, Source(Find(segments, trim.SegmentId)));
                        break;
                    case ExtendSegment extend:
                        var longer = Math.Max(Extend(segments, extend, Source(Find(segments, extend.SegmentId)), duration, geometry), segments.Max(s => s.EndFrame));
                        music.Follow(musicAssets?.GetValueOrDefault(index), duration, longer);
                        duration = longer;
                        break;
                    case MoveSegment move:
                        Replace(segments, Find(segments, move.SegmentId) with { StartFrame = move.AtFrame });
                        break;
                    case InsertSegment insert:
                        RequireNewId(usedIds, insert.NewSegmentId);
                        duration = Insert(segments, insertions[index], insert, transcript, duration, Source(insertions[index]));
                        break;
                    case DeleteSegment delete:
                        var removed = Find(segments, delete.SegmentId);
                        if (CloseGap(delete.Gap))
                        {
                            Close(segments, removed, removed.Length);
                            duration -= removed.Length;
                        }
                        segments.Remove(removed);
                        break;
                    case AddTrack add:
                        ValidateTrack(tracks, add);
                        tracks.Add(new(add.TrackId, add.Kind, add.Name));
                        break;
                    case RouteSegment route:
                        var routed = Find(segments, route.SegmentId);
                        var current = GetRoute(routed, route.Kind);
                        if (route.TrackId is not null && !tracks.Any(t => t.Id == route.TrackId && t.Kind == route.Kind))
                            throw Invalid("A faixa de destino não existe ou tem outro tipo.");
                        if (route.Kind == "audio" && route.TrackId is not null && !hasAudio)
                            throw Invalid("O original não contém uma faixa de áudio.");
                        Replace(segments, WithRoute(routed, route.Kind, route.TrackId is null ? null : new(route.TrackId, current?.Fade)));
                        break;
                    case SetFade fade:
                        SetFades(segments, fade);
                        break;
                    case SetCaptions captions:
                        Replace(segments, Find(segments, captions.SegmentId) with { CaptionsEnabled = captions.Enabled });
                        break;
                    case PutCaption cue:
                        SetCue(segments, cue);
                        KeepCaptions(segments, cue.SegmentId, Source(Find(segments, cue.SegmentId)));
                        break;
                    case LayoutCaption layout:
                        SetCaptionLayout(segments, layout, geometry);
                        KeepCaptions(segments, layout.SegmentId, Source(Find(segments, layout.SegmentId)));
                        break;
                    case DeleteCaption cue:
                        var captioned = Find(segments, cue.SegmentId);
                        if (!captioned.Input.Captions.Any(c => c.Id == cue.CueId)) throw Invalid("Cue não encontrado.");
                        Replace(segments, captioned with { Input = captioned.Input with
                            { Captions = captioned.Input.Captions.Where(c => c.Id != cue.CueId).ToArray() } });
                        KeepCaptions(segments, cue.SegmentId, Source(captioned));
                        break;
                    case WordCaptions request:
                        var spoken = Find(segments, request.SegmentId);
                        if (request.StartWordIndex.HasValue != request.EndWordIndex.HasValue)
                            throw Invalid("Informe as duas palavras do intervalo ou nenhuma, para legendar o trecho inteiro.");
                        RequirePosition(request.Position, geometry);
                        var spokenRange = new WordRange(request.TranscriptRevisionId, request.ContentHash,
                            request.StartWordIndex ?? 0, request.EndWordIndex ?? 0);
                        if (request.StartWordIndex is null) RequireTranscript(spoken, spokenRange, transcript);
                        else ResolveWords(spoken, spokenRange, transcript);
                        Replace(segments, PinTranscript(SequenceWordCaptions.Generate(spoken, request, transcript!, WideCaptions(spoken, transcript)), spokenRange));
                        KeepCaptions(segments, request.SegmentId, new(transcript, recordingSeconds), request.StartWordIndex is null ? request.MaxWords : 0);
                        break;
                    case SetVideoFinish finish:
                        var visual = Find(segments, finish.SegmentId);
                        var clock = finish.PreserveClock ? visual.VideoFinish : null;
                        if (finish.PreserveClock && (clock is null || finish.Settings is null))
                            throw Invalid("Preservar o relógio exige um acabamento de imagem existente e novos ajustes.");
                        var look = finish.Settings is { } said && SequenceHorizontal.Is(original.Format)
                            ? SequenceHorizontalPicture.Settle(said, finish.Unsaid, original.Original, clock?.Offset ?? 0, visual.Length) : finish.Settings;
                        Replace(segments, FinishVideo(visual, look, clock?.Offset ?? 0,
                            clock?.Settings, geometry));
                        break;
                    case ZoomSegment zoom:
                        var zoomed = Find(segments, zoom.SegmentId);
                        VideoFinish? inherited = null;
                        if (zoomed.VideoFinish is null && zoomed.Input.EditRevisionId is Guid cutId &&
                            cutFraming is not null && !cutFraming.TryGetValue(cutId, out inherited))
                            throw Invalid("O enquadramento do corte salvo não está disponível.");
                        if (SequenceHorizontal.Is(original.Format)) inherited ??= SequenceHorizontalPicture.Base(original.Original);
                        var zoomFrame = ResolveZoomAnchor(zoomed, zoom, transcript);
                        var (zoomFinish, frames) = SequenceZoom.Compile(zoomed, inherited, zoom, zoomFrame, geometry);
                        if (SequenceHorizontal.Is(original.Format))
                            SequenceHorizontalPicture.RequireZoomCovers(zoomed.VideoFinish?.Settings ?? inherited!, zoomFinish, original.Original, zoomed.VideoFinish?.Offset ?? 0, zoomed.Length);
                        Replace(segments, FinishVideo(zoomed, zoomFinish, zoomed.VideoFinish?.Offset ?? 0,
                            zoomed.VideoFinish?.Settings, geometry));
                        reportZoom?.Invoke(index, zoomed, frames);
                        break;
                    case SetAudioFinish finish:
                        var audible = Find(segments, finish.SegmentId);
                        // Without it, changing only the voice of a trimmed segment would restart its volume animation.
                        var heard = finish.PreserveClock ? audible.AudioFinish : null;
                        if (finish.PreserveClock && (heard is null || finish.Settings is null))
                            throw Invalid("Preservar o relógio exige um acabamento de som existente e novos ajustes.");
                        if (finish.Settings is { } audio)
                        {
                            if (audible.Audio is null) throw Invalid("Associe o trecho a uma faixa de áudio antes do acabamento.");
                            SequenceFinishing.Validate(audio, audible.Length, heard?.Offset ?? 0, heard?.Settings);
                        }
                        Replace(segments, audible with { AudioFinish = finish.Settings is null ? null
                            : new(finish.Settings, heard?.Offset ?? 0) });
                        break;
                    case SetTextFinish finish:
                        var text = Find(segments, finish.SegmentId);
                        if (finish.Settings is { } typography) SequenceFinishing.Validate(typography, text.Length, geometry);
                        Replace(segments, text with { TextFinish = finish.Settings is null ? null : new(finish.Settings) });
                        break;
                    case SetFastFade { SegmentId: null } fade:
                        fastFade = fade.Fast;
                        break;
                    case SetFastFade { SegmentId: { } fading } fade:
                        Replace(segments, Find(segments, fading) with { FastFade = fade.Fast });
                        break;
                    case SetSequenceGrade colour:
                        if (colour.Settings is { } whole) SequenceFinishing.ValidateSequence(whole, duration, grade);
                        grade = colour.Settings;
                        break;
                    case SetTrackMix mix:
                        var trackIndex = tracks.FindIndex(t => t.Id == mix.TrackId && t.Kind == "audio");
                        if (trackIndex < 0) throw Invalid("Escolha uma faixa de áudio existente.");
                        if (mix.Settings is not null) SequenceFinishing.Validate(mix.Settings);
                        tracks[trackIndex] = tracks[trackIndex] with { Mix = mix.Settings };
                        break;
                    case PutBroll or DeleteBroll:
                        SequenceBroll.Change(broll, commands[index], visualAssets?.GetValueOrDefault(index));
                        break;
                    case PutTitle or DeleteTitle:
                        SequenceTitles.Change(timedTitles, commands[index]);
                        break;
                    case PutMusic or DeleteMusic:
                        music.Change(index, commands[index], musicAssets?.GetValueOrDefault(index), duration);
                        break;
                    case PutGraphics or DeleteGraphics:
                        SequenceGraphics.Change(graphics, commands[index], graphicsSources?.GetValueOrDefault(index), original.Format);
                        break;
                    default: throw Invalid("Operação não permitida no lote.");
                }
                // Keep even leading/trailing blank frames until an operation explicitly closes space.
                if (segments.Count != 0) duration = Math.Max(duration, segments.Max(s => s.EndFrame));
                ValidatePlacement(segments, duration);
                SequenceBroll.Validate(broll, duration);
                SequenceGraphics.Validate(graphics, duration);
                SequenceTitles.Validate(timedTitles, duration, geometry);
            }
            catch (ArgumentException error) { throw new AssemblyOperationException(index, error.Message, error); }
        }
        return new(duration, tracks, segments.OrderBy(s => s.StartFrame).ThenBy(s => s.Input.Id).ToArray(), broll, graphics,
            timedTitles.Count == 0 ? null : timedTitles.OrderBy(title => title.StartFrame).ThenBy(title => title.Id).ToArray(),
            original.Loudness, music.Settle(tracks, segments, duration, commands.Count - 1), original.Format, original.Original, fastFade, grade);

        Recording Source(AssemblySegment entry) => new(entry.Input.Transcript is { } pin && pinned?.GetValueOrDefault(pin.RevisionId) is { } words &&
            words.ContentHash == pin.ContentHash ? words : null, recordingSeconds);
    }

    public static SequenceDocument Project(SequenceDocument basis, string name, SequenceAssembly assembly)
    {
        if (basis.Format is { } format)
            return SequenceFormat.Wrap(Project(SequenceFormat.Strip(basis), name, assembly), format);
        var items = assembly.Tracks.ToDictionary(t => t.Id, _ => new List<SequenceItem>(), StringComparer.Ordinal);
        var captions = new List<SequenceItem>();
        var titles = new List<SequenceItem>();
        var segments = new List<SequenceSegment>();
        foreach (var entry in assembly.Segments)
        {
            var input = entry.Input;
            segments.Add(new(input.Id, input.EditRevisionId, input.ClipId, input.Label, input.StartSeconds, input.EndSeconds,
                entry.StartFrame, entry.EndFrame, input.Transcript));
            if (entry.TextFinish?.Settings.Title is { } title)
                titles.Add(new($"{input.Id:N}:title", input.Id, entry.StartFrame, entry.EndFrame, null, title));
            foreach (var stream in basis.Source.Streams)
            {
                var route = GetRoute(entry, stream.Kind);
                if (route is null) continue;
                var rate = stream.Kind == "video" ? SequenceProjection.FrameRate : SequenceProjection.AudioRate;
                var item = SequenceProjection.MapStream(basis.Source, stream, input, entry.StartFrame, rate, assembly: true);
                if (item is not null) items[route.TrackId].Add(item);
            }
            if (!entry.CaptionsEnabled) continue;
            // The next block of words takes the frame both would touch, and one that starts in the same frame waits for the following one, so two
            // blocks are never on screen together. The screen has the same rule (captioned, in frontend/src/sequence/base/projectOperations.ts).
            var blocks = input.Captions.Where(cue => cue.Words is not null).OrderBy(cue => cue.StartSeconds).ToArray();
            var starts = blocks.Select(cue => SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, cue.StartSeconds, floor: true)).ToArray();
            SequenceWordCaptions.Apart(starts, 1, entry.Length);
            var places = new Dictionary<SequenceCaption, int>(ReferenceEqualityComparer.Instance);
            foreach (var (index, cue) in blocks.Index()) places[cue] = index;
            foreach (var cue in input.Captions)
            {
                var from = SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, cue.StartSeconds, floor: true);
                var to = SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, cue.EndSeconds);
                if (places.TryGetValue(cue, out var place))
                {
                    from = starts[place];
                    to = Math.Min(Math.Max(to, from + 1), place + 1 < starts.Length ? starts[place + 1] : entry.Length);
                }
                if (from >= 0 && from < to) captions.Add(new($"{input.Id:N}:caption:{cue.Id}", input.Id,
                    entry.StartFrame + from, entry.StartFrame + to, null, cue.Text, cue.Position));
            }
        }
        var tracks = assembly.Tracks.Select(t => new SequenceTrack(t.Id, t.Kind, t.Kind == "audio" ? "sample" : "frame",
            items[t.Id].OrderBy(i => i.Start).ThenBy(i => i.Id, StringComparer.Ordinal).ToArray())).ToList();
        tracks.Add(new("captions", "captions", "frame", captions.OrderBy(i => i.Start).ThenBy(i => i.Id, StringComparer.Ordinal).ToArray()));
        if (titles.Count != 0) tracks.Add(new(TitleTrackId, "titles", "frame", titles));
        if (assembly.Titles is { Count: > 0 } timed) tracks.Add(SequenceTitles.Track(timed));
        if (assembly.Music is { } music) tracks.Add(SequenceMusic.Track(music));
        var hasFinishing = assembly.Titles is { Count: > 0 } || assembly.Loudness is not null || assembly.Music is not null ||
            assembly.FastFade is not null || assembly.Grade is not null || assembly.Tracks.Any(t => t.Mix is not null) ||
            assembly.Segments.Any(s => s.VideoFinish is not null || s.AudioFinish is not null || s.FastFade is not null ||
                s.TextFinish is not null || s.Input.Captions.Any(cue => cue.Position is not null || cue.Words is not null));
        // The visual layers are rebuilt from the assembly: B-roll over the assembled projection, graphics above both.
        var under = SequenceGraphics.Strip(basis);
        return SequenceGraphics.Project(SequenceBroll.Project(under with
        {
            Version = hasFinishing || under.BaseVersion == FinishVersion ? FinishVersion : Version,
            Segments = segments, Tracks = tracks, Assembly = assembly, DurationFrames = assembly.DurationFrames, Broll = null
        }, name, assembly.Broll), name, assembly.Graphics);
    }

    public static AssemblySegment FromCut(SequenceSegmentInput input, long atFrame, bool hasAudio, bool captionsEnabled,
        AssemblyFade? audioFade = null)
    {
        // Phase A accepted the saved cut editor's sub-frame cue tolerance. Keep its
        // exact intersection for the new plan; the saved cut remains untouched.
        var cues = SequenceWordCaptions.Slice(input.Captions, 0, input.EndSeconds - input.StartSeconds);
        return new(input with { Captions = cues }, atFrame, new("video"), hasAudio ? new("audio", audioFade) : null, captionsEnabled);
    }

    private static long Trim(List<AssemblySegment> segments, TrimSegment trim, AssemblyTranscript? transcript, Recording recording)
    {
        var entry = Find(segments, trim.SegmentId);
        var close = CloseGap(trim.Gap);
        decimal start, end;
        if (trim.Words is not null)
        {
            if (trim.FromFrame is not null || trim.ToFrame is not null) throw Invalid("Escolha palavras ou quadros.");
            (start, end) = ResolveWords(entry, trim.Words, transcript);
        }
        else
        {
            if (trim.FromFrame is not long from || trim.ToFrame is not long to || from < 0 || to <= from || to > entry.Length)
                throw Invalid("O trim exige um intervalo interno em quadros relativos ao segmento.");
            var asked = new Span(SourceAt(entry, from), SourceAt(entry, to));
            var reached = Known(entry, asked) ?? asked;
            (start, end) = (reached.Start, reached.End);
        }
        var offset = SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, start - entry.Input.StartSeconds, floor: true);
        var adjusted = Resize(entry, new(start, end), recording) with { StartFrame = close ? entry.StartFrame : entry.StartFrame + offset };
        if (trim.Words is not null) adjusted = PinWords(adjusted, trim.Words);
        var freed = entry.Length - adjusted.Length;
        if (close && freed > 0) Close(segments, entry, freed);
        Replace(segments, adjusted);
        return close ? freed : 0;
    }

    private static long Insert(List<AssemblySegment> segments, AssemblySegment entry, InsertSegment insert, AssemblyTranscript? transcript,
        long duration, Recording recording)
    {
        if (insert.AtFrame is < 0 or > MaxFrame) throw Invalid("A posição de saída está fora da grade.");
        entry = entry with { StartFrame = insert.AtFrame };
        if (insert.Words is not null)
        {
            var (start, end) = ResolveWords(entry, insert.Words, transcript);
            entry = PinWords(Resize(entry, new(start, end), recording), insert.Words);
        }
        if (insert.Placement == "ripple")
        {
            if (segments.Any(s => s.StartFrame < insert.AtFrame && s.EndFrame > insert.AtFrame))
                throw Invalid("A inserção com deslocamento exige uma borda ou lacuna. Divida os segmentos que cruzam essa posição.");
            Shift(segments, insert.AtFrame, entry.Length);
            duration = Math.Max(duration, insert.AtFrame) + entry.Length;
        }
        else if (insert.Placement != "gap") throw Invalid("Informe placement como gap ou ripple.");
        segments.Add(entry);
        return duration;
    }

    private static AssemblySegment PinWords(AssemblySegment entry, WordRange selection) =>
        PinTranscript(entry, selection) with { WordSelection = selection };

    private static AssemblySegment PinTranscript(AssemblySegment entry, WordRange selection) => entry with
    {
        Input = entry.Input with { Transcript = entry.Input.Transcript ??
            new(selection.TranscriptRevisionId, selection.ContentHash, null, null, null) }
    };

    private static (decimal Start, decimal End) ResolveWords(AssemblySegment entry, WordRange range, AssemblyTranscript? transcript)
    {
        RequireTranscript(entry, range, transcript);
        if (range.StartWordIndex < 0 || range.EndWordIndex < range.StartWordIndex || range.EndWordIndex >= transcript.Words.Count)
            throw Invalid(MissingWords);
        var (first, last) = (transcript.Words[range.StartWordIndex], transcript.Words[range.EndWordIndex]);
        var start = (SequenceSeams.Inside(entry, first) ?? first).StartSeconds;
        var end = (SequenceSeams.Inside(entry, last) ?? last).EndSeconds;
        if (start < entry.Input.StartSeconds || end > entry.Input.EndSeconds || start >= end)
            throw Invalid("O intervalo das palavras precisa estar dentro do trecho de origem e ter duração positiva.");
        return (start, end);
    }

    private const string MissingWords = "Informe índices existentes e o ID e hash da revisão de transcrição.";

    private static void RequireTranscript(AssemblySegment entry, WordRange range, [NotNull] AssemblyTranscript? transcript)
    {
        if (transcript is null || range.TranscriptRevisionId != transcript.RevisionId || range.ContentHash != transcript.ContentHash)
            throw Invalid(MissingWords);
        if (entry.Input.Transcript is { } pinned && (pinned.RevisionId != transcript.RevisionId || pinned.ContentHash != transcript.ContentHash))
            throw Invalid("A revisão informada é diferente da transcrição já vinculada ao segmento.");
    }

    private static long ResolveZoomAnchor(AssemblySegment entry, ZoomSegment zoom, AssemblyTranscript? transcript)
    {
        if (zoom.AtFrame.HasValue == (zoom.Word is not null))
            throw Invalid("Escolha um quadro da sequência ou uma palavra da transcrição.");
        if (zoom.Word is { } word)
        {
            var (start, _) = ResolveWords(entry, new(word.TranscriptRevisionId, word.ContentHash, word.Index, word.Index), transcript);
            return SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, start - entry.Input.StartSeconds, floor: true);
        }
        if (zoom.AtFrame < entry.StartFrame || zoom.AtFrame >= entry.EndFrame)
            throw Invalid("A âncora do zoom precisa estar dentro do trecho.");
        return zoom.AtFrame!.Value - entry.StartFrame;
    }

    private static AssemblySegment FinishVideo(AssemblySegment entry, VideoFinish? settings, long offset,
        VideoFinish? inherited, SequenceGeometry geometry)
    {
        if (settings is null) return entry with { VideoFinish = null };
        if (entry.Video is null) throw Invalid("Associe o trecho a uma faixa de vídeo antes do acabamento.");
        settings = SequenceLive.Timed(settings, entry.Length + offset);
        SequenceFinishing.Validate(settings, entry.Length, offset, inherited, geometry);
        return entry with { VideoFinish = new(settings, offset) };
    }

    private static TimedFinish<T>? Advance<T>(TimedFinish<T>? finish, long frames) =>
        finish is null ? null : finish with { Offset = finish.Offset + frames };

    private static decimal SourceAt(AssemblySegment entry, long relativeFrame) => relativeFrame == entry.Length
        ? entry.Input.EndSeconds : entry.Input.StartSeconds + SequenceProjection.FrameRate.SecondsFor(relativeFrame);

    private static void SetCue(List<AssemblySegment> segments, PutCaption cue)
    {
        var entry = Find(segments, cue.SegmentId);
        if (string.IsNullOrWhiteSpace(cue.CueId) || string.IsNullOrWhiteSpace(cue.Text) ||
            cue.Text.Length > MaxCueText)
            throw Invalid("Informe um ID e texto válidos para o cue.");
        var cues = entry.Input.Captions.ToList();
        var index = cues.FindIndex(c => c.Id == cue.CueId);
        if (index < 0 && cue.CueId.Length > 120) throw Invalid("O ID de um cue novo deve ter até 120 caracteres.");
        SequenceCaption changed;
        if (cue.FromFrame is null && cue.ToFrame is null && index >= 0) 
            changed = SequenceWordCaptions.Retext(cues[index], cue.Text);
        else if (cue.FromFrame is long from && cue.ToFrame is long to && from >= 0 && from < to && to <= entry.Length)
        {
            changed = new(cue.CueId, SourceAt(entry, from) - entry.Input.StartSeconds,
                SourceAt(entry, to) - entry.Input.StartSeconds, cue.Text, index >= 0 ? cues[index].Position : null);
            if (index >= 0 && cues[index].Words is not null)
            {
                SequenceWordCaptions.RequireWordsInside(cues[index], from, to);
                changed = SequenceWordCaptions.Retext(cues[index], cue.Text) with { StartSeconds = changed.StartSeconds, EndSeconds = changed.EndSeconds };
            }
        }
        else throw Invalid("Informe as duas bordas relativas em quadros dentro do segmento.");
        if (index >= 0) cues[index] = changed;
        else if (cues.Count < MaxCues) cues.Add(changed);
        else throw Invalid($"O segmento já tem {MaxCues} cues.");
        Replace(segments, entry with { Input = entry.Input with { Captions = cues } });
    }

    private static void SetCaptionLayout(List<AssemblySegment> segments, LayoutCaption layout, SequenceGeometry geometry)
    {
        var entry = Find(segments, layout.SegmentId);
        var cues = entry.Input.Captions.ToArray();
        var index = Array.FindIndex(cues, cue => cue.Id == layout.CueId);
        if (index < 0) throw Invalid("Cue não encontrado.");
        if (layout is { Position: not null, ClearPosition: true }) throw Invalid(OutsideFrame(geometry));
        RequirePosition(layout.Position, geometry);
        if (layout.Text is null && layout.Position is null && !layout.ClearPosition)
            throw Invalid("Informe uma quebra de texto ou posição para o cue.");

        var previous = cues[index];
        // Layout can change whitespace, never the word sequence, style or exact source clock.
        if (layout.Text is { } text && (text.Length > MaxCueText || string.IsNullOrWhiteSpace(text) ||
            text.Any(c => char.IsControl(c) && c is not ('\n' or '\r' or '\t')) ||
            Regex.Replace(text.Trim(), @"\s+", " ") != Regex.Replace(previous.Text.Trim(), @"\s+", " ")))
            throw Invalid("Preserve as palavras e a pontuação ao ajustar as quebras do cue.");
        cues[index] = previous with
        {
            Text = layout.Text ?? previous.Text,
            Position = layout.ClearPosition ? null : layout.Position ?? previous.Position
        };
        Replace(segments, entry with { Input = entry.Input with { Captions = cues } });
    }

    private static string OutsideFrame(SequenceGeometry geometry) => $"A posição deve estar no quadro de {geometry.Size}.";

    private static void RequirePosition(CaptionPosition? position, SequenceGeometry geometry)
    {
        if (position is not null && (!double.IsFinite(position.X) || !double.IsFinite(position.Y) ||
            position.X < 0 || position.X > geometry.Width || position.Y < 0 || position.Y > geometry.Height)) throw Invalid(OutsideFrame(geometry));
    }

    private static void SetFades(List<AssemblySegment> segments, SetFade fade)
    {
        var entry = Find(segments, fade.SegmentId);
        var route = GetRoute(entry, fade.Kind) ?? throw Invalid("Associe o segmento a uma faixa desse tipo antes do fade.");
        if (fade.InFrames < 0 || fade.OutFrames < 0 || fade.OutFrames > entry.Length || fade.InFrames > entry.Length - fade.OutFrames)
            throw Invalid("Os fades não podem ultrapassar juntos a duração do segmento.");
        Replace(segments, WithRoute(entry, fade.Kind, route with { Fade = new(fade.InFrames, fade.OutFrames) }));
    }

    private static AssemblyRoute? GetRoute(AssemblySegment entry, string kind) => kind switch
    {
        "video" => entry.Video, "audio" => entry.Audio, _ => throw Invalid("O tipo de faixa precisa ser video ou audio.")
    };

    private static AssemblySegment WithRoute(AssemblySegment entry, string kind, AssemblyRoute? route) =>
        kind == "video" ? entry with { Video = route } : entry with { Audio = route };

    private static void ValidateTrack(List<AssemblyTrack> tracks, AddTrack add)
    {
        if (add.Kind is not ("video" or "audio") || string.IsNullOrWhiteSpace(add.Name) || add.Name.Length > MaxTrackName ||
            add.TrackId is null || add.TrackId.Length is < 1 or > 64 || add.TrackId == "captions" ||
            !add.TrackId.All(c => char.IsAsciiLetterLower(c) || char.IsAsciiDigit(c) || c == '-') ||
            tracks.Any(t => t.Id == add.TrackId) || tracks.Count(t => t.Kind == add.Kind) >= MaxTracksPerKind)
            throw Invalid("Informe uma faixa nova com tipo, nome e ID válidos, dentro do limite por tipo.");
    }

    private static bool CloseGap(string gap) => gap switch
    {
        "close" => true, "keep" => false, _ => throw Invalid("Informe gap como keep ou close.")
    };

    private static void Close(List<AssemblySegment> segments, AssemblySegment entry, long length)
    {
        if (segments.Any(s => s.Input.Id != entry.Input.Id && s.StartFrame < entry.EndFrame && s.EndFrame > entry.StartFrame))
            throw Invalid("Fechar a lacuna exige que nenhuma outra faixa tenha segmentos sobrepostos ao trecho.");
        Shift(segments, entry.EndFrame, -length);
    }

    private static void Shift(List<AssemblySegment> segments, long from, long delta)
    {
        for (var i = 0; i < segments.Count; i++)
            if (segments[i].StartFrame >= from) segments[i] = segments[i] with { StartFrame = segments[i].StartFrame + delta };
    }

    private static void ValidatePlacement(List<AssemblySegment> segments, long duration)
    {
        if (duration is < 0 or > MaxFrame || segments.Count > MaxSegments ||
            segments.Any(s => s.StartFrame is < 0 or > MaxFrame || s.Length <= 0 || s.EndFrame > MaxFrame))
            throw Invalid("A montagem excede os limites de segmentos ou da grade de saída.");
        foreach (var kind in new[] { "video", "audio" })
        {
            foreach (var track in segments.Where(s => GetRoute(s, kind) is not null).GroupBy(s => GetRoute(s, kind)!.TrackId))
            {
                var end = 0L;
                foreach (var segment in track.OrderBy(s => s.StartFrame))
                {
                    if (segment.StartFrame < end) throw Invalid($"Há sobreposição na faixa {track.Key}.");
                    end = segment.EndFrame;
                }
            }
        }
    }

    private static void RequireNewId(HashSet<Guid> usedIds, Guid id)
    {
        if (id == Guid.Empty || !usedIds.Add(id)) throw Invalid("Informe um ID novo para o segmento.");
    }

    private static AssemblySegment Find(List<AssemblySegment> segments, Guid id) =>
        segments.Find(s => s.Input.Id == id) ?? throw Invalid("Segmento não encontrado.");

    private static void Replace(List<AssemblySegment> segments, AssemblySegment entry) =>
        segments[segments.FindIndex(s => s.Input.Id == entry.Input.Id)] = entry;

    private static ArgumentException Invalid(string message) => new(message);
}
