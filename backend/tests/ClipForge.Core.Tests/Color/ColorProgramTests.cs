using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Color;
using ClipForge.Core.Color;

namespace ClipForge.Core.Tests.Color;

/// <summary>The program the vertical ad asks for colour (docs/index.html#cor-anuncio), by its command line and without a process.</summary>
public sealed class ColorProgramTests : IDisposable
{
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-cor-").FullName;

    public void Dispose() => Directory.Delete(folder, recursive: true);

    private static (int Code, string Error, JsonElement Answer) Run(string input, params string[] args)
    {
        var (output, error) = (new StringWriter(), new StringWriter());
        var code = ColorCommands.Run(args, new StringReader(input), output, error);
        return (code, error.ToString(), code == 0 ? JsonDocument.Parse(output.ToString()).RootElement : default);
    }

    private JsonElement Tables(string grade, params string[] more)
    {
        var (code, error, answer) = Run(grade, ["tables", "-", "--out", folder, .. more]);
        Assert.True(code == 0, error);
        return answer;
    }

    private static string Grade(string layers) => $$"""{"version":1,"mathVersion":1,"layers":[{{layers}}]}""";

    private const string Light = """{"id":"luz","type":"adjust","values":{"exposure":0.4,"saturation":1.2}}""";
    private const string Rising = """{"id":"sobe","type":"adjust","keys":{"exposure":[{"frame":10,"value":0},{"frame":14,"value":1}]}}""";

    [Fact]
    public void Capabilities_are_those_of_the_core()
    {
        var (code, _, answer) = Run("", "capabilities");
        Assert.Equal((0, ColorCommands.Version), (code, answer.GetProperty("version").GetInt32()));
        Assert.Equal(Grading.Contract, answer.GetProperty("grade").GetProperty("contract").GetString());
    }

