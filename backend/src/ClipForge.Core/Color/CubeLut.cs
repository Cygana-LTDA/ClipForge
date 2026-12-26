using System.Globalization;
using System.Security.Cryptography;
using System.Text;

namespace ClipForge.Core.Color;

/// <summary>
/// An imported <c>.cube</c>, read from memory by the rules of the Adobe Cube LUT Specification 1.0 (docs/index.html#cor-entrada). The file comes from
/// anywhere, so anything odd is refused with the number of the line, and FFmpeg never sees it: FFmpeg gives wrong colours, with no error, for a
/// domain other than 0 to 1, and accepts <c>nan</c> and rows in excess.
/// </summary>
public sealed class CubeLut
{
    /// <summary>A table of 129 with nine digits a number still fits.</summary>
    public const int MaxBytes = 80 * 1024 * 1024;
    /// <summary>Some programs write a whole path there. Past this it is not a title, and it would stay in memory with the table.</summary>
    public const int MaxTitle = 1000;
    /// <summary>The specification allows 256, more than the picture can show and the table can hold.</summary>
    public const int Max3D = GradeTable.MaxSize, Max1D = 65_536;
    /// <summary>The limit of the specification for a number.</summary>
    private const double Largest = 1e37;

    private readonly float[] values;
    private readonly GradeTable? table;

    /// <summary>SHA-256 of the file, in lower case: the name by which a layer points to it.</summary>
    public string Sha256 { get; }
    public string? Title { get; }
    /// <summary>False when the file has one curve for each channel instead of a table of colours.</summary>
    public bool Is3D => table is not null;
    public int Size { get; }
    public Rgb DomainMin { get; }
    public Rgb DomainMax { get; }
    /// <summary>What was tolerated, in Portuguese, to show to who imports.</summary>
    public IReadOnlyList<string> Notes { get; }

    private CubeLut(string sha256, string? title, bool cube, int size, Rgb min, Rgb max, float[] values, IReadOnlyList<string> notes)
    {
        (Sha256, Title, Size, DomainMin, DomainMax, Notes) = (sha256, title, size, min, max, notes);
        this.values = cube ? [] : values;
        // Asked only at its own points, this table is the file itself.
        if (cube) table = GradeTable.Bake(at =>
        {
            var row = 3 * (((int)Math.Round(at.B * (size - 1)) * size + (int)Math.Round(at.G * (size - 1))) * size + (int)Math.Round(at.R * (size - 1)));
            return new(values[row], values[row + 1], values[row + 2]);
        }, size);
    }

    /// <summary>The colour the file gives: tetrahedra for a table, straight lines for curves. The input is held at the ends of the domain, the output is not.</summary>
    public Rgb Sample(Rgb colour)
    {
        var at = new Rgb(Place(colour.R, DomainMin.R, DomainMax.R), Place(colour.G, DomainMin.G, DomainMax.G), Place(colour.B, DomainMin.B, DomainMax.B));
        return table?.Sample(at) ?? new(Line(at.R, 0), Line(at.G, 1), Line(at.B, 2));

        static double Place(double value, double min, double max) => Math.Clamp((value - min) / (max - min), 0, 1);
    }

    private double Line(double at, int channel)
    {
        at *= Size - 1;
        var cell = Math.Min((int)at, Size - 2);
        return values[3 * cell + channel] + (values[3 * cell + 3 + channel] - values[3 * cell + channel]) * (at - cell);
    }

    /// <summary>What <see cref="Grading.Compile"/> needs to draw the layers of a document that point to imported tables.</summary>
    /// <param name="find">The table of a SHA-256, or null when this computer does not have it.</param>
    public static GradeContext Context(Func<string, CubeLut?> find) => new(Asset: sha256 => find(sha256) is { } lut ? lut.Sample : null);

