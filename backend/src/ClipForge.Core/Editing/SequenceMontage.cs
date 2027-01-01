using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>
/// A whole clip in one document (docs/index.html#montagem-clipe). Every time is in seconds: cuts and framing points on
/// the clock of the original, titles and music on the clock of the finished clip. Members are nullable on purpose: a missing value has to
/// reach <see cref="SequenceMontage.Compile"/>, which names the field and says what to write in it. A member added later is left
/// out when absent: the saved hash of a request covers its JSON, and the same old request has to be recognised again.
/// </summary>
/// <param name="Voice">Treatment of the whole clip, kept in the audio track. A segment with its own does not follow it.</param>
/// <param name="Music">One authorized track under the speech. Without it the clip has only the sound of the recording.</param>
/// <param name="Format">A name of <see cref="FrameFormat"/>. It counts for a new sequence; an existing one keeps its own.</param>
/// <param name="Original">Only in the horizontal: how the original enters a screen of another shape, in every segment without a layout.</param>
public sealed record ClipMontage(string? Contract, int? Version, Guid? RequestId, Guid? ExpectedCurrentRevisionId, string? Name,
    MontageSource? Source, MontageTranscript? Transcript, MontageSegment?[]? Segments, MontageCaptions? Captions,
    MontageTitle?[]? Titles, MontageVolume? Volume,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] VoiceFinish? Voice = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MontageMusic? Music = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Format = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] PictureFit? Original = null);

/// <summary>The fields of <see cref="PutMusic"/> in seconds of the finished clip. Without a start or an end, the whole clip.</summary>
public sealed record MontageMusic(string? AssetId, double? GainDb, decimal? StartSeconds = null, decimal? EndSeconds = null,
    decimal? FromSeconds = null, int? FadeInFrames = null, int? FadeOutFrames = null, double? DuckDb = null, bool? Loop = null);

/// <summary>Optional guard: the montage is refused when the project's original has other bytes.</summary>
public sealed record MontageSource(string? Sha256);
public sealed record MontageTranscript(Guid? RevisionId, string? ContentHash);

/// <summary>A piece of the original: either <c>startSeconds</c> + <c>endSeconds</c> or <c>words</c>.</summary>
/// <param name="Voice">Without any part (<c>{}</c>) it turns off the treatment of the clip in this segment.</param>
public sealed record MontageSegment(string? Label, decimal? StartSeconds, decimal? EndSeconds, MontageWords? Words,
    MontageLayout? Layout, MontageSegmentCaptions? Captions, MontageSegmentVolume? Volume,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] VoiceFinish? Voice = null);

/// <summary>Word indexes of the transcript, both included, with an optional breath around them.</summary>
public sealed record MontageWords(int? Start, int? End, decimal? LeadSeconds, decimal? TailSeconds);

/// <summary>Which members apply depends on <see cref="Kind"/> and on the screen; the others are refused instead of ignored. The vertical
/// puts two parts one above the other, and the horizontal side by side.</summary>
/// <param name="CameraSide">Horizontal: <c>left</c> or <c>right</c>.</param>
public sealed record MontageLayout(string? Kind, string? Background, MontageView? View, MontageView? Top, MontageView? Bottom,
    int? DividerY, int? Gap, MontageRect? Camera, double? FaceX, int? CameraHeight, MontageView? Game, bool? AllowCameraInGame,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MontageView? Left = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MontageView? Right = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? DividerX = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? CameraWidth = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? CameraSide = null);

/// <summary>The window cut out of the original. Its proportion comes from the layout; more than one point makes it travel.</summary>
public sealed record MontageView(MontagePoint?[]? Points, double? Size);
public sealed record MontagePoint(decimal? Seconds, double? X, double? Y, string? Curve);
public sealed record MontageRect(double? X, double? Y, double? Width, double? Height);