    [Theory]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[{"id":"a","type":"adjust","values":{"exposure":99}}]}""", "exposure")]
    [InlineData("""{"version":1,"mathVersion":9,"layers":[]}""", "versão 9")]
    [InlineData("nada", "clipforge.grade")]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[],"halation":{}}""", "não desenha halo (halation). Tire")]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[],"halation":{"enabled":false},"grain":{"enabled":true}}""", "não desenha grão de filme (grain). Tire")]
    [InlineData("""{"version":1,"mathVersion":1,"layers":[{"id":"rosto","type":"adjust","mask":{"parts":[{"id":"cor","type":"range"}]}}]}""", "não desenha máscara (mask), e a camada rosto")]
    public void A_wrong_grade_is_refused_in_portuguese(string grade, string says)
    {
        var (code, error, _) = Run(grade, "validate", "-");
        Assert.Equal(ColorCommands.Refused, code);
        Assert.Contains(says, error);
    }

    [Theory]
    [InlineData("""{"streams":[{"pix_fmt":"yuv422p10le"}],"format":{"tags":{"major_brand":"XAVC"}}}""", "log", "s-log3-cine,s-log3")]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p10le","tags":{"model":"DJI Mavic 3"}}]}""", "log", "d-log")]       // D-Log M has no formula: a layer does not convert it
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p10le","color_transfer":"arib-std-b67"}]}""", "hdr", "")]
    [InlineData("""{"streams":[{"pix_fmt":"yuv420p10le","color_transfer":"bt709"}]}""", null, null)]
    [InlineData("""{"streams":[]}""", null, null)]
    public void The_hint_of_a_recording_is_the_one_of_the_edition(string probe, string? type, string? profiles)
    {
        var (code, error, answer) = Run(probe, "hint", "-");
        Assert.True(code == ColorCommands.Ok, error);
        Assert.Equal(type, answer.TryGetProperty("type", out var said) ? said.GetString() : null);
        Assert.Equal(type is not null, answer.TryGetProperty("reason", out _));
        Assert.Equal(profiles, answer.TryGetProperty("profiles", out var named) ? string.Join(',', named.EnumerateArray().Select(one => one.GetProperty("name").GetString())) : null);
    }

    /// <summary>The ad does not ask about these (adcolor.py, NO_DOUBT and EIGHT_BITS). One of them called Log here would go by with no warning.</summary>
    [Fact]
    public void What_the_ad_never_asks_about_is_never_log()
    {
        var path = Path.Combine(AppContext.BaseDirectory, "Fixtures", "vertical-ad", "never-log.json");
        using var shared = JsonDocument.Parse(File.ReadAllText(path));
        string[] Values(string name) => [.. shared.RootElement.GetProperty(name).EnumerateArray().Select(value => value.GetString()!)];
        string? Type(string stream)
        {
            var (code, error, answer) = Run("""{"format":{"tags":{"major_brand":"XAVC"}},"streams":[""" + stream + "]}", "hint", "-");
            Assert.True(code == ColorCommands.Ok, error);
            return answer.TryGetProperty("type", out var said) ? said.GetString() : null;
        }

        Assert.Equal("log", Type("""{"pix_fmt":"yuv422p10le"}"""));       // of this camera, everything else would be
        Assert.All(Values("transfers"), transfer => Assert.NotEqual("log", Type($$"""{"pix_fmt":"yuv422p10le","color_transfer":"{{transfer}}"}""")));
        Assert.All(Values("pixelFormats"), format => Assert.NotEqual("log", Type($$"""{"pix_fmt":"{{format}}"}""")));
    }

    [Theory]
    [InlineData("[]", "ffprobe")]
    [InlineData("nada", "não pôde ser lido")]
    public void An_answer_that_is_not_of_ffprobe_is_refused(string probe, string says)
    {
        var (code, error, _) = Run(probe, "hint", "-");
        Assert.Equal(ColorCommands.Refused, code);
        Assert.Contains(says, error);
    }

    [Fact]
    public void An_effect_or_a_mask_that_is_switched_off_passes()
    {
        var (code, error, _) = Run($$$"""{"version":1,"mathVersion":1,"layers":[{{{Light}}},{"id":"rosto","type":"adjust","enabled":false,"mask":{"parts":[{"id":"cor","type":"range"}]}}],"halation":{"enabled":false},"grain":{"enabled":false}}""", "validate", "-");
        Assert.True(code == ColorCommands.Ok, error);
    }

    [Theory]
    [InlineData("Uso:")]
    [InlineData("Uso:", "inventado")]
    [InlineData("--out", "tables", "-")]
    [InlineData("--part tudo", "tables", "-", "--out", "x", "--part", "tudo")]
    [InlineData("número inteiro", "tables", "-", "--out", "x", "--frame", "-1")]
    [InlineData("Opção desconhecida", "tables", "-", "--out", "x", "--rapido")]
    public void A_wrong_command_says_what_to_write(string says, params string[] args)
    {
        var (code, error, _) = Run(Grade(Light), args);
        Assert.Equal(ColorCommands.Refused, code);
        Assert.Contains(says, error);
    }

    [Fact]
    public void A_file_that_is_not_there_is_a_failure_and_not_a_refusal() =>
        Assert.Equal(ColorCommands.Failed, Run("", "validate", Path.Combine(folder, "nada.json")).Code);

    [Fact]
    public void A_still_grade_is_the_table_of_the_core_and_is_written_once()
    {
        // Three tables of 65 points: these controls cost a twentieth of exposure and saturation, and also give each channel numbers of its own.
        var grade = Grade("""{"id":"luz","type":"adjust","values":{"contrast":1.2,"liftBlue":0.1}}""");
        var stage = Assert.Single(Tables(grade).GetProperty("stages").EnumerateArray());
        var path = Path.Combine(folder, stage.GetProperty("file").GetString()!);
        var expected = new StringWriter();
        GradeTable.Bake(Grading.Read(grade), GradeTable.DefaultSize).WriteCube(expected);
        Assert.Equal(expected.ToString(), File.ReadAllText(path));
        Assert.Equal(0, stage.GetProperty("tables").GetInt32());

        var written = new DateTime(2020, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        File.SetLastWriteTimeUtc(path, written);
        Tables(grade);
        Assert.Equal(written, File.GetLastWriteTimeUtc(path));
        Assert.Single(Directory.GetFiles(folder));
    }

    [Fact]
    public void Nothing_to_change_needs_no_table()
    {
        Assert.Empty(Tables(Grade("""{"id":"a","type":"adjust"}""")).GetProperty("stages").EnumerateArray());
        // Neutral numbers under a blend still draw.
        Assert.Single(Tables(Grade("""{"id":"a","type":"adjust","blend":"multiply"}""")).GetProperty("stages").EnumerateArray());
    }

    [Fact]
    public void A_moving_grade_has_one_table_for_each_frame_where_the_colour_changes()
    {
        var later = Assert.Single(Tables(Grade(Rising), "--frames", "0:40", "--later").GetProperty("stages").EnumerateArray());
        Assert.False(later.GetProperty("ready").GetBoolean());
        Assert.Empty(Directory.GetFiles(folder));

        var stage = Assert.Single(Tables(Grade(Rising), "--frames", "0:40").GetProperty("stages").EnumerateArray());
        Assert.Equal(later.GetProperty("file").GetString(), stage.GetProperty("file").GetString());
        // The first frame, and then 11, 12, 13 and 14: the table of a pause is not repeated.
        Assert.Equal((5, 36, 216), (stage.GetProperty("tables").GetInt32(), stage.GetProperty("size").GetInt32(), stage.GetProperty("side").GetInt32()));
        Assert.Equal("if(lt(N,1),N+0,N+10)", stage.GetProperty("times").GetString());

        var values = MemoryMarshal.Cast<byte, float>(File.ReadAllBytes(Path.Combine(folder, stage.GetProperty("file").GetString()!)));
        const int points = 36 * 36 * 36;
        Assert.Equal(5 * 3 * points, values.Length);
        var last = GradeTable.Bake(Grading.At(Grading.Read(Grade(Rising)), 14), 36).Values.Span;
        foreach (var point in new[] { 1, 777, points / 2, points - 1 })
            Assert.Equal((last[3 * point + 1], last[3 * point + 2], last[3 * point]),
                (values[12 * points + point], values[13 * points + point], values[14 * points + point]));
    }

    /// <summary>The ad keeps the picture that a table drew by the name of the table, so the name has to be the content, all of it.</summary>
    [Fact]
    public void The_name_of_a_moving_file_is_its_content()
    {
        string File(string grade, string frames, params string[] more) => Assert.Single(Tables(Grade(grade), ["--frames", frames, .. more]).GetProperty("stages").EnumerateArray()).GetProperty("file").GetString()!;
        var name = File(Rising, "0:40");
        Assert.Equal($"cor-{Convert.ToHexStringLower(SHA256.HashData(System.IO.File.ReadAllBytes(Path.Combine(folder, name))))[..32]}-36.f32", name);
        // The same colours later in the ad are the same file, and one frame of another colour is another.
        Assert.Equal(name, File(Rising.Replace("10,", "20,").Replace("14,", "24,"), "0:40", "--later"));
        Assert.NotEqual(name, File(Rising.Replace("""{"frame":14""", """{"frame":13,"value":0.7},{"frame":14"""), "0:40", "--later"));
        Assert.Equal(name, Path.GetFileName(Assert.Single(Directory.GetFiles(folder))));
    }

    [Fact]
    public void One_frame_of_a_moving_grade_is_a_still_table() =>
        Assert.Equal(0, Assert.Single(Tables(Grade(Rising), "--frame", "12").GetProperty("stages").EnumerateArray()).GetProperty("tables").GetInt32());

    [Fact]
    public void The_conversion_can_be_asked_for_alone()
    {
        var (luts, entry) = Swap();
        var answer = Tables(Grade($"{entry},{Light}"), "--part", "conversion", "--luts", luts);
        Assert.Equal(Grading.Signature(Grading.Read(Grade(entry))), answer.GetProperty("signature").GetString());
        var made = Through(answer, new(.2, .4, .7));
        Assert.Equal((.7, .4, .2), (Math.Round(made.R, 4), Math.Round(made.G, 4), Math.Round(made.B, 4)));
    }

    [Fact]
    public void The_whole_grade_is_the_look_over_the_conversion()
    {
        var (luts, entry) = Swap();
        var stage = Assert.Single(Tables(Grade($"{entry},{Light}"), "--part", "all", "--luts", luts).GetProperty("stages").EnumerateArray());
        var size = stage.GetProperty("size").GetInt32();
        // At the points of the table the file has the exact colour, so only their lines are read: half of the time of this test was in the others.
        var rows = File.ReadLines(Path.Combine(folder, stage.GetProperty("file").GetString()!)).Where(line => line.Length > 0 && (char.IsAsciiDigit(line[0]) || line[0] == '-')).ToArray();
        Assert.Equal(size * size * size, rows.Length);
        var look = Grading.Compile(Grading.Read(Grade(Light)));
        foreach (var (red, green, blue) in new[] { (.25, .375, .75), (.5, .5, .5), (.125, .75, .25), (0, 1, .5) })
        {
            int At(double value) => (int)Math.Round(value * (size - 1));
            var whole = rows[(At(blue) * size + At(green)) * size + At(red)].Split(' ').Select(number => double.Parse(number, System.Globalization.CultureInfo.InvariantCulture)).ToArray();
            // The conversion swaps red and blue, and the look comes after it.
            var halves = look(new(blue, green, red));
            Assert.InRange(Math.Abs(whole[0] - halves.R) + Math.Abs(whole[1] - halves.G) + Math.Abs(whole[2] - halves.B), 0, 1e-5);
        }
    }

    [Fact]
    public void The_look_alone_is_the_grade_without_the_conversion()
    {
        var (luts, entry) = Swap();
        var answer = Tables(Grade($"{entry},{Light}"), "--part", "look", "--luts", luts);
        // The conversion of the whole grade is said all the same: whoever draws the look has to know that it was made below.
        var conversion = answer.GetProperty("conversion");
        Assert.Equal(("lut", "hlg", false), (conversion.GetProperty("type").GetString(), conversion.GetProperty("expects").GetString(), conversion.GetProperty("fromLog").GetBoolean()));
        var alone = Tables(Grade(Light));
        Assert.Equal(alone.GetProperty("signature").GetString(), answer.GetProperty("signature").GetString());
        Assert.Equal(alone.GetProperty("stages").GetRawText(), answer.GetProperty("stages").GetRawText());
    }

    private Rgb Through(JsonElement answer, Rgb now)
    {
        foreach (var stage in answer.GetProperty("stages").EnumerateArray())
            now = CubeLut.Read(File.ReadAllBytes(Path.Combine(folder, stage.GetProperty("file").GetString()!))).Sample(now);
        return now;
    }

    /// <summary>A technical table that swaps red and blue: easy to see, and it takes no time.</summary>
    private (string Luts, string Layer) Swap()
    {
        var cube = Encoding.ASCII.GetBytes("LUT_3D_SIZE 2\n0 0 0\n0 0 1\n0 1 0\n0 1 1\n1 0 0\n1 0 1\n1 1 0\n1 1 1\n");
        var luts = Directory.CreateDirectory(Path.Combine(folder, "luts")).FullName;
        File.WriteAllBytes(Path.Combine(luts, "troca.cube"), cube);
        return (luts, $$"""{"id":"entrada","type":"lut","options":{"table":"{{Convert.ToHexStringLower(SHA256.HashData(cube))}}","role":"technical","expects":"hlg","produces":"bt709"} }""");
    }

    [Fact]
    public void A_table_that_is_not_in_the_folder_says_so()
    {
        var grade = Grade($$"""{"id":"filme","type":"lut","options":{"table":"{{new string('a', 64)}}","role":"creative"} }""");
        var (code, error, _) = Run(grade, "tables", "-", "--out", folder);
        Assert.Equal(ColorCommands.Refused, code);
        Assert.Contains("filme", error);
    }

    [Fact]
    public void Two_shots_come_back_with_numbers_and_never_with_a_grade()
    {
        string Shot(string name, double gain)
        {
            var bytes = new byte[3 * 64 * 64];
            for (var index = 0; index < bytes.Length; index++) bytes[index] = (byte)(gain * (30 + 160 * (index / 3 % 64) / 64));
            var path = Path.Combine(folder, name);
            File.WriteAllBytes(path, bytes);
            return $$"""{"frames":{{JsonSerializer.Serialize(path)}},"width":64,"height":64}""";
        }
        var (code, error, answer) = Run($$"""{"reference":{{Shot("a.rgb", 1)}},"shot":{{Shot("b.rgb", .7)}} }""", "match", "-");
        Assert.True(code == 0, error);
        Assert.True(answer.GetProperty("comparable").GetBoolean());
        Assert.True(answer.GetProperty("after").GetDouble() < answer.GetProperty("before").GetDouble());
        Assert.Contains(answer.GetProperty("proposal").GetProperty("controls").EnumerateArray(), control => control.GetProperty("name").GetString() == "exposure" && control.GetProperty("value").GetDouble() > 0);

        Assert.Equal(ColorCommands.Refused, Run($$"""{"reference":{{Shot("a.rgb", 1)}},"shot":{{Shot("b.rgb", .7)}},"apply":true}""", "match", "-").Code);
    }

    /// <summary>The same warnings the application gives, over the frames that were sent; the numbers are the ones without them.</summary>
    [Fact]
    public void A_match_warns_about_a_mark_that_moves_and_a_colour_it_cuts()
    {
        // A strong red that the exposure of the match takes to the end, beside a wall. In one of the shots someone in black enters the wall.
        string Shot(string name, double gain, byte red, bool crossed)
        {
            var bytes = new List<byte>();
            for (var frame = 0; frame < 2; frame++)
                for (var index = 0; index < 64 * 64; index++)
                {
                    var x = index % 64;
                    byte[] colour = x < 8 ? [red, 40, 30] : crossed && frame == 1 && x is >= 20 and < 32 ? [8, 8, 8] : [(byte)(gain * (60 + 2 * x)), (byte)(gain * (60 + 2 * x)), (byte)(gain * (60 + 2 * x))];
                    bytes.AddRange(colour);
                }
            var path = Path.Combine(folder, name);
            File.WriteAllBytes(path, [.. bytes]);
            return $$"""{"frames":{{JsonSerializer.Serialize(path)}},"width":64,"height":64}""";
        }
        string[] Notes(string shot, string regions)
        {
            var (code, error, answer) = Run($$"""{"reference":{{Shot("a.rgb", 1, 200, false)}},"shot":{{shot}},"regions":[{{regions}}]}""", "match", "-");
            Assert.True(code == 0, error);
            return [.. answer.GetProperty("proposal").GetProperty("notes").EnumerateArray().Select(note => note.GetString()!)];
        }
        const string wall = """{"name":"parede","reference":{"x":0.3,"y":0,"width":0.25,"height":1},"shot":{"x":0.3,"y":0,"width":0.25,"height":1}}""",
            back = """{"name":"fundo","reference":{"x":0.6,"y":0,"width":0.4,"height":1},"shot":{"x":0.6,"y":0,"width":0.4,"height":1}}""";

        var warned = Notes(Shot("b.rgb", .6, 230, true), $"{wall},{back}");
        Assert.Contains(warned, note => note.Contains("o vermelho estoura em"));
        Assert.Contains(warned, note => note.Contains("«parede» muda bastante nesta tomada"));
        Assert.DoesNotContain(warned, note => note.Contains("«fundo»"));
        var fine = Notes(Shot("b.rgb", .6, 110, false), $"{wall},{back}");
        Assert.DoesNotContain(fine, note => note.Contains("estoura em") || note.Contains("muda bastante"));
    }
}
