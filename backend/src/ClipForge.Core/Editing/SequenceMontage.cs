using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Serialization;

namespace ClipForge.Core.Editing;

/// <summary>
/// A whole vertical clip in one document (docs/index.html#montagem-clipe). Every time is in seconds: cuts and framing points on
/// the clock of the original, titles and music on the clock of the finished clip. Members are nullable on purpose: a missing value has to
/// reach <see cref="SequenceMontage.Compile"/>, which names the field and says what to write in it. A member added later is left
/// out when absent: the saved hash of a request covers its JSON, and the same old request has to be recognised again.
/// </summary>
/// <param name="Voice">Treatment of the whole clip, kept in the audio track. A segment with its own does not follow it.</param>
/// <param name="Music">One authorized track under the speech. Without it the clip has only the sound of the recording.</param>
public sealed record ClipMontage(string? Contract, int? Version, Guid? RequestId, Guid? ExpectedCurrentRevisionId, string? Name,
    MontageSource? Source, MontageTranscript? Transcript, MontageSegment?[]? Segments, MontageCaptions? Captions,
    MontageTitle?[]? Titles, MontageVolume? Volume,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] VoiceFinish? Voice = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] MontageMusic? Music = null);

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

/// <summary>Which members apply depends on <see cref="Kind"/>; the others are refused instead of ignored.</summary>
public sealed record MontageLayout(string? Kind, string? Background, MontageView? View, MontageView? Top, MontageView? Bottom,
    int? DividerY, int? Gap, MontageRect? Camera, double? FaceX, int? CameraHeight, MontageView? Game, bool? AllowCameraInGame);

/// <summary>The window cut out of the original. Its proportion comes from the layout; more than one point makes it travel.</summary>
public sealed record MontageView(MontagePoint?[]? Points, double? Size);
public sealed record MontagePoint(decimal? Seconds, double? X, double? Y, string? Curve);
public sealed record MontageRect(double? X, double? Y, double? Width, double? Height);

public sealed record MontageCaptions(int? MaxWords, FinishType? Style, CaptionHighlight? Highlight, MontageWordText?[]? Replace);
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

public sealed record MontageProblem(string Field, string Message);
public sealed record MontageNote(string Code, string Field, string Message);
public sealed record MontagePiece(int Index, string? Label, decimal StartSeconds, decimal EndSeconds, long StartFrame, long EndFrame,
    IReadOnlyList<Guid> SegmentIds, int Words);

public sealed class MontageException(IReadOnlyList<MontageProblem> problems)
    : Exception(string.Join(" ", problems.Select(problem => $"{problem.Field}: {problem.Message}")))
{
    public IReadOnlyList<MontageProblem> Problems { get; } = problems;
    public MontageException(string field, string message) : this([new(field, message)]) { }
}

/// <summary>What the compiler needs to know about the project. Width and height are those of the picture, in pixels.</summary>
public sealed record MontageContext(Guid SequenceId, SequenceSource Source, int Width, int Height, AssemblyTranscript? Transcript,
    SequenceMusicAsset? Music = null);

public sealed record MontageResult(SequenceDocument Document, IReadOnlyList<MontagePiece> Segments, IReadOnlyList<MontageNote> Notes);

