using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>Where and why a formula was refused; <see cref="At"/> is an offset in UTF-16 code units.</summary>
public sealed record AnimationTexError(int At, string Message);

/// <summary>A refused formula, with its pointer relative to the props.</summary>
public sealed record AnimationTexHit(string Pointer, string Tex, AnimationTexError Error);

/// <summary>
/// Closed TeX grammar of the formula props (<c>text.formula-block</c>): only what is listed here is accepted, so a
/// formula that KaTeX cannot draw is a validation error, never red text in a video. The Core cannot run KaTeX; the
/// TypeScript tests prove that everything this grammar accepts is parsed by the pinned KaTeX.
/// </summary>
/// <remarks>
/// Twin of <c>animation/src/validate/tex.ts</c>: same tables, same walk, same offsets. The shared fixture
/// <c>animation/fixtures/tex/cases.json</c> holds the command tables and the accepted and refused cases of both.
/// </remarks>
public static class AnimationTex
{
    /// <summary>Nested groups accepted; it also bounds the recursion of the parser.</summary>
    public const int MaxDepth = 8;

    /// <summary>Characters of <c>\text{}</c> other than ASCII letters, digits and space.</summary>
    public const string TextCharacters = ".,:;!?()+-=/'áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ";

    /// <summary>Characters of math mode other than letters and digits.</summary>
    private const string Literals = "./|+-*=<>:([)]!?,;";

    /// <summary>Props that hold TeX, per element version; <c>*</c> matches every list item.</summary>
    public static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> Props = new Dictionary<string, IReadOnlyList<string>>
    {
        ["text.formula-block@1"] = ["terms/*/tex"],
        ["text.formula-block@2"] = ["terms/*/tex"],
    };

    /// <summary>
    /// Commands without argument, by TeX atom class. Only <c>ord</c> and <c>bin</c> matter here (they may be a script
    /// without braces); the classes space the terms in the runtime and are kept equal to the TypeScript table.
    /// </summary>
    public static readonly IReadOnlyDictionary<string, IReadOnlySet<string>> Symbols = new Dictionary<string, IReadOnlySet<string>>
    {
        ["ord"] = Words("""
            alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho varrho
            sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
            infty partial nabla hbar ell forall exists neg emptyset degree prime angle triangle Re Im % $ #
            """),
        ["op"] = Words("""
            sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh ln log exp lim max min det gcd sup inf
            sum prod int iint oint bigcup bigcap
            """),
        ["bin"] = Words("times div cdot pm mp ast circ bullet cup cap setminus wedge vee oplus otimes"),
        ["rel"] = Words("""
            neq ne leq le geq ge leqslant geqslant approx equiv sim simeq cong propto ll gg in notin ni subset subseteq
            supset supseteq to rightarrow leftarrow leftrightarrow Rightarrow Leftarrow Leftrightarrow implies iff mapsto
            rightleftharpoons mid parallel perp therefore because
            """),
        ["open"] = Words("{ langle lfloor lceil lvert"),
        ["close"] = Words("} rangle rfloor rceil rvert"),
        ["punct"] = Words(""),
        ["inner"] = Words("ldots cdots"),
    };

    public static readonly IReadOnlySet<string> Spaces = new HashSet<string>(StringComparer.Ordinal) { ",", ":", ";", "!", " ", "quad", "qquad" };
    public static readonly IReadOnlySet<string> OneArgument = Words("sqrt mathrm mathbf vec hat bar dot ddot tilde overline underline");
    public static readonly IReadOnlySet<string> UppercaseArgument = Words("mathbb mathcal");
    public static readonly IReadOnlySet<string> TextArgument = Words("text operatorname");
    public static readonly IReadOnlySet<string> TwoArguments = Words("frac dfrac tfrac binom");
    public static readonly IReadOnlySet<string> Delimiters =
        Words(@"( ) [ ] | . / \{ \} \| \langle \rangle \lfloor \rfloor \lceil \rceil \lvert \rvert");

    private static readonly IReadOnlySet<string> AllSymbols = Symbols.Values.SelectMany(names => names).ToHashSet(StringComparer.Ordinal);

