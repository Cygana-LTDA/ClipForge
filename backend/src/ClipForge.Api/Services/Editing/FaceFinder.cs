using System.ComponentModel;
using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <param name="Problem">Why no face was looked for, in words for the person, or null. The rest of the answer is good anyway.</param>
internal sealed record FoundFaces(string? Problem, IReadOnlyList<IReadOnlyList<ShotFace>> Pictures);

/// <param name="PictureWidth">Size of each picture in the file with the first, the middle and the last one of every shot.</param>
internal sealed record FoundShots(string? Problem, int Width, int Height, int PictureWidth, int PictureHeight, IReadOnlyList<FoundShot> Shots);
internal sealed record FoundShot(double Start, double End, IReadOnlyList<ShotLook> Looks);

/// <summary>Runs <c>worker/reframing/shots.py</c>: where the camera cuts and where the faces are, by a small network on the CPU. It never downloads.</summary>
public sealed class FaceFinder(IExternalProcessRunner runner, IConfiguration? configuration = null, IWebHostEnvironment? environment = null)
{
    internal Task<FoundFaces> FacesAsync(string pictures, int width, int height, string work, CancellationToken ct) =>
        RunAsync(["faces", pictures, "--size", $"{width}x{height}"], work, TimeSpan.FromSeconds(30), root => new FoundFaces(Problem(root),
            root.GetProperty("pictures").EnumerateArray().Select(Faces).ToArray()), ct);

    /// <param name="fps">Of the recording when it was imported: a file that kept only some pieces no longer says it.</param>
    internal Task<FoundShots> ShotsAsync(string source, double fps, decimal from, decimal to, string pictures, string work, CancellationToken ct) =>
        RunAsync(["shots", source, "--from", Text(from), "--to", Text(to), "--fps", (fps > 0 ? fps : 30).ToString("0.####", CultureInfo.InvariantCulture), "--pictures", pictures], work, TimeSpan.FromMinutes(2), root => new FoundShots(Problem(root),
            root.GetProperty("width").GetInt32(), root.GetProperty("height").GetInt32(), root.GetProperty("pictureWidth").GetInt32(), root.GetProperty("pictureHeight").GetInt32(),
            root.GetProperty("shots").EnumerateArray().Select(shot => new FoundShot(shot.GetProperty("start").GetDouble(), shot.GetProperty("end").GetDouble(),
                shot.GetProperty("looks").EnumerateArray().Select(look => new ShotLook(look.GetProperty("seconds").GetDouble(), Faces(look.GetProperty("faces")))).ToArray())).ToArray()), ct);

    private async Task<T> RunAsync<T>(string[] arguments, string work, TimeSpan patience, Func<JsonElement, T> read, CancellationToken ct)
    {
        // The copy beside the API keeps the folders of the repository, because the files find each other by them (PersonCutter.Files).
        var script = Path.Combine(AppContext.BaseDirectory, "person", "worker", "reframing", "shots.py");
        try
        {
            var result = await runner.RunAsync(SequenceReviewRenderer.Python(configuration, environment), ["-B", script, .. arguments], ct, work, patience);
            using var said = JsonDocument.Parse(result.StandardOutput);
            return read(said.RootElement);
        }
        catch (Win32Exception) { throw new SequenceMediaException("O Python do ClipForge não abriu, e procurar cortes e rostos precisa dele. Rode a instalação de novo."); }
        catch (OperationCanceledException) when (!ct.IsCancellationRequested) { throw new SequenceMediaException("Procurar cortes e rostos passou do tempo-limite. Peça um intervalo menor."); }
        catch (Exception error) when (error is ProcessFailedException or JsonException or KeyNotFoundException or InvalidOperationException or FormatException or FileNotFoundException)
        {
            throw new SequenceMediaException("Não foi possível procurar cortes e rostos neste vídeo.");
        }
    }

    private static string? Problem(JsonElement root) => root.GetProperty("problem").GetString();

    private static ShotFace[] Faces(JsonElement list) => list.EnumerateArray().Select(face =>
    {
        // [sure, x, y, width, height]. The answer of another program is checked before it moves a window.
        var place = face.EnumerateArray().Skip(1).Select(value => value.GetDouble()).ToArray();
        return place.Length == 4 && place.All(value => value is >= 0 and <= 1) && place[2] > 0 && place[3] > 0
            ? new ShotFace(place[0], place[1], place[2], place[3]) : throw new FormatException("a face outside the picture");
    }).ToArray();

    private static string Text(decimal seconds) => seconds.ToString("0.####", CultureInfo.InvariantCulture);
}