/// <param name="EndAtSentence">The end of a sentence also closes the block. <paramref name="BreakBefore"/> lists words, by index, that start one.</param>
public sealed record MontageCaptions(int? MaxWords, FinishType? Style, CaptionHighlight? Highlight, MontageWordText?[]? Replace,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] bool? EndAtSentence = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int?[]? BreakBefore = null);
public sealed record MontageSegmentCaptions(bool? Enabled, int? MaxWords, FinishType? Style, CaptionHighlight? Highlight,
    CaptionPosition? Position);
public sealed record MontageWordText(int? Word, string? Text);
public sealed record MontageTitle(string? Text, decimal? StartSeconds, decimal? EndSeconds, FinishType? Style, string[]? LineColors,
    int? FadeInFrames, int? FadeOutFrames,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyDictionary<string, MontageKey?[]?>? Keys = null);
/// <summary>A point of the movement of a title, on the clock of the finished clip like the title itself.</summary>
public sealed record MontageKey(decimal? Seconds, double? Value, string? Curve);
public sealed record MontageVolume(double? GainDb, SequenceLoudness? Loudness);
public sealed record MontageSegmentVolume(double? GainDb, bool? Muted, int? FadeInFrames, int? FadeOutFrames);

/// <summary>The loudness the exported MP4 should reach. It is a goal kept with the revision, not a filter: the audio-level
/// review measures and adjusts the confirmed export.</summary>
public sealed record SequenceLoudness([property: JsonRequired] decimal TargetLufs, [property: JsonRequired] decimal ToleranceLufs,
    [property: JsonRequired] decimal MaxTruePeakDbtp,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] bool Limiter = false);

/// <param name="Reason">Of a <see cref="SequenceChoiceException"/>, whose message is read by a person.</param>
public sealed record MontageProblem(string Field, string Message,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Reason = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<object>? Accepts = null)
{
    /// <summary>The sentence for whoever reads only one. The field goes in front unless the message was written for the screen.</summary>
    [JsonIgnore] public string Sentence => Reason is null ? $"{Field}: {Message}" : Message;
}
public sealed record MontageNote(string Code, string Field, string Message);
/// <param name="StartSeconds">Where the segment starts in the original. Like the end, it is on the frame grid of the clip at a seam the recording crosses.</param>
public sealed record MontagePiece(int Index, string? Label, decimal StartSeconds, decimal EndSeconds, long StartFrame, long EndFrame,
    IReadOnlyList<Guid> SegmentIds, int Words);

public sealed class MontageException(IReadOnlyList<MontageProblem> problems)
    : Exception(string.Join(" ", problems.Select(problem => problem.Sentence)))
{
    public IReadOnlyList<MontageProblem> Problems { get; } = problems;
    public MontageException(string field, string message) : this([new(field, message)]) { }
    public MontageException(string field, Exception error) : this([error is SequenceChoiceException choice
        ? new(choice.Field.StartsWith("original", StringComparison.Ordinal) ? choice.Field : field, choice.Message, choice.Reason, choice.Accepts) : new(field, error.Message)]) { }
}

/// <summary>What the compiler needs to know about the project. Width and height are those of the picture, in pixels.</summary>
/// <param name="Format">What <see cref="SequenceFormat.Next"/> decided for this revision; null is the vertical.</param>
/// <param name="Original">The shape and the choice the document keeps. When it is there, its size is the one of the picture.</param>
public sealed record MontageContext(Guid SequenceId, SequenceSource Source, int Width, int Height, AssemblyTranscript? Transcript,
    SequenceMusicAsset? Music = null, string? Format = null, SequenceOriginal? Original = null);

public sealed record MontageResult(SequenceDocument Document, IReadOnlyList<MontagePiece> Segments, IReadOnlyList<MontageNote> Notes);

