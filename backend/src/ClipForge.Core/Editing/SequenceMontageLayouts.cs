namespace ClipForge.Core.Editing;

// What each part of the screen shows.
public static partial class SequenceMontage
{
    private sealed partial class Compiler
    {
        private sealed record Layer(string Part, string Field, VideoFinish? Finish);

        /// <summary>A part of the screen: a strip across the vertical canvas, or a column down the horizontal one.</summary>
        /// <param name="Start">Its distance from the top, or from the left.</param>
        private readonly record struct Strip(int Start, int Size);

        private readonly bool wide = SequenceHorizontal.Is(context.Format);
        private readonly int pictureWidth = context.Original?.Width ?? context.Width;
        private readonly int pictureHeight = context.Original?.Height ?? context.Height;
        private double AspectOf(Strip strip) => wide ? (double)strip.Size / geometry.Height : (double)geometry.Width / strip.Size;

        private Layer[] Layers(MontageLayout? layout, string field, Cut cut)
        {
            // Without a layout the segment keeps what an inserted original has always had: the whole picture over its own blur. In the
            // horizontal it is what the sequence chose for the original (SequenceHorizontalPicture.Base).
            if (layout is null) return [new("picture", field, null)];
            Allowed(layout, field);
            switch (layout.Kind)
            {
                case FitLayout:
                    if (layout.Background is not ("blur" or "black")) Problem($"{field}.background", "Escolha blur ou black.");
                    // An absent background is the blur in the vertical. Here it would be a bar that nobody asked for.
                    if (wide && layout.Background is null) Problem($"{field}.background", "Diga o que aparece em volta da imagem na tela deitada: blur ou black.");
                    return [new("picture", field, new(Background: layout.Background ?? "blur"))];
                case FullLayout:
                    var framing = layout.View is null ? null
                        : Frame(layout.View, $"{field}.view", geometry.Aspect, cut);
                    return [new("picture", $"{field}.view", new("fill", "black", Framing: framing))];
                case SplitLayout:
                    if ((wide ? Parts(layout.DividerX, layout.Gap, field, "dividerX") : Parts(layout.DividerY, layout.Gap, field, "dividerY")) is not { } split) return [];
                    return wide ? [Part("left", layout.Left, split.First, "black"), Part("right", layout.Right, split.Second, "transparent")]
                        : [Part("top", layout.Top, split.First, "black"), Part("bottom", layout.Bottom, split.Second, "transparent")];
                case CameraLayout:
                    if (wide && layout.CameraSide is not ("left" or "right")) { Problem($"{field}.cameraSide", "Diga de que lado a câmera fica: left ou right."); return []; }
                    var after = layout.CameraSide == "right";
                    // The divider is measured from the side the camera is on.
                    var place = after ? geometry.Width - layout.CameraWidth : layout.CameraWidth;
                    if ((wide ? Parts(place, layout.Gap, field, "cameraWidth") : Parts(layout.CameraHeight, layout.Gap, field, "cameraHeight")) is not { } parts) return [];
                    var (ofCamera, ofGame) = after ? (parts.Second, parts.First) : (parts.First, parts.Second);
                    var camera = Camera(layout, field, AspectOf(ofCamera));
                    var game = Part("game", layout.Game, ofGame, "transparent");
                    if (camera is not null && game.Finish?.Framing is { } window && layout.AllowCameraInGame != true)
                        KeepCameraOut(window, layout.Camera!, cut.Length, $"{field}.game");
                    return [new("camera", $"{field}.camera", camera is null ? null : Placed(camera, ofCamera, "black")), game];
                default:
                    Problem($"{field}.kind", $"Escolha {string.Join(", ", Layouts)}.");
                    return [];
            }

            Layer Part(string part, MontageView? view, Strip strip, string background)
            {
                var name = $"{field}.{part}";
                if (view is null) { Problem(name, "Diga o que mostrar nesta parte da tela: points com seconds, x e y."); return new(part, name, null); }
                var framing = Frame(view, name, AspectOf(strip), cut);
                return new(part, name, framing is null ? null : Placed(framing, strip, background));
            }
        }

        /// <summary>The window fills the whole breadth of its part, so only the position along the division has to be written.</summary>
        private VideoFinish Placed(SourceFraming framing, Strip strip, string background) =>
            new(Background: background, Framing: framing, Keys: new Dictionary<string, FinishKey[]>
                { [wide ? "x" : "y"] = [new(0, strip.Start + strip.Size / 2d - (wide ? geometry.Width : geometry.Height) / 2d)] });

        private (Strip First, Strip Second)? Parts(int? divider, int? gap, string field, string name)
        {
            var space = gap ?? 0;
            var (whole, least) = wide ? (geometry.Width, MinPartWidth) : (geometry.Height, MinPartHeight);
            // Parts of even height sit on whole pixels; the gap is the black of the canvas showing between them.
            if (space is < 0 or > MaxGap || space % 4 != 0)
            {
                Problem($"{field}.gap", $"Use um múltiplo de 4, de 0 a {MaxGap} pixels.");
                return null;
            }
            if (divider is not { } at || at % 2 != 0 || at - space / 2 < least || whole - at - space / 2 < least)
            {
                Problem($"{field}.{name}", wide ? $"Informe a largura em pixels da tela de {whole}, um número par que deixe {least} de cada lado."
                    : $"Informe a altura da divisa em pixels do vídeo de {whole}, um número par que deixe {least} de cada lado.");
                return null;
            }
            return (new(0, at - space / 2), new(at + space / 2, whole - at - space / 2));
        }

