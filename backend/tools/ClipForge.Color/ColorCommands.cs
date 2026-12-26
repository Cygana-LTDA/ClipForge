using System.Globalization;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Color;

namespace ClipForge.Color;

/// <summary>
/// The colour of the Core for a program that is not the API (docs/index.html#cor-anuncio): the vertical ad builds without it, and may not have a second
/// account of the formulas. It reads a <c>clipforge.grade</c> and answers with the tables FFmpeg reads. JSON goes to the output and the reason
/// of a failure, in Portuguese, to the error output.
/// </summary>
public static class ColorCommands
{
    /// <summary>Of what the program answers. A caller that finds another one was written for another program.</summary>
    public const int Version = 1;
    public const int Ok = 0, Failed = 1, Refused = 2;

    private const string Usage = """
        Uso:
          ClipForge.Color capabilities
          ClipForge.Color validate AJUSTE.json
          ClipForge.Color tables AJUSTE.json --out PASTA [--part all|conversion|look]
                          [--frame N | --frames N:QUANTOS] [--luts PASTA]... [--later]
          ClipForge.Color match PEDIDO.json
          ClipForge.Color hint FFPROBE.json
        «-» no lugar do arquivo lê da entrada. --later descreve as tabelas de uma cor animada sem gravá-las.
        hint lê a resposta do ffprobe e diz se a gravação parece HDR ou Log.
        """;

    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull, Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        PropertyNameCaseInsensitive = false, UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase, allowIntegerValues: false) }
    };

    /// <returns><see cref="Ok"/>, <see cref="Refused"/> for a request or a grade that is wrong, <see cref="Failed"/> for a file or a disk that failed.</returns>
    public static int Run(IReadOnlyList<string> args, TextReader input, TextWriter output, TextWriter error)
    {
        try
        {
            object answer = args.Count == 0 ? throw new ArgumentException(Usage) : args[0] switch
            {
                "capabilities" when args.Count == 1 => new
                {
                    program = "clipforge.color", version = Version, grade = Grading.Capabilities(),
                    tables = new { still = "cube", moving = "gbrpf32le", maxMovingTables = ColorTables.MaxMoving, parts = Enum.GetValues<ColorPart>() }
                },
                "validate" when args.Count == 2 => Describe(ReadGrade(args[1], input)),
                "tables" when args.Count > 1 => Tables(args, input),
                "match" when args.Count == 2 => ShotRequests.Match(JsonSerializer.Deserialize<MatchRequest>(ReadText(args[1], input), Json)
                    ?? throw new ArgumentException("O pedido está vazio.")),
                "hint" when args.Count == 2 => Hint(ReadText(args[1], input)),
                _ => throw new ArgumentException(Usage)
            };
            output.WriteLine(JsonSerializer.Serialize(answer, Json));
            return Ok;
        }
        catch (ArgumentException problem) { return Say(Refused, problem.Message); }
        catch (JsonException problem) { return Say(Refused, $"O pedido não pôde ser lido, perto de {problem.Path ?? "$"}."); }
        catch (Exception problem) when (problem is IOException or UnauthorizedAccessException) { return Say(Failed, problem.Message); }

        int Say(int code, string message)
        {
            error.WriteLine(message);
            return code;
        }
    }

    /// <summary>What the Edição tells of a recording (<see cref="GradeSources.Detect"/>), with nothing when it has nothing to tell. Only the profiles a
    /// <c>log</c> layer converts are named.</summary>
    private static object Hint(string probe)
    {
        GradeSource source;
        try { source = GradeSourceReader.Read(probe); }
        catch (InvalidOperationException) { throw new ArgumentException("A resposta do ffprobe não é a que se esperava."); }
        var hint = GradeSources.Detect(source);
        return new
        {
            hint?.Type, hint?.Certain, hint?.Reason,
            profiles = hint?.Profiles.Select(GradeLogProfiles.Find).Where(profile => profile?.Decode is not null).Select(profile => new { profile!.Name, profile.Label })
        };
    }

    private static object Describe(GradeDocument grade) => new
    {
        valid = true, signature = Grading.Signature(grade), animated = Grading.IsAnimated(grade), acts = Grading.Acts(grade),
        conversion = ColorConversion.Of(grade), notices = GradeNotices.Conversions(grade)
    };

    private static ColorAnswer Tables(IReadOnlyList<string> args, TextReader input)
    {
        string? folder = null;
        var (part, clock, count, later) = (ColorPart.All, 0L, 1L, false);
        var luts = new List<string>();
        for (var index = 2; index < args.Count; index++)
        {
            string Next() => ++index < args.Count ? args[index] : throw new ArgumentException($"Falta o valor de {args[index - 1]}.\n{Usage}");
            switch (args[index])
            {
                case "--out": folder = Next(); break;
                case "--luts": luts.Add(Next()); break;
                case "--later": later = true; break;
                case "--part":
                    part = Next() switch { "all" => ColorPart.All, "conversion" => ColorPart.Conversion, "look" => ColorPart.Look,
                        var other => throw new ArgumentException($"--part {other}: use all, conversion ou look.") };
                    break;
                case "--frame": (clock, count) = (Whole(Next(), 0), 1); break;
                case "--frames":
                    if (Next().Split(':') is not [var from, var many]) throw new ArgumentException("--frames: use o primeiro quadro e quantos, como 30:120.");
                    (clock, count) = (Whole(from, 0), Whole(many, 1));
                    break;
                default: throw new ArgumentException($"Opção desconhecida: {args[index]}.\n{Usage}");
            }
        }
        if (folder is null) throw new ArgumentException($"Diga em --out a pasta das tabelas.\n{Usage}");
        return ColorTables.Make(ReadGrade(args[1], input), part, clock, count, new LutFolders(luts).Find, folder, later);
    }

    private static long Whole(string text, long least) => long.TryParse(text, NumberStyles.None, CultureInfo.InvariantCulture, out var number) && number >= least && number <= int.MaxValue
        ? number : throw new ArgumentException($"{text}: use um número inteiro de quadros, a partir de {least}.");

    private static GradeDocument ReadGrade(string file, TextReader input)
    {
        var grade = Grading.Read(ReadText(file, input));
        Grading.Validate(grade);
        GradeEffects.RequireColoursOnly(grade);
        return grade;
    }

    private static string ReadText(string file, TextReader input) => file == "-" ? input.ReadToEnd() : File.ReadAllText(file);
}
