using System.Collections;
using System.Collections.Concurrent;
using System.Collections.Frozen;
using System.Reflection;
using System.Reflection.Emit;
using System.Runtime.CompilerServices;
using System.Security.Claims;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.Json.Serialization.Metadata;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Http.Metadata;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

/// <summary>
/// The routes of an application as text: the method and the address, what each one is for, what it takes, what it reads and answers, and the JSON fields of
/// every type that goes in or out. Types are written without their namespace, so a class that only changes folder changes nothing here.
/// </summary>
/// <remarks>
/// The handlers answer <see cref="IResult"/>, which says nothing of the body. The type is read from the compiled code: every
/// <c>Results.Ok(value)</c> keeps the type of its value there, also through the generic helpers that wrap a handler. What a service
/// reads or writes by hand, out of the endpoint, is not seen.
/// <para>A helper that many handlers go through is written once, by its class and name, and each route says «usa» and that name.
/// <see cref="Open"/> puts its lines back in every route.</para>
/// </remarks>
internal sealed class RouteRecord
{
    private const BindingFlags All = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
    private static readonly Dictionary<short, OpCode> Codes = typeof(OpCodes).GetFields(BindingFlags.Public | BindingFlags.Static)
        .Select(field => (OpCode)field.GetValue(null)!).ToDictionary(code => code.Value);
    private static readonly HashSet<Type> OfTheServer = [typeof(HttpContext), typeof(HttpRequest), typeof(HttpResponse), typeof(CancellationToken), typeof(ClaimsPrincipal)];
    private static readonly FrozenDictionary<Type, string> Simple = new Dictionary<Type, string>
    {
        [typeof(string)] = "string", [typeof(bool)] = "bool", [typeof(int)] = "int", [typeof(long)] = "long", [typeof(double)] = "double",
        [typeof(decimal)] = "decimal", [typeof(float)] = "float", [typeof(byte)] = "byte", [typeof(object)] = "object",
    }.ToFrozenDictionary();

    /// <summary>Before the sentence that says what a route is for. It is the first line after the address, for who reads the record with the API off.</summary>
    internal const string Purpose = "para que serve: ";
    private const string Helpers = "\n\n---- ajudantes ----\n\n", Types = "\n\n---- tipos ----\n\n", Uses = "usa ";

    // As the HTTP of the API writes: camelCase, and what the attributes of each type say.
    private readonly JsonSerializerOptions json = new(JsonSerializerDefaults.Web) { TypeInfoResolver = new DefaultJsonTypeInfoResolver() };
    // Shared by the threads: whoever comes second to a type or a method finds it ready, or writes the same again.
    private readonly ConcurrentDictionary<string, (Type Type, string Text)> shapes = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<MethodBase, MethodBase[]> calls = [];
    private readonly ConcurrentDictionary<Type, string> names = [];

    /// <summary>A route: its address and what it takes, what its code reads and answers, and the part of that each named method on the way gives.</summary>
    private sealed record Route(string Head, HashSet<string> Lines, Dictionary<string, HashSet<string>> Helpers);

    internal static string Of(WebApplication app)
    {
        var record = new RouteRecord();
        var known = app.Services.GetRequiredService<IServiceProviderIsService>();
        foreach (var source in ((IEndpointRouteBuilder)app).DataSources) DoNotCompile(source);
        var endpoints = ((IEndpointRouteBuilder)app).DataSources.SelectMany(source => source.Endpoints);
        // Reading the fields of every type as JSON is the slow part that is left, so it goes by many threads.
        var routes = endpoints.OfType<RouteEndpoint>()
            .AsParallel().Select(route => record.Describe(route, known)).ToArray();
        var helpers = Shared(routes);
        return string.Join("\n\n", routes.Select(route => Written(route, helpers)).Order(StringComparer.Ordinal))
            + Helpers + string.Join("\n\n", helpers.OrderBy(helper => helper.Key, StringComparer.Ordinal).Select(helper => helper.Key + Indented(helper.Value)))
            + Types + string.Join('\n', record.shapes.OrderBy(shape => shape.Key, StringComparer.Ordinal).Select(shape => $"{shape.Key} {shape.Value.Text}")) + "\n";
    }

