using System.Globalization;
using System.Text;
using ClipForge.Api.Data;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Sources;

/// <param name="Inside">Null when nobody looked for a face.</param>
public sealed record SourceShotLook(double Seconds, IReadOnlyList<ShotFace> Faces, int? Inside);

/// <param name="View">To paste in <c>view</c>, <c>top</c> or <c>bottom</c> of a layout of <c>clipforge.clip-montage</c>.</param>
/// <param name="Looks">The three pictures of the sheet: the first, the middle and the last frame of the shot.</param>
public sealed record SourceShot(int Number, double StartSeconds, double EndSeconds, string Message, MontageView View, IReadOnlyList<SourceShotLook> Looks);

/// <param name="Sheet">JPEG in base64: three pictures for each shot, with the proposed window drawn.</param>
public sealed record SourceShotMap(decimal FromSeconds, decimal ToSeconds, string Aspect, string? FacesProblem, IReadOnlyList<SourceShot> Shots, string Sheet);

/// <summary>Where the camera cuts in a stretch of the original, where the faces are and a window for each shot (docs/index.html#mapa-planos). It writes nothing and decides nothing.</summary>
public sealed class SourceShots(IDbContextFactory<AppDbContext> factory, IExternalProcessRunner runner, FaceFinder finder)
{
    /// <summary>The answer comes in the same request: some 3 to 5 s for 25 s of 1080p, and 8 s for 120.</summary>
    internal const int MaxSeconds = 120;
    internal const int CellsPerRow = 6;
    private readonly SemaphoreSlim slot = new(1, 1);