    /// <summary>
    /// The least number of points with which a table over 0 to 1 repeats this file exactly, because every point of the file is also a point of it;
    /// the largest there is when none does, as for curves with many points: then what is left is an error that <see cref="GradeStages.Fold(CubeLut, double, int, CancellationToken)"/> measures.
    /// </summary>
    public int ExactSize()
    {
        // With sides of different lengths, the diagonal of a cell of the file is not a diagonal of the table.
        var width = DomainMax.R - DomainMin.R;
        if (Is3D && (Math.Abs(DomainMax.G - DomainMin.G - width) > 1e-9 || Math.Abs(DomainMax.B - DomainMin.B - width) > 1e-9)) return Max3D;
        for (var size = 2; size <= Max3D; size++) if (Holds(size)) return size;
        return Max3D;

        bool Holds(int size) => Fits(DomainMin.R, DomainMax.R, size) && Fits(DomainMin.G, DomainMax.G, size) && Fits(DomainMin.B, DomainMax.B, size);
        bool Fits(double min, double max, int size)
        {
            // An end of the domain inside 0 to 1 is a corner too: the colour stops changing there.
            for (var i = 0; i < Size; i++)
            {
                var place = (min + (max - min) * i / (Size - 1)) * (size - 1);
                if (place > 1e-6 && place < size - 1 - 1e-6 && Math.Abs(place - Math.Round(place)) > 1e-6) return false;
            }
            return true;
        }
    }

    /// <exception cref="ArgumentException">With the reason and the line, in Portuguese.</exception>
    public static CubeLut Read(ReadOnlyMemory<byte> file, CancellationToken ct = default)
    {
        if (file.Length > MaxBytes) throw new ArgumentException($"A LUT tem mais de {MaxBytes / 1024 / 1024} MB, o limite deste programa.");
        var bytes = file.Span;
        var notes = new List<string>();
        if (bytes.StartsWith("\uFEFF"u8)) bytes = bytes[3..];
        if (bytes.Contains((byte)0)) throw new ArgumentException("Este arquivo não é uma LUT .cube em texto.");

        string? title = null;
        var (cube, size, line, filled) = (false, 0, 0, 0);
        (Rgb Min, Rgb Max) domain = (new(0, 0, 0), new(1, 1, 1));
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var values = Array.Empty<float>();
        Span<double> numbers = stackalloc double[3];

        while (bytes.Length > 0)
        {
            line++;
            if (line % 4096 == 0) ct.ThrowIfCancellationRequested();
            var end = bytes.IndexOf((byte)'\n');
            var text = end < 0 ? bytes : bytes[..end];
            bytes = end < 0 ? default : bytes[(end + 1)..];
            if (text.EndsWith("\r"u8))
            {
                text = text[..^1];
                if (notes.Count == 0) notes.Add("O arquivo usa fim de linha do Windows, fora da especificação do formato. Foi aceito.");
            }
            text = text.Trim(" \t"u8);
            if (text.Length == 0 || text[0] == '#') continue;

            if (text[0] is (>= (byte)'A' and <= (byte)'Z') or (>= (byte)'a' and <= (byte)'z') or (byte)'_' && !IsWordNumber(text))
            {
                var space = text.IndexOfAny((byte)' ', (byte)'\t');
                // Cut before it is a text: it goes into the messages, and a line without spaces may have the size of the file.
                var written = space < 0 ? text : text[..space];
                var word = Short(written);
                var rest = space < 0 ? default : text[(space + 1)..].Trim(" \t"u8);
                if (filled > 0) throw Wrong(line, $"{word} aparece depois do começo da tabela");
                if (!seen.Add(word)) throw Wrong(line, $"{word} aparece duas vezes");
                switch (word)
                {
                    case "TITLE":
                        // A letter has up to four bytes: longer than that, not even the text is made.
                        if (rest.Length > 4 * MaxTitle + 2 || (title = Text(rest).Trim('"')).Length > MaxTitle) throw Wrong(line, $"TITLE tem mais de {MaxTitle} letras. Encurte ou apague essa linha do arquivo");
                        break;
                    case "LUT_1D_SIZE" or "LUT_3D_SIZE":
                        if (size > 0) throw Wrong(line, "o arquivo junta uma tabela 1D e uma 3D, o que este programa não lê");
                        cube = word == "LUT_3D_SIZE";
                        var most = cube ? Max3D : Max1D;
                        if (!int.TryParse(rest, NumberStyles.None, CultureInfo.InvariantCulture, out size) || size < 2 || size > most)
                            throw Wrong(line, $"{word} precisa ser um número inteiro de 2 a {most}");
                        values = new float[3 * (cube ? size * size * size : size)];
                        break;
                    case "DOMAIN_MIN" or "DOMAIN_MAX":
                        if (seen.Contains("LUT_3D_INPUT_RANGE") || seen.Contains("LUT_1D_INPUT_RANGE")) throw Wrong(line, "o domínio aparece de duas formas diferentes");
                        if (Numbers(rest, numbers, line) != 3) throw Wrong(line, $"{word} precisa de três números");
                        var end3 = new Rgb(numbers[0], numbers[1], numbers[2]);
                        domain = word == "DOMAIN_MIN" ? (end3, domain.Max) : (domain.Min, end3);
                        break;
                    // The way DaVinci Resolve writes the domain: two numbers for the three channels.
                    case "LUT_3D_INPUT_RANGE" or "LUT_1D_INPUT_RANGE":
                        if (seen.Contains("DOMAIN_MIN") || seen.Contains("DOMAIN_MAX") || seen.Contains("LUT_3D_INPUT_RANGE") && seen.Contains("LUT_1D_INPUT_RANGE"))
                            throw Wrong(line, "o domínio aparece de duas formas diferentes");
                        if (Numbers(rest, numbers, line) != 2) throw Wrong(line, $"{word} precisa de dois números");
                        domain = (new(numbers[0], numbers[0], numbers[0]), new(numbers[1], numbers[1], numbers[1]));
                        break;
                    default: throw Wrong(line, $"palavra desconhecida ({word})");
                }
                continue;
            }

            if (size == 0) throw Wrong(line, "a tabela começa antes de LUT_1D_SIZE ou LUT_3D_SIZE");
            if (filled == values.Length) throw Wrong(line, $"há linhas a mais: uma tabela deste tamanho tem {values.Length / 3} linhas de cor");
            if (Numbers(text, numbers, line) != 3) throw Wrong(line, "cada linha da tabela precisa de três números");
            for (var channel = 0; channel < 3; channel++) values[filled++] = (float)numbers[channel];
        }

        if (size == 0) throw new ArgumentException("A LUT não diz o tamanho da tabela (LUT_1D_SIZE ou LUT_3D_SIZE).");
        if (filled < values.Length) throw Wrong(line, $"o arquivo termina cedo: há {filled / 3} linhas de cor, e a tabela pede {values.Length / 3}");
        if (seen.Contains(cube ? "LUT_1D_INPUT_RANGE" : "LUT_3D_INPUT_RANGE")) throw new ArgumentException("A LUT dá o domínio de um tipo de tabela que ela não tem.");
        var (min, max) = domain;
        if (!(min.R < max.R && min.G < max.G && min.B < max.B)) throw new ArgumentException("O domínio da LUT está invertido ou vazio: o mínimo precisa ser menor que o máximo.");
        return new(Convert.ToHexStringLower(SHA256.HashData(file.Span)), title, cube, size, min, max, values, notes);
    }