    /// <summary>
    /// Listing the endpoints compiles every handler, to answer requests that never come here: half of the work of the test. The metadata is
    /// ready before that step, so it is taken out. It is a step inside ASP.NET: if a version changes it, the handlers are compiled again and
    /// the record is the same, but the test goes back to about 1 s, its time limit.
    /// </summary>
    private static void DoNotCompile(EndpointDataSource source)
    {
        if (source.GetType().GetField("_routeGroupBuilder", All)?.GetValue(source) is IEndpointRouteBuilder group)
            foreach (var one in group.DataSources) DoNotCompile(one);
        if (source.GetType().GetField("_routeEntries", All)?.GetValue(source) is not IList { Count: > 0 } entries) return;
        var compile = entries[0]!.GetType().GetProperty("CreateHandlerRequestDelegateFunc", All);
        if (compile?.PropertyType != typeof(Func<Delegate, RequestDelegateFactoryOptions, RequestDelegateMetadataResult?, RequestDelegateResult>) || !compile.CanWrite) return;
        Func<Delegate, RequestDelegateFactoryOptions, RequestDelegateMetadataResult?, RequestDelegateResult> none = (_, _, _) => new(_ => Task.CompletedTask, []);
        for (var at = 0; at < entries.Count; at++)
        {
            var entry = entries[at]!;       // a struct: changed in its box, then put back
            compile.SetValue(entry, none);
            entries[at] = entry;
        }
    }

    /// <summary>The record with the lines of each helper in every route that uses it: what the API answers, whatever the helpers are called.</summary>
    internal static string Open(string record)
    {
        if (record.Split(Helpers) is not [var routes, var rest] || rest.Split(Types) is not [var written, var types])
            throw new InvalidOperationException("O registro das rotas não tem as partes «ajudantes» e «tipos», uma vez cada.");
        var helpers = written.Split("\n\n", StringSplitOptions.RemoveEmptyEntries).Select(block => block.Split("\n  ")).ToDictionary(block => block[0], block => block[1..]);
        return string.Join("\n\n", routes.Split("\n\n").Select(block =>
        {
            var lines = block.Split("\n  ");
            var first = Array.FindIndex(lines, line => line.StartsWith(Uses, StringComparison.Ordinal));
            if (first < 0) return block;
            return string.Join("\n  ", lines[..first]) + Indented(lines[first..].SelectMany(line => line.StartsWith(Uses, StringComparison.Ordinal) ? helpers[line[Uses.Length..]] : [line]).Distinct());
        }).Order(StringComparer.Ordinal)) + Types + types;
    }

    private static string Indented(IEnumerable<string> lines) => string.Concat(lines.Order(StringComparer.Ordinal).Select(line => "\n  " + line));

    /// <summary>
    /// What each helper gives to all the routes that go through it, when that is more than one line in more than one route. Only what is in
    /// every one of them, so taking these lines from the route and naming the helper there never says more or less than the route did.
    /// </summary>
    private static Dictionary<string, HashSet<string>> Shared(Route[] routes)
    {
        var shared = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        foreach (var helper in routes.SelectMany(route => route.Helpers.Select(helper => (helper.Key, Lines: helper.Value.Intersect(route.Lines)))).GroupBy(helper => helper.Key))
        {
            var lines = helper.Skip(1).Aggregate(helper.First().Lines, (all, one) => all.Intersect(one.Lines)).ToHashSet(StringComparer.Ordinal);
            if (helper.Count() > 1 && lines.Count > 1) shared[helper.Key] = lines;
        }

        // Of two that give the same, the one inside: it is the one of more routes.
        var many = routes.SelectMany(route => route.Helpers.Keys).CountBy(name => name).ToDictionary();
        shared = shared.OrderByDescending(helper => helper.Value.Count).ThenByDescending(helper => many[helper.Key]).ThenBy(helper => helper.Key, StringComparer.Ordinal)
            .ToDictionary(StringComparer.Ordinal);
        var used = routes.SelectMany(route => Used(route, shared)).CountBy(name => name).ToDictionary();
        return shared.Where(helper => used.GetValueOrDefault(helper.Key) > 1).ToDictionary(StringComparer.Ordinal);
    }

