using System.Collections.Concurrent;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text.RegularExpressions;

namespace ClipForge.Api.Tests;

/// <summary>
/// Which types cross the border of a module of the API, file by file, for the test that keeps the list of each one (docs/index.html#cor-codigo).
/// Only the text is read, without comments, and what the compiler wrote for a <c>var</c>, which names no type. A value that is used without
/// being kept (<c>a.Colour().Bake()</c>) passes unseen. The lists may shrink by themselves; to grow, they ask for a review.
/// </summary>
internal static partial class ModuleBoundary
{
    // The tests of every border read the same code, on every change of the API: it is read once, and so are its words and what the compiler kept.
    private static readonly Lazy<List<(string Name, string Text)>> Api = new(ReadFiles);
    private static readonly ConcurrentDictionary<string, HashSet<string>> Words = new(StringComparer.Ordinal);
    private static readonly ConcurrentDictionary<Type[], Lazy<(string Outer, string Inner, string Type)[]>> Variables = [];

    /// <summary>The types of the API as compiled, for <see cref="Uses"/>. Out of them: the migrations and what other tools write.</summary>
    internal static readonly Type[] ApiTypes = [.. typeof(AppPaths).Assembly.GetTypes().Where(type => type.Namespace?.StartsWith("ClipForge", StringComparison.Ordinal) != false && type.Namespace?.EndsWith(".Migrations", StringComparison.Ordinal) != true)];

    /// <summary>The one turn of these tests: each would wait for the first to read, and count that time as its own.</summary>
    internal const string Turn = "Fronteiras dos módulos";

    /// <summary>The code of the API without comments, by its place in the project. The migrations are half of it, a tool writes them and no module is in them.</summary>
    internal static List<(string Name, string Text)> ReadApi() => [.. Api.Value];

    private static List<(string Name, string Text)> ReadFiles()
    {
        var root = RepositoryRoot.PathOf("backend", "src", "ClipForge.Api");
        return Directory.EnumerateFiles(root, "*.cs", SearchOption.AllDirectories)
            .Select(path => (Name: Path.GetRelativePath(root, path).Replace('\\', '/'), Path: path))
            .Where(file => !file.Name.StartsWith("bin/") && !file.Name.StartsWith("obj/") && !file.Name.Contains("/Migrations/"))
            .Select(file => (file.Name, Text: WithoutComments(File.ReadAllText(file.Path))))
            .ToList();
    }

    internal static string WithoutComments(string text) => Comment().Replace(text, "");

    internal static void Check(string[] listed, string[] found, string list, string between, [CallerFilePath] string test = "")
    {
        string[] Links(string[] lines) => [.. lines.Select(line => line.Split(": ")).SelectMany(line => line[1].Split(' ').Select(type => $"{line[0]}: {type}"))];
        var (known, now) = (Links(listed), Links(found));
        var added = now.Except(known).ToList();
        Assert.True(added.Count == 0, $"Ligação nova entre {between}. Prefira pedir pelo que já está ligado. Se ela for mesmo necessária, " +
            $"acrescente em {list} ({Path.GetFileName(test)}) e diga o porquê no commit, para a revisão ver:\n{string.Join("\n", added)}");
        var gone = known.Except(now).ToList();
        Assert.True(gone.Count == 0, $"Ligação que acabou: tire de {list}, para ela não voltar sem ninguém ver:\n{string.Join("\n", gone)}");
    }

    internal static HashSet<string> Types(IEnumerable<(string Name, string Text)> files) => files.SelectMany(file => Declared().Matches(file.Text)).Select(match => match.Groups[1].Value).ToHashSet();

    internal static string[] Uses(IEnumerable<(string Name, string Text)> files, HashSet<string> types, Type[]? compiled = null)
    {
        var used = files.ToDictionary(file => file.Name, file => Words.GetOrAdd(file.Text, WordsOf).Where(types.Contains).ToHashSet());
        // A type may be in several files: the link is of the one with the class inside it that keeps the variable, or of the first one,
        // unless the text of another already names it.
        var owners = files.SelectMany(file => DeclaredAnywhere().Matches(file.Text).Select(match => (Type: match.Groups[1].Value, file.Name)))
            .ToLookup(owner => owner.Type, owner => owner.Name);
        foreach (var (outer, inner, type) in compiled is null ? [] : Variables.GetOrAdd(compiled, one => new(() => [.. Kept(one)])).Value.Where(link => types.Contains(link.Type)))
        {
            var there = owners[outer].Intersect(owners[inner]).DefaultIfEmpty(owners[outer].Order(StringComparer.Ordinal).FirstOrDefault()).OfType<string>().ToList();
            if (there.Count > 0 && !there.Any(name => used[name].Contains(type))) used[there[0]].Add(type);
        }
        return [.. used.Where(file => file.Value.Count > 0).Select(file => $"{file.Key}: {string.Join(' ', file.Value.Order(StringComparer.Ordinal))}").Order(StringComparer.Ordinal)];
    }

    private static HashSet<string> WordsOf(string text)
    {
        var words = new HashSet<string>(StringComparer.Ordinal);
        var bySpan = words.GetAlternateLookup<ReadOnlySpan<char>>();        // most words are repeated, and each one is a string only once
        foreach (var match in Word().EnumerateMatches(text)) bySpan.Add(text.AsSpan(match.Index, match.Length));
        return words;
    }

    /// <summary>The types of the same assembly that each of these keeps in a variable: a local, or a field where the compiler puts the ones of an
    /// async method, an iterator and a lambda, all in types inside the one that was written.</summary>
    private static IEnumerable<(string Outer, string Inner, string Type)> Kept(Type[] compiled)
    {
        const BindingFlags all = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
        static string Written(Type type) => type.DeclaringType is { } outer ? Written(outer) : type.Name.Split('`')[0];
        // The compiler gives the types it makes a name with «<».
        static string Inner(Type type) => type.Name.Contains('<') && type.DeclaringType is { } outer ? Inner(outer) : type.Name.Split('`')[0];
        static IEnumerable<Type> Inside(Type type) => type.HasElementType ? Inside(type.GetElementType()!) : type.GetGenericArguments().SelectMany(Inside).Append(type);
        return compiled.SelectMany(type => type.GetFields(all).Select(field => field.FieldType)
                .Concat(type.GetMethods(all).Concat<MethodBase>(type.GetConstructors(all)).SelectMany(method => method.GetMethodBody()?.LocalVariables ?? []).Select(local => local.LocalType))
                .Distinct().SelectMany(Inside).Where(kept => kept.Assembly == type.Assembly).Distinct().Select(kept => (Written(type), Inner(type), Written(kept))))
            .Distinct();
    }

    [GeneratedRegex(@"(?<!:)//.*|/\*[\s\S]*?\*/")]
    private static partial Regex Comment();

    /// <summary>A type of the file itself, at the start of the line: one inside another is reached through it.</summary>
    [GeneratedRegex(@"^(?:(?:public|internal|sealed|static|abstract|partial|readonly) )*(?:record struct|record|class|struct|interface|enum) (\w+)", RegexOptions.Multiline)]
    private static partial Regex Declared();

    [GeneratedRegex(@"^[ \t]*(?:(?:public|internal|private|protected|sealed|static|abstract|partial|readonly) )*(?:record struct|record|class|struct|interface|enum) (\w+)", RegexOptions.Multiline)]
    private static partial Regex DeclaredAnywhere();

    [GeneratedRegex(@"\w+")]
    private static partial Regex Word();
}