    public async Task<SourceShotMap> ReadAsync(Guid projectId, decimal from, decimal to, string? aspect, CancellationToken ct)
    {
        var shape = Aspect(aspect ??= "9:16");
        await using var db = await factory.CreateDbContextAsync(ct);
        var project = await db.Projects.AsNoTracking().SingleOrDefaultAsync(row => row.Id == projectId, ct) ?? throw new KeyNotFoundException(NotFoundSentences.NoProject);
        if (from < 0 || to > (decimal)project.DurationSeconds + .05m || to - from < .1m) throw new ArgumentException("from, to: use um intervalo dentro do vídeo, em segundos, com o fim depois do começo.");
        if (to - from > MaxSeconds) throw new ArgumentException($"from, to: o mapa de planos lê até {MaxSeconds} s por pedido. Divida o intervalo.");
        KeptSource.Of(project)?.Require(from, to);
        var work = Directory.CreateTempSubdirectory("clipforge-shots-").FullName;
        var mine = false;
        try
        {
            await slot.WaitAsync(ct);
            mine = true;
            var found = await finder.ShotsAsync(project.SourcePath, project.Fps, from, to, Path.Combine(work, "quadros.rgb"), work, ct);
            var shots = found.Shots.Select((shot, index) => Describe(found, shot, index + 1, shape)).ToArray();
            return new(from, to, aspect, found.Problem, shots, Convert.ToBase64String(await SheetAsync(found, shots, shape, work, ct)));
        }
        finally
        {
            if (mine) slot.Release();
            try { Directory.Delete(work, recursive: true); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
    }

    internal static double Aspect(string text) =>
        text.Split(':') is [var left, var right] && int.TryParse(left, NumberStyles.None, CultureInfo.InvariantCulture, out var width) &&
        int.TryParse(right, NumberStyles.None, CultureInfo.InvariantCulture, out var height) && width > 0 && height > 0 &&
        (double)width / height is >= SequenceFraming.MinAspect and <= SequenceFraming.MaxAspect and var shape ? shape
            : throw new ArgumentException("aspect: escreva largura:altura da parte da tela, como 9:16 ou 1080:608.");

    private static SourceShot Describe(FoundShots found, FoundShot shot, int number, double aspect)
    {
        var window = SequenceShotWindow.Propose(shot.Start, shot.Looks, found.Width, found.Height, aspect);
        var looked = found.Problem is null;
        return new(number, shot.Start, shot.End, looked ? Say(shot.Looks, window) : "Rosto não conferido. A janela proposta é só o centro da imagem.", new(window.Points.ToArray(), 1),
            new[] { 0, shot.Looks.Count / 2, shot.Looks.Count - 1 }.Select(at => new SourceShotLook(shot.Looks[at].Seconds, shot.Looks[at].Faces, looked ? window.Inside[at] : null)).ToArray());
    }

    private static string Say(IReadOnlyList<ShotLook> looks, ShotProposal window)
    {
        if (window.Seen == 0) return "Nenhum rosto encontrado. A janela proposta é só o centro da imagem.";
        var busiest = Enumerable.Range(0, looks.Count).MaxBy(index => looks[index].Faces.Count);
        var (most, inside) = (looks[busiest].Faces.Count, window.Inside[busiest]);
        var text = most == 1 ? "1 rosto" : string.Create(CultureInfo.GetCultureInfo("pt-BR"), $"Até {most} rostos ao mesmo tempo (aos {looks[busiest].Seconds:0.00} s: {inside} dentro da janela, {most - inside} fora)");
        text += window.Points.Count == 1 ? ". Janela parada" : ". A janela anda com a pessoa";
        text += window.Followed == window.Kept ? $", com o rosto principal inteiro sempre que foi achado ({window.Followed} de {looks.Count} quadros conferidos)."
            : $", mas corta o rosto principal em {window.Followed - window.Kept} das {window.Followed} vezes em que foi achado ({looks.Count} quadros conferidos).";
        return text;
    }

    /// <summary>What stays out of the window is darkened. libass draws the boxes and the time of each picture, which is one second of a film that nobody sees.</summary>
    private async Task<byte[]> SheetAsync(FoundShots found, SourceShot[] shots, double aspect, string work, CancellationToken ct)
    {
        var (width, height) = (found.PictureWidth, found.PictureHeight);
        var ass = new StringBuilder(FormattableString.Invariant($"[Script Info]\nScriptType: v4.00+\nPlayResX: {width}\nPlayResY: {height}\nWrapStyle: 2\n\n[V4+ Styles]\n"))
            .AppendLine("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")
            .AppendLine("Style: T,Arial,34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,4,0,7,10,10,6,1")
            .AppendLine("\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text");
        var cell = 0;
        foreach (var shot in shots)
        {
            var framing = new SourceFraming(shot.View.Points!.Select(point => new FramingPoint(Frame((double)point!.Seconds!), point.X!.Value, point.Y!.Value, point.Curve!)).ToArray(), 1, aspect);
            foreach (var look in shot.Looks)
            {
                var window = SequenceFraming.Window(framing, (look.Seconds - shot.StartSeconds) * 30, width, height);
                var (right, bottom) = (window.Left + window.Width, window.Top + window.Height);
                foreach (var (x, y, w, h) in new[] { (0, 0, window.Left, height), (right, 0, width - right, height), (window.Left, 0, window.Width, window.Top), (window.Left, bottom, window.Width, height - bottom) })
                    if (w >= 1 && h >= 1) Box(x, y, w, h, @"\bord0\1c&H000000&\1a&H60&");
                Box(window.Left + 1, window.Top + 1, window.Width - 2, window.Height - 2, @"\bord3\1a&HFF&\3c&H00D7FF&");
                foreach (var face in look.Faces) Box(face.X * width, face.Y * height, face.Width * width, face.Height * height, @"\bord2\1a&HFF&\3c&H50FF50&");
                Event($"{shot.Number} · {look.Seconds.ToString("0.00", CultureInfo.GetCultureInfo("pt-BR"))} s{(look.Inside is not null && look.Faces.Count == 0 ? " · sem rosto" : "")}", 1);
                cell++;
            }

            long Frame(double seconds) => (long)Math.Round((seconds - shot.StartSeconds) * 30);
        }
        await File.WriteAllTextAsync(Path.Combine(work, "folha.ass"), ass.ToString(), new UTF8Encoding(false), ct);
        var rows = (cell + CellsPerRow - 1) / CellsPerRow;
        try
        {
            await runner.RunAsync("ffmpeg", ["-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", $"{width}x{height}", "-r", "1", "-i", "quadros.rgb",
                "-vf", $"ass=folha.ass,scale={(width >= height ? "320:-2" : "-2:320")},tile={CellsPerRow}x{rows}:padding=4:margin=4", "-frames:v", "1", "-update", "1", "-q:v", "3", "folha.jpg"],
                ct, work, TimeSpan.FromMinutes(1));
            return await File.ReadAllBytesAsync(Path.Combine(work, "folha.jpg"), ct);
        }
        catch (Exception error) when (error is ProcessFailedException or FileNotFoundException) { throw new SequenceMediaException("Os planos foram achados, mas a folha de imagens não pôde ser desenhada."); }

        void Box(double x, double y, double w, double h, string look) =>
            Event(FormattableString.Invariant($@"{{\an7\pos(0,0)\shad0{look}\p1}}m {x:0} {y:0} l {x + w:0} {y:0} {x + w:0} {y + h:0} {x:0} {y + h:0}{{\p0}}"), 0);
        void Event(string text, int layer) => ass.AppendLine(FormattableString.Invariant($"Dialogue: {layer},{TimeSpan.FromSeconds(cell):h\\:mm\\:ss}.00,{TimeSpan.FromSeconds(cell + 1):h\\:mm\\:ss}.00,T,,0,0,0,,{text}"));
    }
}