    /// <summary>The helpers a route names, in the order of <paramref name="shared"/>: not the ones another of them already says whole.</summary>
    private static List<string> Used(Route route, Dictionary<string, HashSet<string>> shared)
    {
        var used = new List<string>();
        foreach (var name in shared.Keys.Where(route.Helpers.ContainsKey))
            if (!used.Exists(other => shared[name].IsSubsetOf(shared[other]))) used.Add(name);
        return used;
    }

    private static string Written(Route route, Dictionary<string, HashSet<string>> shared)
    {
        var used = Used(route, shared);
        return route.Head + Indented(used.Select(name => Uses + name)) + Indented(route.Lines.Except(used.SelectMany(name => shared[name])));
    }

    private Route Describe(RouteEndpoint route, IServiceProviderIsService known)
    {
        var handler = route.Metadata.GetMetadata<MethodInfo>() ?? throw new InvalidOperationException($"{route.RoutePattern.RawText}: rota sem método");
        var text = new StringBuilder().Append(route.RoutePattern.RawText).Append(' ')
            .AppendJoin(',', route.Metadata.GetMetadata<IHttpMethodMetadata>()?.HttpMethods ?? ["*"]);
        if (route.Metadata.GetMetadata<IEndpointSummaryMetadata>()?.Summary is { Length: > 0 } purpose) text.Append($"\n  {Purpose}{purpose}");
        var accepts = route.Metadata.GetMetadata<IAcceptsMetadata>();
        var path = route.RoutePattern.Parameters.Select(parameter => parameter.Name).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var nullable = new NullabilityInfoContext();        // not for more than one thread
        foreach (var parameter in handler.GetParameters())
        {
            var type = parameter.ParameterType;
            if (OfTheServer.Contains(type) || known.IsService(type) || parameter.IsDefined(typeof(Microsoft.AspNetCore.Mvc.FromServicesAttribute))) continue;
            var where = path.Contains(parameter.Name!) ? "endereço" : accepts?.RequestType == type ? "corpo" : "consulta";
            var optional = parameter.HasDefaultValue || nullable.Create(parameter).WriteState == NullabilityState.Nullable;
            text.Append($"\n  {where} {parameter.Name}: {Name(type)}{(optional ? "?" : "")}");
        }
        if (accepts is not null) text.Append($"\n  aceita {string.Join(',', accepts.ContentTypes)} {(accepts.RequestType is { } body ? Name(body) : "")}".TrimEnd());
        if (route.Metadata.GetMetadata<IRequestSizeLimitMetadata>()?.MaxRequestBodySize is { } limit) text.Append($"\n  até {limit} bytes");
        foreach (var declared in route.Metadata.GetOrderedMetadata<IProducesResponseTypeMetadata>())
            text.Append($"\n  declara {declared.StatusCode} {(declared.Type is { } type ? Name(type) : "")}".TrimEnd());
        var (lines, helpers) = Read(handler);
        return new(text.ToString(), lines, helpers);
    }