    /// <summary>A line of the table may start with a letter only in a number that is not one, and "nan" deserves its own message.</summary>
    private static bool IsWordNumber(ReadOnlySpan<byte> text)
    {
        var space = text.IndexOfAny((byte)' ', (byte)'\t');
        return Text(space < 0 ? text : text[..space]).ToLowerInvariant() is "nan" or "inf" or "infinity";
    }

    private static int Numbers(ReadOnlySpan<byte> text, Span<double> numbers, int line)
    {
        var count = 0;
        while ((text = text.TrimStart(" \t"u8)).Length > 0)
        {
            var space = text.IndexOfAny((byte)' ', (byte)'\t');
            var one = space < 0 ? text : text[..space];
            text = space < 0 ? default : text[space..];
            if (count == numbers.Length) return count + 1;
            // Never by the language of the machine: in Portuguese a point separates thousands.
            if (!double.TryParse(one, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint | NumberStyles.AllowExponent, CultureInfo.InvariantCulture, out var number))
                throw Wrong(line, $"não é um número: {Short(one)}");
            if (!double.IsFinite(number) || Math.Abs(number) > Largest) throw Wrong(line, $"número sem valor ou grande demais ({Short(one)})");
            numbers[count++] = number;
        }
        return count;
    }

    private static string Text(ReadOnlySpan<byte> bytes) => Encoding.UTF8.GetString(bytes);
    private static string Short(ReadOnlySpan<byte> bytes) => bytes.Length > 40 ? Text(bytes[..40]) + "…" : Text(bytes);
    private static ArgumentException Wrong(int line, string reason) => new($"LUT, linha {line}: {reason}.");
}