/// <summary>Turns a <see cref="ClipMontage"/> into the operations people already use and applies them to an empty sequence. It
/// draws nothing: every layout is a combination of tracks, source framing and position that the operations can also write.</summary>
public static class SequenceMontage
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
    private const int CanvasWidth = 1080;
    private const int CanvasHeight = 1920;
    // The widest window a source framing accepts, on the full width of the canvas.
    public const int MinPartHeight = (int)(CanvasWidth / SequenceFraming.MaxAspect);
    public static IReadOnlyList<string> Layouts { get; } = Array.AsReadOnly(new[] { FitLayout, FullLayout, SplitLayout, CameraLayout });

    public static MontageResult Compile(ClipMontage montage, MontageContext context, CancellationToken ct = default) =>
        new Compiler(montage, context).Run(ct);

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

    private sealed class Compiler(ClipMontage montage, MontageContext context)
    {
        private readonly List<MontageProblem> problems = [];
        private readonly List<MontageNote> notes = [];
        private readonly List<AssemblyOperation> operations = [];
        private readonly List<string> fields = [];
        private readonly Dictionary<int, AssemblySegment> insertions = [];
        private readonly Dictionary<int, AssemblyTranscript> transcripts = [];
        private readonly Dictionary<int, string> replacements = [];
        private readonly HashSet<int> usedReplacements = [];
        private readonly decimal duration = context.Source.DurationMicroseconds / 1_000_000m;
        private readonly bool hasAudio = context.Source.Streams.Any(stream => stream.Kind == "audio");
        private readonly Guid requestId = montage.RequestId ?? Guid.Empty;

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
            Sound();
            // With a broken segment the length of the clip is unknown, and a title error would only repeat that.
            if (problems.Count == 0) Titles(cursor);
            var music = problems.Count == 0 ? Music(cursor) : null;
            foreach (var word in replacements.Keys.Except(usedReplacements).Order())
                notes.Add(new("replacement-unused", "captions.replace", $"A palavra {word} não aparece em nenhum trecho legendado."));
            if (problems.Count != 0) throw new MontageException(problems);

            var empty = new SequenceAssembly(0, SequenceAssembler.DefaultTracks, [], Loudness: montage.Volume?.Loudness);
            var basis = SequenceProjection.Build(context.SequenceId, montage.Name!, context.Source,
                [new(context.SequenceId, null, null, context.Source.FileName, 0, duration, null, [])]);
            try
            {
                var assembly = SequenceAssembler.Apply(empty, operations, hasAudio, insertions, transcripts, ct,
                    musicAssets: music);
                return new(SequenceAssembler.Project(basis, montage.Name!, assembly), pieces, notes);
            }
            catch (AssemblyOperationException error) { throw new MontageException(fields[error.Index], error.Message); }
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
            if (Range(segment, field) is not { } range) return null;
            var (start, end, selection) = range;
            var length = SequenceProjection.AssemblyUnits(SequenceProjection.FrameRate, end - start);
            var before = problems.Count;
            var layers = Layers(segment.Layout, $"{field}.layout", start, end, length);
            Captions(segment.Captions, $"{field}.captions");
            var volume = segment.Volume;
            var fadeIn = volume?.FadeInFrames ?? 0;
            var fadeOut = volume?.FadeOutFrames ?? 0;
            if (fadeIn < 0 || fadeOut < 0 || fadeIn + fadeOut > length)
                Problem($"{field}.volume", $"As duas emendas de som precisam caber nos {length} quadros do trecho.");
            if (volume?.GainDb is { } gain) Holds($"{field}.volume.gainDb", () => SequenceFinishing.Validate(Gain(gain), length));
            Holds($"{field}.voice", () => SequenceVoice.Validate(segment.Voice));
            if (problems.Count != before) return null;

            var ids = layers.Select(layer => IdFor(requestId, $"segment:{index}:{layer.Part}")).ToArray();
            var sound = hasAudio && volume?.Muted != true;
            for (var i = 0; i < layers.Length; i++)
            {
                var layer = layers[i];
                insertions[operations.Count] = new(new(ids[i], null, null, Label(segment, index, layer.Part), start, end,
                        Pin(selection), []),
                    atFrame, new(i == 0 ? "video" : SecondTrackId), i == 0 && sound ? new("audio") : null, true, selection);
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
            var words = Speech(segment, field, ids[0], start, end);
            return new(index, segment.Label, start, end, atFrame, atFrame + length, ids, words);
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

        private sealed record Layer(string Part, string Field, VideoFinish? Finish);

        private Layer[] Layers(MontageLayout? layout, string field, decimal start, decimal end, long length)
        {
            // Without a layout the segment keeps what an inserted original has always had: the whole picture over its own blur.
            if (layout is null) return [new("picture", field, null)];
            Allowed(layout, field);
            switch (layout.Kind)
            {
                case FitLayout:
                    if (layout.Background is not ("blur" or "black")) Problem($"{field}.background", "Escolha blur ou black.");
                    return [new("picture", field, new(Background: layout.Background ?? "blur"))];
                case FullLayout:
                    var framing = layout.View is null ? null
                        : Frame(layout.View, $"{field}.view", SequenceFraming.CanvasAspect, start, end, length);
                    return [new("picture", $"{field}.view", new("fill", "black", Framing: framing))];
                case SplitLayout:
                    if (Parts(layout.DividerY, layout.Gap, field, "dividerY") is not { } split) return [];
                    return
                    [
                        Part("top", layout.Top, split.Top, 0, "black"),
                        Part("bottom", layout.Bottom, split.Bottom, CanvasHeight - split.Bottom, "transparent")
                    ];
                case CameraLayout:
                    if (Parts(layout.CameraHeight, layout.Gap, field, "cameraHeight") is not { } parts) return [];
                    var camera = Camera(layout, field, parts.Top);
                    var game = Part("game", layout.Game, parts.Bottom, CanvasHeight - parts.Bottom, "transparent");
                    if (camera is not null && game.Finish?.Framing is { } window && layout.AllowCameraInGame != true)
                        KeepCameraOut(window, layout.Camera!, length, $"{field}.game");
                    return [new("camera", $"{field}.camera", camera is null ? null : Placed(camera, parts.Top, 0, "black")), game];
                default:
                    Problem($"{field}.kind", $"Escolha {string.Join(", ", Layouts)}.");
                    return [];
            }

            Layer Part(string part, MontageView? view, int height, int top, string background)
            {
                var name = $"{field}.{part}";
                if (view is null) { Problem(name, "Diga o que mostrar nesta parte da tela: points com seconds, x e y."); return new(part, name, null); }
                var framing = Frame(view, name, (double)CanvasWidth / height, start, end, length);
                return new(part, name, framing is null ? null : Placed(framing, height, top, background));
            }
        }

        /// <summary>The window fills the whole width of its part, so only the vertical position has to be written.</summary>
        private static VideoFinish Placed(SourceFraming framing, int height, int top, string background) =>
            new(Background: background, Framing: framing, Keys: new Dictionary<string, FinishKey[]>
                { ["y"] = [new(0, top + height / 2d - CanvasHeight / 2d)] });

        private (int Top, int Bottom)? Parts(int? divider, int? gap, string field, string name)
        {
            var space = gap ?? 0;
            // Parts of even height sit on whole pixels; the gap is the black of the canvas showing between them.
            if (space is < 0 or > MaxGap || space % 4 != 0)
            {
                Problem($"{field}.gap", $"Use um múltiplo de 4, de 0 a {MaxGap} pixels.");
                return null;
            }
            if (divider is not { } y || y % 2 != 0 || y - space / 2 < MinPartHeight || CanvasHeight - y - space / 2 < MinPartHeight)
            {
                Problem($"{field}.{name}", $"Informe a altura da divisa em pixels do vídeo de 1920, um número par que deixe {MinPartHeight} de cada lado.");
                return null;
            }
            return (y - space / 2, CanvasHeight - y - space / 2);
        }

        private SourceFraming? Frame(MontageView view, string field, double aspect, decimal start, decimal end, long length)
        {
            if (view.Points is not { Length: >= 1 and <= SequenceFraming.MaxPoints })
            {
                Problem($"{field}.points", $"Informe de 1 a {SequenceFraming.MaxPoints} pontos com seconds, x e y.");
                return null;
            }
            var before = problems.Count;
            var points = new List<FramingPoint>();
            for (var i = 0; i < view.Points.Length; i++)
            {
                var name = $"{field}.points[{i}]";
                if (view.Points[i] is not { X: { } x, Y: { } y } point) { Problem(name, "Informe x e y, o centro da janela em fração da imagem (0 a 1)."); continue; }
                // A window that stands still needs no time of its own.
                if (point.Seconds is null && view.Points.Length > 1) { Problem($"{name}.seconds", "Informe o segundo do original em que a janela chega aqui."); continue; }
                var seconds = point.Seconds ?? start;
                if (seconds < start || seconds > end)
                {
                    Problem($"{name}.seconds", FormattableString.Invariant($"O ponto precisa estar entre {start:0.###} e {end:0.###}, o tempo deste trecho no original."));
                    continue;
                }
                // The exact end of the segment means its last visible frame.
                var frame = Math.Min(length - 1, (long)decimal.Round(SequenceProjection.FrameRate.Numerator * (seconds - start), MidpointRounding.AwayFromZero));
                if (points.Count != 0 && frame <= points[^1].Frame)
                {
                    Problem($"{name}.seconds", "Os pontos vão em ordem de tempo, com ao menos um quadro (1/30 s) entre eles.");
                    continue;
                }
                points.Add(new(frame, x, y, point.Curve ?? "linear"));
            }
            if (problems.Count != before) return null;
            var framing = new SourceFraming(points.ToArray(), view.Size ?? 1, aspect);
            return Holds(field, () => SequenceFraming.Validate(framing, length)) ? framing : null;
        }

        /// <summary>The largest window with the proportion of the part that fits inside the camera's rectangle.</summary>
        private SourceFraming? Camera(MontageLayout layout, string field, int height)
        {
            if (layout.Camera is not { X: { } x, Y: { } y, Width: { } width, Height: { } tall } ||
                !new[] { x, y, width, tall }.All(double.IsFinite) || x < 0 || y < 0 || width <= 0 || tall <= 0 || x + width > 1.000001 || y + tall > 1.000001)
            {
                Problem($"{field}.camera", "Informe x, y, width e height do quadro da câmera em fração da imagem (0 a 1).");
                return null;
            }
            if (!KnowsPicture(field)) return null;
            var aspect = (double)CanvasWidth / height;
            var boxWidth = width * context.Width;
            var boxHeight = tall * context.Height;
            var window = Math.Min(boxWidth, boxHeight * aspect);
            var largest = Math.Min(context.Width, context.Height * aspect);
            if (layout.FaceX is { } face && (face < x || face > x + width))
            {
                Problem($"{field}.faceX", "O rosto precisa estar dentro do quadro da câmera, em fração da largura da imagem.");
                return null;
            }
            var half = window / context.Width / 2;
            var centre = Math.Clamp(layout.FaceX ?? x + width / 2, x + half, Math.Max(x + half, x + width - half));
            var framing = new SourceFraming([new(0, centre, y + tall / 2)], window / largest, aspect);
            if (window / largest >= SequenceFraming.MinSize) return framing;
            Problem($"{field}.camera", "O quadro da câmera é pequeno demais para ampliar. Marque uma área maior.");
            return null;
        }

        private void KeepCameraOut(SourceFraming game, MontageRect camera, long length, string field)
        {
            var (left, top) = (camera.X!.Value * context.Width, camera.Y!.Value * context.Height);
            var (right, bottom) = (left + camera.Width!.Value * context.Width, top + camera.Height!.Value * context.Height);
            // One pixel of tolerance: a window that touches the camera's edge does not show it.
            for (var frame = 0L; frame < (game.Points.Length == 1 ? 1 : length); frame++)
            {
                var window = SequenceFraming.Window(game, frame, context.Width, context.Height);
                if (window.Left + window.Width <= left + 1 || window.Left >= right - 1 ||
                    window.Top + window.Height <= top + 1 || window.Top >= bottom - 1) continue;
                Problem(field, FormattableString.Invariant($"A câmera apareceria repetida no jogo aos {frame / 30d:0.0} s deste trecho. ") +
                    "Afaste o centro da janela, diminua size ou mande allowCameraInGame: true.");
                return;
            }
        }

        private bool KnowsPicture(string field)
        {
            if (context is { Width: > 0, Height: > 0 }) return true;
            Problem(field, "O projeto não guarda o tamanho da imagem, necessário para este layout. Importe o vídeo de novo.");
            return false;
        }

        /// <summary>Members of another layout are an error: ignoring them would hide a decision of whoever wrote the document.</summary>
        private void Allowed(MontageLayout layout, string field)
        {
            var allowed = layout.Kind switch
            {
                FitLayout => new[] { "background" }, FullLayout => ["view"], SplitLayout => ["top", "bottom", "dividerY", "gap"],
                CameraLayout => ["camera", "faceX", "cameraHeight", "game", "gap", "allowCameraInGame"], _ => null
            };
            if (allowed is null) return;
            foreach (var (name, present) in new (string, bool)[]
            {
                ("background", layout.Background is not null), ("view", layout.View is not null), ("top", layout.Top is not null),
                ("bottom", layout.Bottom is not null), ("dividerY", layout.DividerY is not null), ("gap", layout.Gap is not null),
                ("camera", layout.Camera is not null), ("faceX", layout.FaceX is not null), ("cameraHeight", layout.CameraHeight is not null),
                ("game", layout.Game is not null), ("allowCameraInGame", layout.AllowCameraInGame is not null)
            })
                if (present && !allowed.Contains(name)) Problem($"{field}.{name}", $"O layout {layout.Kind} não usa este campo. Aceitos: {string.Join(", ", allowed)}.");
        }

        private int Speech(MontageSegment segment, string field, Guid id, decimal start, decimal end)
        {
            var own = segment.Captions;
            if (montage.Captions is not { } common)
            {
                if (own is not null) Problem($"{field}.captions", "Descreva a legenda em captions, no documento, antes de mudar um trecho.");
                return 0;
            }
            if (context.Transcript is not { } transcript)
            {
                if (montage.Transcript is null && !problems.Any(problem => problem.Field == "transcript"))
                    Problem("transcript", "A legenda exige a transcrição: o tempo de cada palavra vem dela.");
                return 0;
            }
            var spoken = transcript.Words.Where(word => word.StartSeconds >= start && word.EndSeconds <= end).ToArray();
            if (own?.Enabled == false) return spoken.Length;
            // A cut through a word takes it out of the caption. A word the transcript only grazes says nothing worth a note.
            foreach (var word in transcript.Words.Where(word => word.StartSeconds < end && word.EndSeconds > end && end - word.StartSeconds >= .1m ||
                word.StartSeconds < start && word.EndSeconds > start && word.EndSeconds - start >= .1m))
                notes.Add(new("word-cut", field, FormattableString.Invariant(
                    $"O corte passa no meio de «{word.Text}» (palavra {word.Index}, de {word.StartSeconds} a {word.EndSeconds}), que fica sem legenda. ") +
                    "Mude o corte para incluir a palavra inteira, se ela deve aparecer."));
            if (spoken.Length == 0)
            {
                notes.Add(new("no-speech", field, "Não há palavras da transcrição neste trecho: ele fica sem legenda."));
                return 0;
            }
            var texts = spoken.Where(word => replacements.ContainsKey(word.Index)).Select(word => new CaptionWordText(word.Index, replacements[word.Index])).ToArray();
            usedReplacements.UnionWith(texts.Select(item => item.WordIndex));
            transcripts[operations.Count] = transcript;
            Add($"{field}.captions", new WordCaptions(id, transcript.RevisionId, transcript.ContentHash, own?.MaxWords ?? common.MaxWords ?? 0,
                Position: own?.Position, Texts: texts.Length == 0 ? null : texts));
            var style = own?.Style ?? common.Style;
            var highlight = own?.Highlight ?? common.Highlight;
            if (style is not null || highlight is not null)
                Add($"{field}.captions", new SetTextFinish(id, new(CaptionStyle: style, Highlight: highlight)));
            return spoken.Length;
        }

        private void Captions(MontageCaptions? captions, string field)
        {
            if (captions is null) return;
            if (captions.MaxWords is null) Problem($"{field}.maxWords", $"Diga quantas palavras aparecem por vez, de 1 a {SequenceWordCaptions.MaxWordsPerBlock}.");
            Check(captions.MaxWords, captions.Style, captions.Highlight, field);
        }

        private void Captions(MontageSegmentCaptions? captions, string field)
        {
            if (captions is null) return;
            Check(captions.MaxWords, captions.Style, captions.Highlight, field);
            if (captions.Position is { } position && (position.X is not (>= 0 and <= CanvasWidth) || position.Y is not (>= 0 and <= CanvasHeight)))
                Problem($"{field}.position", $"A posição fica no quadro de {CanvasWidth} × {CanvasHeight}.");
        }

        private void Check(int? maxWords, FinishType? style, CaptionHighlight? highlight, string field)
        {
            if (maxWords is < 1 or > SequenceWordCaptions.MaxWordsPerBlock)
                Problem($"{field}.maxWords", $"Use de 1 a {SequenceWordCaptions.MaxWordsPerBlock} palavras por vez.");
            if (style is not null) Holds($"{field}.style", () => SequenceFinishing.Validate(style));
            if (highlight is not null) Holds($"{field}.highlight", () => SequenceWordCaptions.Validate(highlight));
        }

        private void ReadReplacements()
        {
            for (var i = 0; i < (montage.Captions?.Replace?.Length ?? 0); i++)
            {
                var field = $"captions.replace[{i}]";
                if (montage.Captions!.Replace![i] is not { Word: { } word, Text: { } text }) { Problem(field, "Informe word, o índice na transcrição, e text."); continue; }
                if (context.Transcript is { } transcript && (word < 0 || word >= transcript.Words.Count))
                    Problem($"{field}.word", $"A transcrição tem palavras de 0 a {transcript.Words.Count - 1}.");
                else if (!Holds($"{field}.text", () => SequenceWordCaptions.ValidateText(text))) continue;
                else if (!replacements.TryAdd(word, text)) Problem($"{field}.word", "Esta palavra já foi trocada em outro item.");
            }
        }

        private void Titles(long length)
        {
            for (var i = 0; i < (montage.Titles?.Length ?? 0); i++)
            {
                var field = $"titles[{i}]";
                if (montage.Titles![i] is not { Text: { } text, StartSeconds: { } start, EndSeconds: { } end, Style: { } style } title)
                {
                    Problem(field, "Informe text, startSeconds, endSeconds e style.");
                    continue;
                }
                var from = Frame(start);
                var to = Frame(end);
                if (from < 0 || to <= from || to > length)
                {
                    Problem(field, FormattableString.Invariant($"O título precisa caber no clipe pronto, que dura {length / 30d:0.###} s, com o fim depois do início."));
                    continue;
                }
                if (Keys(title.Keys, $"{field}.keys", from, to) is not { } keys) continue;
                Add(field, new PutTitle(TitleId(requestId, i), text, from, to, style, title.LineColors,
                    title.FadeInFrames ?? 0, title.FadeOutFrames ?? 0, keys.Count == 0 ? null : keys));
            }

            // Null when a point has a problem, already noted.
            Dictionary<string, FinishKey[]>? Keys(IReadOnlyDictionary<string, MontageKey?[]?>? keys, string field, long from, long to)
            {
                var result = new Dictionary<string, FinishKey[]>();
                var sound = problems.Count;
                foreach (var (name, points) in keys ?? new Dictionary<string, MontageKey?[]?>())
                {
                    var read = new List<FinishKey>();
                    for (var i = 0; i < (points?.Length ?? 0); i++)
                    {
                        if (points![i] is not { Seconds: { } seconds, Value: { } value } point) { Problem($"{field}.{name}[{i}]", "Informe seconds e value."); continue; }
                        // The exact end of the title counts as its last frame, as it does for a window.
                        var frame = Frame(seconds) is var at && at == to ? to - 1 : at;
                        if (frame < from || frame >= to) { Problem($"{field}.{name}[{i}].seconds", FormattableString.Invariant($"O ponto precisa ficar no tempo do título: de {from / 30d:0.###} a {to / 30d:0.###} s do clipe pronto.")); continue; }
                        read.Add(new(frame - from, value, point.Curve ?? "linear"));
                    }
                    result[name] = read.ToArray();
                }
                return problems.Count == sound ? result : null;
            }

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
                "top" => $"{name} (em cima)", "bottom" => $"{name} (embaixo)", "camera" => $"{name} (câmera)", "game" => $"{name} (jogo)", _ => name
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