/// <summary>Turns a <see cref="ClipMontage"/> into the operations people already use and applies them to an empty sequence. It
/// draws nothing: every layout is a combination of tracks, source framing and position that the operations can also write.</summary>
public static partial class SequenceMontage
{
    public const string Contract = "clipforge.clip-montage";
    public const int Version = 1;
    public const string FitLayout = "fit";
    public const string FullLayout = "full-screen";
    public const string SplitLayout = "split";
    public const string CameraLayout = "camera-game";
    public const string SecondTrackId = "video-2";
    public const int MaxGap = 40;
    public const decimal MaxBreath = 5;
    // The widest window a source framing accepts, on the full width of the vertical canvas.
    public const int MinPartHeight = (int)(1080 / SequenceFraming.MaxAspect);
    // And the narrowest one, on the full height of the horizontal canvas.
    public const int MinPartWidth = (int)(1080 * SequenceFraming.MinAspect);
    public static IReadOnlyList<string> Layouts { get; } = Array.AsReadOnly(new[] { FitLayout, FullLayout, SplitLayout, CameraLayout });

    public static MontageResult Compile(ClipMontage montage, MontageContext context, CancellationToken ct = default) =>
        new Compiler(montage, context).Run(ct);

    /// <summary>A piece as a version that was already saved has it. The program may cut by another rule since then, and what is said of a version is what is in it.</summary>
    public static MontagePiece AsSaved(MontagePiece piece, SequenceDocument saved, AssemblyTranscript? transcript)
    {
        if (saved.Assembly?.Segments.FirstOrDefault(segment => segment.Input.Id == piece.SegmentIds[0]) is not { } entry) return piece;
        return piece with
        {
            StartSeconds = entry.Input.StartSeconds, EndSeconds = entry.Input.EndSeconds, StartFrame = entry.StartFrame, EndFrame = entry.EndFrame,
            Words = transcript?.Words.Count(word => SequenceSeams.Inside(entry, word) is not null) ?? 0
        };
    }

    /// <summary>The title the montage makes from <c>titles[index]</c>.</summary>
    public static Guid TitleId(Guid requestId, int index) => IdFor(requestId, $"title:{index}");