    private static IReadOnlySet<string> Words(string text) =>
        text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).ToHashSet(StringComparer.Ordinal);

    /// <summary>Null when the grammar accepts the formula.</summary>
    public static AnimationTexError? Check(string tex)
    {
        ArgumentNullException.ThrowIfNull(tex);
        try
        {
            new Parser(tex).Run();
            return null;
        }
        catch (Refusal refusal)
        {
            return new(refusal.At, refusal.Message);
        }
    }

    /// <summary>Formulas of the entry's TeX props that the grammar refuses, in pattern order and then in list order.</summary>
    public static IReadOnlyList<AnimationTexHit> Invalid(AnimationCatalogEntry entry, JsonObject props)
    {
        ArgumentNullException.ThrowIfNull(entry);
        ArgumentNullException.ThrowIfNull(props);
        var hits = new List<AnimationTexHit>();
        if (Props.TryGetValue(entry.Id + "@" + entry.Version, out var patterns))
        {
            foreach (var pattern in patterns) Walk(props, pattern.Split('/'), 0, "", hits);
        }

        return hits;
    }

    private static void Walk(JsonNode? value, string[] segments, int depth, string pointer, List<AnimationTexHit> hits)
    {
        if (depth == segments.Length)
        {
            if (value is JsonValue leaf && leaf.TryGetValue(out string? tex) && Check(tex) is { } error) hits.Add(new(pointer, tex, error));
        }
        else if (segments[depth] == "*")
        {
            if (value is not JsonArray items) return;
            for (var i = 0; i < items.Count; i++) Walk(items[i], segments, depth + 1, pointer + "/" + i, hits);
        }
        else if (value is JsonObject record && record.TryGetPropertyValue(segments[depth], out var next))
        {
            Walk(next, segments, depth + 1, pointer + "/" + segments[depth], hits);
        }
    }

    private sealed class Refusal(int at, string message) : Exception(message)
    {
        public int At { get; } = at;
    }

    private enum Stop { End, Brace, Bracket, Right }

    private sealed class Parser(string tex)
    {
        private int at;

        public void Run()
        {
            if (Expression(Stop.End, 0, 0) == 0) throw new Refusal(0, "a fórmula está vazia");
        }

        private char? Current => at < tex.Length ? tex[at] : null;

        /// <summary>A name for a message: half of a surrogate pair cannot be written in JSON.</summary>
        private static string Shown(string text) => text.Any(char.IsSurrogate) ? "…" : text;

        private void SkipSpaces()
        {
            while (Current == ' ') at++;
        }

        /// <summary>Name after a backslash (letters, or one other character); leaves the position after it.</summary>
        private string Command()
        {
            var start = at + 1;
            if (start >= tex.Length) throw new Refusal(at, "falta o nome do comando depois de \"\\\"");
            var end = start;
            while (end < tex.Length && char.IsAsciiLetter(tex[end])) end++;
            if (end == start) end++;
            at = end;
            return tex[start..end];
        }

        /// <summary>Reads atoms up to the stop (consumed) and returns how many there were.</summary>
        private int Expression(Stop stop, int depth, int openedAt)
        {
            if (depth > MaxDepth) throw new Refusal(openedAt, $"mais de {MaxDepth} grupos um dentro do outro");
            var atoms = 0;
            while (true)
            {
                SkipSpaces();
                var start = at;
                if (Current is not { } c)
                {
                    if (stop == Stop.End) return atoms;
                    throw new Refusal(openedAt, stop switch
                    {
                        Stop.Right => "\"\\left\" sem \"\\right\"",
                        Stop.Brace => "\"{\" sem \"}\"",
                        _ => "\"[\" sem \"]\"",
                    });
                }

                if ((stop == Stop.Brace && c == '}') || (stop == Stop.Bracket && c == ']'))
                {
                    at++;
                    return atoms;
                }

                if (c == '}') throw new Refusal(start, "\"}\" sem \"{\"");
                if (c == '{')
                {
                    at++;
                    Expression(Stop.Brace, depth + 1, start);
                }
                else if (c == '\\')
                {
                    var name = Command();
                    if (name == "right")
                    {
                        if (stop != Stop.Right) throw new Refusal(start, "\"\\right\" sem \"\\left\"");
                        return atoms;
                    }

                    // A space command draws nothing and takes no script.
                    if (!AfterCommand(name, start, depth)) continue;
                }
                else
                {
                    if (!char.IsAsciiLetterOrDigit(c) && !Literals.Contains(c))
                    {
                        throw new Refusal(start, c is '^' or '_' or '\'' ? $"\"{c}\" sem nada antes" : $"o caractere \"{Shown(c.ToString())}\" não é aceito em uma fórmula");
                    }

                    at++;
                }

                Scripts(depth);
                atoms++;
            }
        }

        /// <summary>Reads the arguments of a command already consumed; false for a space.</summary>
        private bool AfterCommand(string name, int start, int depth)
        {
            if (Spaces.Contains(name)) return false;
            if (AllSymbols.Contains(name)) return true;
            if (name == "left")
            {
                Delimiter();
                if (Expression(Stop.Right, depth + 1, start) == 0) throw new Refusal(start, "nada entre \"\\left\" e \"\\right\"");
                Delimiter();
            }
            else if (TextArgument.Contains(name))
            {
                var plain = name == "text";
                SimpleArgument(name,
                    c => char.IsAsciiLetter(c) || (plain && (char.IsAsciiDigit(c) || c == ' ' || TextCharacters.Contains(c))),
                    plain ? "caractere não aceito em \"\\text\"" : "\"\\operatorname\" só aceita letras sem acento");
            }
            else if (UppercaseArgument.Contains(name))
            {
                SimpleArgument(name, char.IsAsciiLetterUpper, $"\"\\{name}\" só aceita letras maiúsculas de A a Z");
            }
            else if (OneArgument.Contains(name))
            {
                if (name == "sqrt")
                {
                    SkipSpaces();
                    if (Current == '[')
                    {
                        var open = at++;
                        if (Expression(Stop.Bracket, depth + 1, open) == 0) throw new Refusal(open, "índice vazio em \"\\sqrt\"");
                    }
                }

                Argument(name, depth);
            }
            else if (TwoArguments.Contains(name))
            {
                Argument(name, depth);
                Argument(name, depth);
            }
            else
            {
                throw new Refusal(start, $"o comando \"\\{Shown(name)}\" não está na lista aceita");
            }

            return true;
        }

        private int OpenBrace(string name)
        {
            SkipSpaces();
            if (Current != '{') throw new Refusal(at, $"\"\\{name}\" pede o argumento entre chaves");
            return at++;
        }

        private void Argument(string name, int depth)
        {
            var open = OpenBrace(name);
            if (Expression(Stop.Brace, depth + 1, open) == 0) throw new Refusal(open, $"argumento vazio em \"\\{name}\"");
        }

        /// <summary>An argument read character by character, which must not be empty.</summary>
        private void SimpleArgument(string name, Func<char, bool> accepted, string refusal)
        {
            var open = OpenBrace(name);
            while (Current is { } c && accepted(c)) at++;
            if (Current is not { } end) throw new Refusal(open, "\"{\" sem \"}\"");
            if (end != '}') throw new Refusal(at, refusal);
            if (at == open + 1) throw new Refusal(open, $"argumento vazio em \"\\{name}\"");
            at++;
        }

        private void Delimiter()
        {
            SkipSpaces();
            var start = at;
            var token = Current?.ToString() ?? "";
            if (token == "\\") token += Command();
            else at++;
            if (!Delimiters.Contains(token)) throw new Refusal(start, "\"\\left\" e \"\\right\" pedem um delimitador da lista aceita");
        }

        /// <summary><c>'</c>, <c>^</c> and <c>_</c> after an atom: at most one superscript (primes count as one) and one subscript.</summary>
        private void Scripts(int depth)
        {
            var above = false;
            var below = false;
            while (true)
            {
                SkipSpaces();
                var start = at;
                switch (Current)
                {
                    case '\'':
                        if (above) throw new Refusal(start, "dois expoentes no mesmo termo");
                        while (Current == '\'') at++;
                        SkipSpaces();
                        // `f'^2` is one superscript for KaTeX.
                        if (Current == '^') Script(depth);
                        above = true;
                        break;
                    case '^':
                        if (above) throw new Refusal(start, "dois expoentes no mesmo termo");
                        Script(depth);
                        above = true;
                        break;
                    case '_':
                        if (below) throw new Refusal(start, "dois índices no mesmo termo");
                        Script(depth);
                        below = true;
                        break;
                    default:
                        return;
                }
            }
        }

        private void Script(int depth)
        {
            var mark = tex[at++];
            SkipSpaces();
            var start = at;
            if (Current == '{')
            {
                at++;
                if (Expression(Stop.Brace, depth + 1, start) == 0) throw new Refusal(start, $"\"{mark}\" vazio");
                return;
            }

            if (Current is { } c && (char.IsAsciiLetterOrDigit(c) || c is '+' or '-' or '*'))
            {
                at++;
                return;
            }

            if (Current == '\\')
            {
                var name = Command();
                if (Symbols["ord"].Contains(name) || Symbols["bin"].Contains(name)) return;
            }

            throw new Refusal(start, $"depois de \"{mark}\" use uma letra, um algarismo, um símbolo ou um grupo entre chaves");
        }
    }
}