        private SourceFraming? Frame(MontageView view, string field, double aspect, Cut cut)
        {
            var (start, end, length) = (cut.AskedStart, cut.AskedEnd, cut.Length);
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
                // The frame where the picture of that instant comes in.
                var frame = Math.Max(0, SequenceSeams.FrameOf(seconds, cut.Start));
                if (points.Count != 0 && seconds > view.Points[i - 1]!.Seconds)
                {
                    // Of the points before the first frame, which a seam took, only the last one says what the window shows.
                    if (seconds <= cut.Start) points.Clear();
                    // The picture of that instant is not in this segment, and a window that waits for it would jump over the one before.
                    else if (frame >= length && points[^1].Curve == "hold") continue;
                    // The end is the last visible frame, and the point one frame before it may already be there.
                    else if (frame >= length && points[^1].Frame == length - 1 && seconds - view.Points[i - 1]!.Seconds >= SequenceSeams.Frame - .001m &&
                        length - 2 > (points.Count == 1 ? -1 : points[^2].Frame)) points[^1] = points[^1] with { Frame = length - 2 };
                }
                frame = Math.Min(length - 1, frame);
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
        private SourceFraming? Camera(MontageLayout layout, string field, double aspect)
        {
            if (layout.Camera is not { X: { } x, Y: { } y, Width: { } width, Height: { } tall } ||
                !new[] { x, y, width, tall }.All(double.IsFinite) || x < 0 || y < 0 || width <= 0 || tall <= 0 || x + width > 1.000001 || y + tall > 1.000001)
            {
                Problem($"{field}.camera", "Informe x, y, width e height do quadro da câmera em fração da imagem (0 a 1).");
                return null;
            }
            if (!KnowsPicture(field)) return null;
            var boxWidth = width * pictureWidth;
            var boxHeight = tall * pictureHeight;
            var window = Math.Min(boxWidth, boxHeight * aspect);
            var largest = Math.Min(pictureWidth, pictureHeight * aspect);
            if (layout.FaceX is { } face && (face < x || face > x + width))
            {
                Problem($"{field}.faceX", "O rosto precisa estar dentro do quadro da câmera, em fração da largura da imagem.");
                return null;
            }
            var half = window / pictureWidth / 2;
            var centre = Math.Clamp(layout.FaceX ?? x + width / 2, x + half, Math.Max(x + half, x + width - half));
            var framing = new SourceFraming([new(0, centre, y + tall / 2)], window / largest, aspect);
            if (window / largest >= SequenceFraming.MinSize) return framing;
            Problem($"{field}.camera", "O quadro da câmera é pequeno demais para ampliar. Marque uma área maior.");
            return null;
        }

        private void KeepCameraOut(SourceFraming game, MontageRect camera, long length, string field)
        {
            var (left, top) = (camera.X!.Value * pictureWidth, camera.Y!.Value * pictureHeight);
            var (right, bottom) = (left + camera.Width!.Value * pictureWidth, top + camera.Height!.Value * pictureHeight);
            // One pixel of tolerance: a window that touches the camera's edge does not show it.
            for (var frame = 0L; frame < (game.Points.Length == 1 ? 1 : length); frame++)
            {
                var window = SequenceFraming.Window(game, frame, pictureWidth, pictureHeight);
                if (window.Left + window.Width <= left + 1 || window.Left >= right - 1 ||
                    window.Top + window.Height <= top + 1 || window.Top >= bottom - 1) continue;
                Problem(field, FormattableString.Invariant($"A câmera apareceria repetida no jogo aos {frame / 30d:0.0} s deste trecho. ") +
                    "Afaste o centro da janela, diminua size ou mande allowCameraInGame: true.");
                return;
            }
        }

        private bool KnowsPicture(string field)
        {
            if (pictureWidth > 0 && pictureHeight > 0) return true;
            Problem(field, "O projeto não guarda o tamanho da imagem, necessário para este layout. Importe o vídeo de novo.");
            return false;
        }

        /// <summary>Members of another layout are an error: ignoring them would hide a decision of whoever wrote the document.</summary>
        private void Allowed(MontageLayout layout, string field)
        {
            var allowed = layout.Kind switch
            {
                FitLayout => new[] { "background" }, FullLayout => ["view"],
                SplitLayout => wide ? ["left", "right", "dividerX", "gap"] : ["top", "bottom", "dividerY", "gap"],
                CameraLayout => wide ? ["camera", "faceX", "cameraWidth", "cameraSide", "game", "gap", "allowCameraInGame"]
                    : ["camera", "faceX", "cameraHeight", "game", "gap", "allowCameraInGame"], _ => null
            };
            if (allowed is null) return;
            foreach (var (name, present) in new (string, bool)[]
            {
                ("background", layout.Background is not null), ("view", layout.View is not null), ("top", layout.Top is not null),
                ("bottom", layout.Bottom is not null), ("dividerY", layout.DividerY is not null), ("gap", layout.Gap is not null),
                ("camera", layout.Camera is not null), ("faceX", layout.FaceX is not null), ("cameraHeight", layout.CameraHeight is not null),
                ("game", layout.Game is not null), ("allowCameraInGame", layout.AllowCameraInGame is not null),
                ("left", layout.Left is not null), ("right", layout.Right is not null), ("dividerX", layout.DividerX is not null),
                ("cameraWidth", layout.CameraWidth is not null), ("cameraSide", layout.CameraSide is not null)
            })
                if (present && !allowed.Contains(name)) Problem($"{field}.{name}", $"O layout {layout.Kind} não usa este campo{(wide ? " na tela deitada" : "")}. Aceitos: {string.Join(", ", allowed)}.");
        }
    }
}