    /// <summary>The same request always gives the same IDs, so the preview shows exactly what the application writes.</summary>
    public static Guid IdFor(Guid requestId, string part)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes($"{Contract}:{requestId:N}:{part}")).AsSpan(0, 16);
        hash[6] = (byte)(hash[6] & 0x0F | 0x80);
        hash[8] = (byte)(hash[8] & 0x3F | 0x80);
        return new Guid(BinaryPrimitives.ReadInt32BigEndian(hash), BinaryPrimitives.ReadInt16BigEndian(hash[4..]),
            BinaryPrimitives.ReadInt16BigEndian(hash[6..]), hash[8..].ToArray());
    }

    // The layouts are in SequenceMontageLayouts.cs, the captions and titles in SequenceMontageText.cs.
    private sealed partial class Compiler(ClipMontage montage, MontageContext context)
    {
        private readonly List<MontageProblem> problems = [];
        private readonly List<MontageNote> notes = [];
        private readonly List<AssemblyOperation> operations = [];
        private readonly List<string> fields = [];
        private readonly Dictionary<int, AssemblySegment> insertions = [];
        private readonly Dictionary<int, AssemblyTranscript> transcripts = [];
        private readonly Dictionary<int, string> replacements = [];
        private readonly HashSet<int> usedReplacements = [];
        private readonly HashSet<int> usedBreaks = [];
        private SegmentSeam? joint;
        private readonly decimal duration = context.Source.DurationMicroseconds / 1_000_000m;
        private readonly bool hasAudio = context.Source.Streams.Any(stream => stream.Kind == "audio");
        private readonly Guid requestId = montage.RequestId ?? Guid.Empty;
        private readonly SequenceGeometry geometry = SequenceGeometry.For(context.Format);

        public MontageResult Run(CancellationToken ct)
        {
            Envelope();
            Captions(montage.Captions, "captions");
            ReadReplacements();
            Loudness();
            var pieces = new List<MontagePiece>();
            var cursor = 0L;
            var needsSecondTrack = montage.Segments?.Any(segment => segment?.Layout?.Kind is SplitLayout or CameraLayout) == true;
            if (needsSecondTrack) Add("segments", new AddTrack(SecondTrackId, "video", "Vídeo 2"));
            for (var i = 0; i < (montage.Segments?.Length ?? 0); i++)
            {
                ct.ThrowIfCancellationRequested();
                if (Segment(i, cursor) is not { } piece) continue;
                pieces.Add(piece);
                cursor = piece.EndFrame;
            }
            if (problems.Count == 0 && SequenceHorizontal.TooLong(context.Format, cursor) is { } tooLong) Problem("segments", tooLong);
            Sound();
            // With a broken segment the length of the clip is unknown, and a title error would only repeat that.
            if (problems.Count == 0) Titles(cursor);
            var music = problems.Count == 0 ? Music(cursor) : null;
            foreach (var word in replacements.Keys.Except(usedReplacements).Order())
                notes.Add(new("replacement-unused", "captions.replace", $"A palavra {word} não aparece em nenhum trecho legendado."));
            foreach (var word in (montage.Captions?.BreakBefore ?? []).OfType<int>().Except(usedBreaks).Order())
                notes.Add(new("break-unused", "captions.breakBefore", $"A palavra {word} não aparece em nenhum trecho legendado."));
            if (problems.Count != 0) throw new MontageException(problems);

            var empty = new SequenceAssembly(0, SequenceAssembler.DefaultTracks, [], Loudness: montage.Volume?.Loudness, Format: context.Format, Original: context.Original);
            var basis = SequenceProjection.Build(context.SequenceId, montage.Name!, context.Source,
                [new(context.SequenceId, null, null, context.Source.FileName, 0, duration, null, [])], context.Format, context.Original);
            try
            {
                var assembly = SequenceAssembler.Apply(empty, operations, hasAudio, insertions, transcripts, ct,
                    musicAssets: music);
                return new(SequenceAssembler.Project(basis, montage.Name!, assembly), pieces, notes);
            }
            catch (AssemblyOperationException error) { throw new MontageException(fields[error.Index], error.InnerException is SequenceChoiceException choice ? choice : error); }
        }

        private void Envelope()
        {
            if (montage.Contract != Contract) Problem("contract", $"Escreva \"{Contract}\".");
            if (montage.Version != Version) Problem("version", $"Esta versão do programa lê a versão {Version}.");
            if (requestId == Guid.Empty) Problem("requestId", "Informe um UUID novo para o pedido.");
            if (montage.ExpectedCurrentRevisionId == Guid.Empty)
                Problem("expectedCurrentRevisionId", "Informe a versão atual da sequência, ou null quando o projeto ainda não tem uma.");
            if (string.IsNullOrWhiteSpace(montage.Name) || montage.Name.Length > 120) Problem("name", "Informe um nome com até 120 caracteres.");
            if (montage.Source is { } source && !string.Equals(source.Sha256, context.Source.Sha256, StringComparison.OrdinalIgnoreCase))
                Problem("source.sha256", $"O original deste projeto é {context.Source.Sha256}. Confira se o projeto é o certo ou tire o campo.");
            if (montage.Transcript is { } transcript && (transcript.RevisionId is null || string.IsNullOrEmpty(transcript.ContentHash)))
                Problem("transcript", "Informe revisionId e contentHash da transcrição.");
            else if (montage.Transcript is not null && context.Transcript is null)
                Problem("transcript", "A revisão não existe, é de outro vídeo ou tem outro contentHash. Leia a lista de transcrições do projeto.");
            if (montage.Segments is not { Length: >= 1 }) Problem("segments", "Informe ao menos um trecho.");
            else if (montage.Segments.Sum(segment => segment?.Layout?.Kind is SplitLayout or CameraLayout ? 2 : 1) > SequenceAssembler.MaxSegments)
                Problem("segments", $"A sequência aceita {SequenceAssembler.MaxSegments} camadas; cada trecho dividido usa duas.");
            if (montage.Titles?.Length > SequenceTitles.MaxItems) Problem("titles", $"A sequência aceita até {SequenceTitles.MaxItems} títulos.");
        }

        private MontagePiece? Segment(int index, long atFrame)
        {
            var field = $"segments[{index}]";
            if (montage.Segments![index] is not { } segment) { Problem(field, "O trecho está vazio."); return null; }
            if (segment.Label?.Length > 120) Problem($"{field}.label", "Use até 120 caracteres.");
            if (Range(segment, field) is not { } range) { joint = null; return null; }
            var cut = OnGrid(index, range);
            var (start, end, length, selection) = (cut.Start, cut.End, cut.Length, range.Selection);
            var before = problems.Count;
            var layers = Layers(segment.Layout, $"{field}.layout", cut);
            Captions(segment.Captions, $"{field}.captions");
            var volume = segment.Volume;
            var fadeIn = volume?.FadeInFrames ?? 0;
            var fadeOut = volume?.FadeOutFrames ?? 0;
            if (fadeIn < 0 || fadeOut < 0 || fadeIn + fadeOut > length)
                Problem($"{field}.volume", $"As duas emendas de som precisam caber nos {length} quadros do trecho.");
            if (volume?.GainDb is { } gain) Holds($"{field}.volume.gainDb", () => SequenceFinishing.Validate(Gain(gain), length));
            Holds($"{field}.voice", () => SequenceVoice.Validate(segment.Voice));
            if (problems.Count != before) return null;

            var inserted = operations.Count;
            var ids = layers.Select(layer => IdFor(requestId, $"segment:{index}:{layer.Part}")).ToArray();
            var sound = hasAudio && volume?.Muted != true;
            for (var i = 0; i < layers.Length; i++)
            {
                var layer = layers[i];
                insertions[operations.Count] = new(new(ids[i], null, null, Label(segment, index, layer.Part), start, end,
                        Pin(selection), []),
                    atFrame, new(i == 0 ? "video" : SecondTrackId), i == 0 && sound ? new("audio") : null, true, selection, Seams: cut.Seams);
                Add(field, new InsertSegment(ids[i], null, atFrame, "gap"));
                if (layer.Finish is not null) Add(layer.Field, new SetVideoFinish(ids[i], layer.Finish));
            }
            // Sound, captions and text belong to the first layer; the second one is only a picture.
            if (sound && fadeIn + fadeOut > 0) Add($"{field}.volume", new SetFade(ids[0], "audio", fadeIn, fadeOut));
            // One operation for both: finish-audio replaces the whole group, so a second one would erase the first.
            if (sound && (volume?.GainDb is not null || segment.Voice is not null))
                Add(volume?.GainDb is null ? $"{field}.voice" : $"{field}.volume.gainDb",
                    new SetAudioFinish(ids[0], volume?.GainDb is { } level ? Gain(level) with { Voice = segment.Voice } : new(Voice: segment.Voice)));
            if (!sound && segment.Voice is { IsOn: true }) SilentVoice($"{field}.voice");
            var words = Speech(segment, field, ids[0], range.Start, range.End, insertions[inserted]);
            return new(index, segment.Label, start, end, atFrame, atFrame + length, ids, words);
        }

        /// <summary>A segment as it was asked and as it is cut. They differ only at a seam that the recording crosses, and by less than a frame.</summary>
        private sealed record Cut(decimal AskedStart, decimal AskedEnd, decimal Start, decimal End, SegmentSeam[]? Seams)
        {
            public long Length => SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, End - Start);
        }

        /// <summary>Where the next segment goes on from the instant this one stops, both take the same instant of the frame grid. The picture of a segment
        /// fills whole frames and its sound stops at the exact sample, so a seam between two frames would leave up to 33 ms of silence there.</summary>
        private Cut OnGrid(int index, (decimal Start, decimal End, WordRange? Selection) asked)
        {
            var first = joint;
            // «2» and «2.0» are the same instant and not the same bytes: a seam that did not move keeps what this segment wrote.
            var start = first is null || first.AtSeconds == asked.Start ? asked.Start : first.AtSeconds;
            // A segment shorter than what the seam took from it still has its one frame.
            var end = Math.Max(asked.End, Math.Min(duration, SequenceSeams.After(start, 1)));
            if (first is null) end = asked.End;
            joint = null;
            if (index + 1 < montage.Segments!.Length && Peek(montage.Segments[index + 1]) == asked.End)
            {
                var at = SequenceSeams.After(start, Math.Max(1, SequenceSeams.FrameOf(asked.End, start)));
                // At the very end of the recording there may be no frame to go up to: the seam stays where it was asked.
                if (SequenceSeams.Same(at, asked.End) || at >= duration) at = end;
                joint = new(end = at, asked.End);
            }
            // On the grid already, the document is the one it always was. A word without duration right there still needs to know its side.
            var seams = new[] { first, joint }.OfType<SegmentSeam>().Where(seam => seam.AtSeconds != seam.AskedSeconds ||
                context.Transcript?.Words.Any(word => word.StartSeconds == seam.AskedSeconds && word.EndSeconds == seam.AskedSeconds) == true).ToArray();
            return new(asked.Start, asked.End, start, end, seams.Length == 0 ? null : seams);
        }

        /// <summary>Where a segment asks to start. Its problems are said when its turn comes.</summary>
        private decimal? Peek(MontageSegment? segment)
        {
            var known = problems.Count;
            var start = segment is null ? null : Range(segment, "")?.Start;
            problems.RemoveRange(known, problems.Count - known);
            return start;
        }

        private (decimal Start, decimal End, WordRange? Selection)? Range(MontageSegment segment, string field)
        {
            if (segment.Words is { } words)
            {
                if (segment.StartSeconds is not null || segment.EndSeconds is not null)
                    return Fail(field, "Escolha segundos ou palavras, não os dois.");
                if (context.Transcript is not { } transcript)
                    return montage.Transcript is null ? Fail("transcript", "Um trecho por palavras exige a transcrição do documento.") : null;
                if (words.Start is not { } first || words.End is not { } last || first < 0 || last < first || last >= transcript.Words.Count)
                    return Fail($"{field}.words", $"Informe start e end entre 0 e {transcript.Words.Count - 1}, nessa ordem.");
                if (words.LeadSeconds is < 0 or > MaxBreath || words.TailSeconds is < 0 or > MaxBreath)
                    return Fail($"{field}.words", $"A folga antes e depois da fala vai de 0 a {MaxBreath} segundos.");
                var from = transcript.Words[first].StartSeconds;
                var to = transcript.Words[last].EndSeconds;
                if (from >= to) return Fail($"{field}.words", "Essas palavras não têm duração na transcrição. Inclua uma palavra vizinha.");
                var exact = words.LeadSeconds is null or 0 && words.TailSeconds is null or 0;
                // The breath stops at the edges of the video, like the speech itself.
                return (Math.Max(0, from - (words.LeadSeconds ?? 0)), Math.Min(duration, to + (words.TailSeconds ?? 0)),
                    exact && to <= duration ? new WordRange(transcript.RevisionId, transcript.ContentHash, first, last) : null);
            }
            if (segment.StartSeconds is not { } start || segment.EndSeconds is not { } end)
                return Fail(field, "Informe startSeconds e endSeconds, ou words.");
            if (start < 0 || end <= start) return Fail(field, "O fim precisa vir depois do início, e o início não pode ser negativo.");
            if (end > duration) return Fail($"{field}.endSeconds", $"O original termina em {duration:0.###} s.");
            return (start, end, null);

            (decimal, decimal, WordRange?)? Fail(string where, string message) { Problem(where, message); return null; }
        }

        /// <summary>The music of the clip, with the asset under the index of its operation, or null when there is none.</summary>
        private Dictionary<int, SequenceMusicAsset>? Music(long length)
        {
            if (montage.Music is not { } music) return null;
            if (music is not { AssetId: { } asset, GainDb: { } gain })
            {
                Problem("music", "Informe assetId, de uma música do acervo do projeto, e gainDb, a mudança no volume dela.");
                return null;
            }
            var (from, to) = (Frame(music.StartSeconds ?? 0), music.EndSeconds is { } end ? Frame(end) : length);
            if (from < 0 || to <= from || to > length)
            {
                Problem("music", FormattableString.Invariant($"A música precisa caber no clipe pronto, que dura {length / 30d:0.###} s, com o fim depois do início."));
                return null;
            }
            if (music.DuckDb is not null && hasAudio && context.Transcript is null)
            {
                Problem("music.duckDb", "A redução sob a fala segue as palavras: informe transcript, ou tire duckDb e fique com o volume de gainDb.");
                return null;
            }
            var place = operations.Count;
            Add("music", new PutMusic(asset, from, to, gain, music.FromSeconds ?? 0, music.FadeInFrames ?? 0, music.FadeOutFrames ?? 0,
                music.DuckDb, music.Loop ?? false));
            return context.Music is { } found ? new() { [place] = found } : [];
        }

        /// <summary>The transcript of a segment. A piece cut by seconds and without captions has none, except when the music follows its
        /// words: the whole document already says which transcript that is.</summary>
        private SequenceTranscript? Pin(WordRange? selection) => selection is not null
            ? new(selection.TranscriptRevisionId, selection.ContentHash, null, null, null)
            : montage.Music?.DuckDb is not null && context.Transcript is { } transcript ? new(transcript.RevisionId, transcript.ContentHash, null, null, null) : null;

        private static long Frame(decimal seconds) => seconds is < -1 or > 1_000_000 ? -1 :
            (long)decimal.Round(seconds * SequenceProjection.FrameRate.Numerator, MidpointRounding.AwayFromZero);

        /// <summary>Volume and voice of the clip, in one operation: mix-track replaces the whole mix of the track.</summary>
        private void Sound()
        {
            var gain = montage.Volume?.GainDb;
            // Here «no part» only repeats what an absent field says, so it leaves no trace in the document.
            var voice = montage.Voice is { IsOn: true } on ? on : null;
            if (voice is not null && !hasAudio) SilentVoice("voice");
            var holds = Holds("voice", () => SequenceVoice.Validate(voice));
            if (hasAudio && gain is { } level) holds &= Holds("volume.gainDb", () => SequenceFinishing.Validate(new TrackMix(level)));
            if (!holds || !hasAudio || gain is null && voice is null) return;
            Add(gain is null ? "voice" : "volume.gainDb", new SetTrackMix("audio", new TrackMix(gain ?? 0, Voice: voice)));
        }

        private void SilentVoice(string field) =>
            notes.Add(new("voice-without-sound", field, "O tratamento de voz não foi usado: aqui não há som para tratar."));

        private void Loudness()
        {
            if (montage.Volume?.Loudness is { } loudness)
                Holds("volume.loudness", () => SequenceFinishing.Validate(loudness));
        }

        private static AudioFinish Gain(double gain) => new(new Dictionary<string, FinishKey[]> { ["gain"] = [new(0, gain)] });

        private static string Label(MontageSegment segment, int index, string part)
        {
            var name = string.IsNullOrWhiteSpace(segment.Label) ? $"Trecho {index + 1}" : segment.Label;
            return part switch
            {
                "top" => $"{name} (em cima)", "bottom" => $"{name} (embaixo)", "camera" => $"{name} (câmera)", "game" => $"{name} (jogo)",
                "left" => $"{name} (à esquerda)", "right" => $"{name} (à direita)", _ => name
            };
        }

        private void Add(string field, AssemblyOperation operation) { operations.Add(operation); fields.Add(field); }

        private void Problem(string field, string message) => problems.Add(new(field, message));

        /// <summary>Runs one of the existing validators and keeps its words under the field that broke it.</summary>
        private bool Holds(string field, Action validate)
        {
            try { validate(); return true; }
            catch (ArgumentException error) { Problem(field, error.Message); return false; }
        }
    }
}