    /// <summary>What the code of the handler reads and answers, in all and by each method with a name that it goes through.</summary>
    private (HashSet<string> Lines, Dictionary<string, HashSet<string>> Helpers) Read(MethodInfo handler)
    {
        var steps = new Dictionary<MethodBase, (List<string> Found, List<string> Made, List<MethodBase> Next)>();
        var left = new Stack<MethodBase>([handler]);
        while (left.TryPop(out var method))
        {
            if (steps.ContainsKey(method)) continue;
            var step = steps[method] = Step(handler, method);
            foreach (var next in step.Next) left.Push(next);
        }

        HashSet<string> From(MethodBase start)
        {
            var seen = new HashSet<MethodBase>([start]);
            var reached = new List<MethodBase>([start]);
            for (var at = 0; at < reached.Count; at++) reached.AddRange(steps[reached[at]].Next.Where(seen.Add));
            var found = reached.SelectMany(method => steps[method].Found).ToHashSet(StringComparer.Ordinal);
            if (start == handler && !IsResult(handler.ReturnType) && Unwrapped(handler.ReturnType) is var direct && direct != typeof(void) && direct != typeof(Task))
                found.Add($"responde {Name(direct)}");
            found.UnionWith(reached.SelectMany(method => steps[method].Made).Where(one => !found.Any(line => line.Contains(one, StringComparison.Ordinal))).Select(one => $"monta {one}").ToArray());
            return found;
        }

        // Two methods of one name (overloads, or a generic one with two types) are one helper: what both give.
        return (From(handler), steps.Keys.Where(method => method != handler && !method.Name.StartsWith('<')).GroupBy(method => $"{Plain(method.DeclaringType!)}.{method.Name}")
            .ToDictionary(helper => helper.Key, helper => helper.Select(From).Aggregate((all, one) => { all.IntersectWith(one); return all; })));
    }

    /// <summary>What one method reads, answers and builds, and the methods to follow from it.</summary>
    private (List<string> Found, List<string> Made, List<MethodBase> Next) Step(MethodInfo handler, MethodBase method)
    {
        var (found, made, next) = (new List<string>(), new List<string>(), new List<MethodBase>());
        foreach (var called in CallsOf(method))
        {
            if (called.IsConstructor)
            {
                // An anonymous object that leaves as «object» is only seen where it is made.
                if (IsAnonymous(called.DeclaringType!)) made.Add(Name(called.DeclaringType!));
                continue;
            }

            var types = called.IsGenericMethod ? called.GetGenericArguments() : [];
            if (called.DeclaringType == typeof(Results) || called.DeclaringType == typeof(TypedResults))
                found.Add($"responde {called.Name}{(types.Length > 0 ? $" {string.Join(", ", types.Select(Name))}" : "")}");
            else if (called.Name.StartsWith("Serialize", StringComparison.Ordinal) && types.Length == 1) found.Add($"escreve {Name(types[0])}");
            else if ((called.Name.StartsWith("Deserialize", StringComparison.Ordinal) || called.Name.StartsWith("ReadFromJson", StringComparison.Ordinal)) && types.Length == 1)
                found.Add($"lê {Name(types[0])}");
            else if (Follows(handler, called)) next.Add(called);
        }
        return (found, made, next);
    }

    /// <summary>Most handlers go through the same few helpers, and resolving a call is slow.</summary>
    private MethodBase[] CallsOf(MethodBase method) => calls.GetOrAdd(method, one => [.. Called(Body(one)).Distinct()]);

    private static bool IsAnonymous(Type type) => type.Name.StartsWith("<>f__Anonymous", StringComparison.Ordinal);

    private static Type Outermost(Type type) => type.DeclaringType is { } outer ? Outermost(outer) : type;

    /// <summary>The code of the endpoint itself: its lambdas and helpers, and whoever gets the raw request to read.</summary>
    private static bool Follows(MethodInfo handler, MethodBase called)
    {
        if (called.DeclaringType?.Assembly != handler.DeclaringType!.Assembly || called.IsAbstract) return false;
        return called.Name.StartsWith('<') || Outermost(called.DeclaringType) == Outermost(handler.DeclaringType) || called is MethodInfo method && IsResult(method.ReturnType)
            || called.GetParameters().Any(parameter => parameter.ParameterType == typeof(HttpRequest) || parameter.ParameterType == typeof(JsonElement) || parameter.ParameterType == typeof(byte[]));
    }

    /// <summary>The written body: of an async method, the one the compiler moved to a type of its own.</summary>
    private static MethodBase Body(MethodBase method)
    {
        if (method.GetCustomAttribute<StateMachineAttribute>()?.StateMachineType is not { } machine) return method;
        Type[] types = [.. method.DeclaringType!.GetGenericArguments(), .. method.IsGenericMethod ? method.GetGenericArguments() : []];
        return (machine.IsGenericTypeDefinition ? machine.MakeGenericType(types) : machine).GetMethod("MoveNext", All)!;
    }

