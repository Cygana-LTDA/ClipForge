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
/// The routes of an application as text: the method and the address, what each one takes, what it reads and answers, and the JSON fields of
/// every type that goes in or out. Types are written without their namespace, so a class that only changes folder changes nothing here.
/// </summary>
/// <remarks>
/// The handlers answer <see cref="IResult"/>, which says nothing of the body. The type is read from the compiled code: every
/// <c>Results.Ok(value)</c> keeps the type of its value there, also through the generic helpers that wrap a handler. What a service
/// reads or writes by hand, out of the endpoint, is not seen.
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

    // As the HTTP of the API writes: camelCase, and what the attributes of each type say.
    private readonly JsonSerializerOptions json = new(JsonSerializerDefaults.Web) { TypeInfoResolver = new DefaultJsonTypeInfoResolver() };
    private readonly SortedDictionary<string, (Type Type, string Text)> shapes = new(StringComparer.Ordinal);
    private readonly Dictionary<MethodBase, MethodBase[]> calls = [];
    private readonly Dictionary<Type, string> names = [];
    private readonly NullabilityInfoContext nullable = new();

    internal static string Of(WebApplication app)
    {
        var record = new RouteRecord();
        var known = app.Services.GetRequiredService<IServiceProviderIsService>();
        // ASP.NET compiles every handler to list its endpoints: half of the time of the test, when done by one thread.
        var routes = ((IEndpointRouteBuilder)app).DataSources.AsParallel().WithDegreeOfParallelism(4).SelectMany(source => source.Endpoints).ToArray().OfType<RouteEndpoint>()
            .Select(route => record.Describe(route, known)).Order(StringComparer.Ordinal).ToArray();
        return string.Join("\n\n", routes) + "\n\n---- tipos ----\n\n" + string.Join('\n', record.shapes.Select(shape => $"{shape.Key} {shape.Value.Text}")) + "\n";
    }

    private string Describe(RouteEndpoint route, IServiceProviderIsService known)
    {
        var handler = route.Metadata.GetMetadata<MethodInfo>() ?? throw new InvalidOperationException($"{route.RoutePattern.RawText}: rota sem método");
        var text = new StringBuilder().Append(route.RoutePattern.RawText).Append(' ')
            .AppendJoin(',', route.Metadata.GetMetadata<IHttpMethodMetadata>()?.HttpMethods ?? ["*"]);
        var accepts = route.Metadata.GetMetadata<IAcceptsMetadata>();
        var path = route.RoutePattern.Parameters.Select(parameter => parameter.Name).ToHashSet(StringComparer.OrdinalIgnoreCase);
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
        foreach (var line in Read(handler).Order(StringComparer.Ordinal)) text.Append("\n  ").Append(line);
        return text.ToString();
    }

    /// <summary>What the code of the handler reads and answers.</summary>
    private HashSet<string> Read(MethodInfo handler)
    {
        var found = new HashSet<string>(StringComparer.Ordinal);
        if (!IsResult(handler.ReturnType) && Unwrapped(handler.ReturnType) is var direct && direct != typeof(void) && direct != typeof(Task))
            found.Add($"responde {Name(direct)}");
        var made = new HashSet<string>(StringComparer.Ordinal);
        var seen = new HashSet<MethodBase>();
        var left = new Stack<MethodBase>([handler]);
        while (left.TryPop(out var method))
        {
            if (!seen.Add(method)) continue;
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
                else if (Follows(handler, called)) left.Push(called);
            }
        }
        found.UnionWith(made.Where(one => !found.Any(line => line.Contains(one, StringComparison.Ordinal))).Select(one => $"monta {one}").ToArray());
        return found;
    }

    /// <summary>Most handlers go through the same few helpers, and resolving a call is the slow part.</summary>
    private MethodBase[] CallsOf(MethodBase method) => calls.TryGetValue(method, out var known) ? known : calls[method] = [.. Called(Body(method)).Distinct()];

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
    private string Name(Type type) => names.TryGetValue(type, out var known) ? known : names[type] = Written(type);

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
        if (shapes.TryGetValue(name, out var known))
            return known.Type == type ? name : throw new InvalidOperationException($"Dois tipos com o nome {name}: {known.Type} e {type}.");
        shapes[name] = (type, "");          // before its fields: a type may contain itself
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
