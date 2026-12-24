namespace ClipForge.Core.Editing;

// What each part of the screen shows.
public static partial class SequenceMontage
{
    private sealed partial class Compiler
    {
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
    }
}