    private static IEnumerable<MethodBase> Called(MethodBase method)
    {
        if (method.GetMethodBody()?.GetILAsByteArray() is not { } code) yield break;
        var ofType = method.DeclaringType!.GetGenericArguments();
        var ofMethod = method.IsGenericMethod ? method.GetGenericArguments() : null;
        for (var at = 0; at < code.Length;)
        {
            var value = (short)code[at++];
            if (value == 0xFE) value = unchecked((short)(0xFE00 | code[at++]));
            var kind = Codes[value].OperandType;
            if (kind == OperandType.InlineMethod) yield return method.Module.ResolveMethod(BitConverter.ToInt32(code, at), ofType, ofMethod)!;
            at += kind switch
            {
                OperandType.InlineNone => 0,
                OperandType.ShortInlineBrTarget or OperandType.ShortInlineI or OperandType.ShortInlineVar => 1,
                OperandType.InlineVar => 2,
                OperandType.InlineI8 or OperandType.InlineR => 8,
                OperandType.InlineSwitch => 4 + 4 * BitConverter.ToInt32(code, at),
                _ => 4,
            };
        }
    }

    private static Type Unwrapped(Type type) => type.IsGenericType && type.GetGenericTypeDefinition() is var open && (open == typeof(Task<>) || open == typeof(ValueTask<>))
        ? type.GetGenericArguments()[0] : type;

    private static bool IsResult(Type type) => typeof(IResult).IsAssignableFrom(Unwrapped(type));

    /// <summary>The name of a type in JSON terms; the fields of an object go to the list of types, once.</summary>
    private string Name(Type type) => names.GetOrAdd(type, Written);

    private string Written(Type type)
    {
        if (Simple.TryGetValue(type, out var simple)) return simple;
        if (Nullable.GetUnderlyingType(type) is { } inner) return Name(inner) + "?";
        if (type.IsEnum) return $"{Plain(type)}({string.Join('|', Enum.GetNames(type))})";
        if (type.IsGenericParameter || type.Assembly == typeof(object).Assembly && !type.IsGenericType && !type.IsArray || type == typeof(JsonElement)) return type.Name;
        var info = json.TypeInfoResolver!.GetTypeInfo(type, json)!;
        if (info.Kind == JsonTypeInfoKind.Enumerable) return Name(info.ElementType!) + "[]";
        if (info.Kind == JsonTypeInfoKind.Dictionary) return $"{{{Name(info.KeyType!)}: {Name(info.ElementType!)}}}";
        if (info.Kind == JsonTypeInfoKind.None) return Plain(type);
        if (IsAnonymous(type)) return Fields(info);
        var name = Plain(type);
        if (!shapes.TryAdd(name, (type, "")))       // before its fields: a type may contain itself
            return shapes[name].Type == type ? name : throw new InvalidOperationException($"Dois tipos com o nome {name}: {shapes[name].Type} e {type}.");
        shapes[name] = (type, Fields(info));
        return name;
    }

    private static string Plain(Type type) =>
        type.IsGenericType ? $"{type.Name.Split('`')[0]}<{string.Join(',', type.GetGenericArguments().Select(Plain))}>" : type.Name;

    private string Fields(JsonTypeInfo info)
    {
        var fields = info.Properties.Select(field => $"{field.Name}: {Name(field.PropertyType)}" +
            (field.IsGetNullable && !field.PropertyType.IsValueType ? "?" : "") + (field.IsRequired ? " obrigatório" : "") +
            (field.ShouldSerialize is null ? "" : " às vezes") + (field.Get is null ? " só entra" : "")).ToList();
        if (info.UnmappedMemberHandling == JsonUnmappedMemberHandling.Disallow) fields.Add("e mais nada");
        if (info.PolymorphismOptions is { } many)
            fields.AddRange(many.DerivedTypes.Select(one => $"{many.TypeDiscriminatorPropertyName}={one.TypeDiscriminator}: {Name(one.DerivedType)}"));
        return $"{{ {string.Join("; ", fields)} }}";
    }
}
