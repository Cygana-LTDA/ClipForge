using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Animation;

/// <summary>One <c>track</c> prop as written, with the range of its manifest entry.</summary>
internal sealed record AnimationTrackUse(string Path, JsonElement Value, double Min, double Max)
{
    /// <summary><c>/scenes/0/layers/2/props/x</c> is <c>x</c>.</summary>
    public string Prop => Path[(Path.LastIndexOf('/') + 1)..];

    /// <summary>The value walks a path beside it.</summary>
    public bool WalksPath { get; init; }

    /// <summary>That path; null when it has an error, which was reported on it.</summary>
    public MotionPath? Along { get; init; }
}

/// <summary>What a prop value may reference while it is validated.</summary>
internal sealed class AnimationPropEnvironment
{
    /// <summary>
    /// Validation of a manifest <c>default</c>: a color must be hex or a base token (so it works in
    /// any brand), asset/dataRef/layerRef defaults are refused because they depend on one
    /// project or one document, and a track is a fixed value because points depend on a duration.
    /// </summary>
    public static AnimationPropEnvironment ManifestDefault { get; } = new() { IsManifestDefault = true };

    public bool IsManifestDefault { get; private init; }

    /// <summary>Entry whose props are being read, for the message about a withdrawn value (<see cref="AnimationRetired"/>). Set by the document validator.</summary>
    public string? EntryId { get; set; }

    /// <summary>Colors of the document brand; null when the brand is unknown (token membership is then not checked).</summary>
    public IReadOnlyDictionary<string, string>? BrandColors { get; init; }

    /// <summary>Surfaces of the document brand; null when the brand is unknown or its manifest does not list them (not checked).</summary>
    public IReadOnlyList<string>? BrandSurfaces { get; init; }

    public IReadOnlyDictionary<Guid, string> Assets { get; init; } = new Dictionary<Guid, string>();

    /// <summary>Series ids of <c>data[]</c>; null when <c>data</c> itself is malformed, which suppresses the lookup.</summary>
    public IReadOnlySet<string>? DataIds { get; init; }

    /// <summary>
    /// Lowercase ids of the other layers of the scene being read; empty in a template scene. Null when a layer of the
    /// scene has no readable id, which suppresses the layerRef lookup. Set per layer by the document validator.
    /// </summary>
    public IReadOnlySet<string>? SiblingLayerIds { get; set; } = new HashSet<string>();

    /// <summary>The layers named by the props of the layer being read, for the hosting circles. Set with <see cref="SiblingLayerIds"/>.</summary>
    public List<AnimationLayerRefUse>? LayerRefs { get; set; }

    /// <summary>
    /// The track props of the template or element being read. They are checked by the document validator once the duration
    /// of the layer or scene is known (<see cref="AnimationPropValidator.CheckTrack"/>).
    /// </summary>
    public List<AnimationTrackUse> Tracks { get; set; } = [];

    /// <summary>Version of the document; null for a manifest default. Assets of kind <c>lottie</c> came with v2.</summary>
    public int? DocumentVersion { get; init; }

    /// <summary>Every dataRef value seen, for the <c>data.unused</c> warning.</summary>
    public HashSet<string> ReferencedData { get; } = new(StringComparer.Ordinal);
}

/// <summary>
/// Validates prop values against the manifest prop language and builds the resolved value with
/// defaults. The validator never repairs the document: a default fills only an absent optional
/// prop, only in the composition; <c>null</c> is not absence; a present invalid value is an error
/// even when a default exists. Defaults are applied recursively into objects and list items.
/// </summary>
internal static class AnimationPropValidator
{
    public static JsonObject ValidateProps(
        JsonElement obj,
        IReadOnlyDictionary<string, AnimationPropSchema> schema,
        string path,
        AnimationPropEnvironment environment,
        AnimationIssueSink sink)
    {
        foreach (var property in obj.EnumerateObject())
        {
            if (!schema.ContainsKey(property.Name))
            {
                sink.Error(AnimationIssueCodes.PropsUnknown, AnimationJsonPointer.Append(path, property.Name),
                    $"A prop \"{property.Name}\" não existe no manifesto deste template ou elemento.",
                    expected: AnimationFieldReader.Strings(schema.Keys),
                    hint: schema.Count == 0
                        ? "Este template ou elemento não tem props: use um objeto vazio."
                        : "Remova a prop ou use uma destas: " + string.Join(", ", schema.Keys) + ".");
            }
        }

        var resolved = new JsonObject();
        foreach (var (name, prop) in schema)
        {
            var propPath = AnimationJsonPointer.Append(path, name);
            if (obj.TryGetProperty(name, out var value))
            {
                resolved[name] = ValidateValue(value, prop, propPath, environment, sink);
                if (prop.Along is { } along && !environment.IsManifestDefault && environment.Tracks is [.., var use] && use.Path == propPath)
                {
                    environment.Tracks[^1] = use with { WalksPath = true, Along = obj.TryGetProperty(along, out var walked) ? MotionPath.Resolve(walked).Path : null };
                }
            }
            else if (prop.Required)
            {
                sink.Error(AnimationIssueCodes.PropsRequired, propPath,
                    $"A prop obrigatória \"{name}\" está ausente.",
                    expected: JsonValue.Create(prop.Type),
                    hint: DescribeExpectation(prop));
            }
            else if (prop.Default is { } defaultValue)
            {
                resolved[name] = ResolveDefault(prop, defaultValue);
            }
        }

        return resolved;
    }

    /// <summary>Returns the resolved value (best effort when there are errors), or null after a type error.</summary>
    public static JsonNode? ValidateValue(
        JsonElement value,
        AnimationPropSchema prop,
        string path,
        AnimationPropEnvironment environment,
        AnimationIssueSink sink)
    {
        switch (prop.Type)
        {
            case AnimationPropSchema.Text:
            case AnimationPropSchema.RichText:
                if (!RequireKind(value, JsonValueKind.String, prop, path, sink))
                {
                    return null;
                }

                var text = value.GetString()!;
                ValidateText(text, prop, path, sink);
                return JsonValue.Create(text);

            case AnimationPropSchema.Number:
            case AnimationPropSchema.Integer:
                return ValidateNumber(value, prop, path, sink);

            case AnimationPropSchema.Boolean:
                if (value.ValueKind is JsonValueKind.True or JsonValueKind.False)
                {
                    return JsonValue.Create(value.ValueKind == JsonValueKind.True);
                }

                TypeError(value, prop, path, sink);
                return null;

            case AnimationPropSchema.Enum:
                if (!RequireKind(value, JsonValueKind.String, prop, path, sink))
                {
                    return null;
                }

                var option = value.GetString()!;
                if (!prop.Values!.Contains(option, StringComparer.Ordinal))
                {
                    sink.Error(AnimationIssueCodes.PropsEnumInvalid, path,
                        AnimationRetired.Value(environment.EntryId, option) ?? $"\"{option}\" não é um valor aceito.",
                        expected: AnimationFieldReader.Strings(prop.Values!), actual: JsonValue.Create(option),
                        hint: "Use exatamente um destes valores: " + string.Join(", ", prop.Values!) + ".");
                }
                else if (prop.BrandSurface && environment.BrandSurfaces is { } surfaces && !surfaces.Contains(option, StringComparer.Ordinal))
                {
                    // Values lists the surfaces of every kit: without this, the one of another brand only fails in the render.
                    sink.Error(AnimationIssueCodes.PropsEnumInvalid, path,
                        $"A marca do documento não tem a superfície \"{option}\".",
                        expected: AnimationFieldReader.Strings(surfaces), actual: JsonValue.Create(option),
                        hint: "Use uma superfície desta marca: " + string.Join(", ", surfaces) + ".");
                }

                return JsonValue.Create(option);

            case AnimationPropSchema.Color:
                if (!RequireKind(value, JsonValueKind.String, prop, path, sink))
                {
                    return null;
                }

                var color = value.GetString()!;
                ValidateColor(color, path, environment, sink);
                return JsonValue.Create(color);

            case AnimationPropSchema.Asset:
                if (!RequireKind(value, JsonValueKind.String, prop, path, sink))
                {
                    return null;
                }

                var assetId = value.GetString()!;
                ValidateAsset(assetId, prop, path, environment, sink);
                return JsonValue.Create(assetId);

            case AnimationPropSchema.DataRef:
                if (!RequireKind(value, JsonValueKind.String, prop, path, sink))
                {
                    return null;
                }

                var seriesId = value.GetString()!;
                ValidateDataRef(seriesId, path, environment, sink);
                return JsonValue.Create(seriesId);

            case AnimationPropSchema.LayerRef:
                if (!RequireKind(value, JsonValueKind.String, prop, path, sink))
                {
                    return null;
                }

                var layerId = value.GetString()!;
                if (environment.IsManifestDefault || (environment.SiblingLayerIds is { } layers && !layers.Contains(layerId.ToLowerInvariant())))
                {
                    sink.Error(AnimationIssueCodes.PropsLayerRefNotFound, path,
                        $"\"{layerId}\" não é o id de outra camada desta cena.",
                        actual: JsonValue.Create(layerId),
                        hint: "Aponte o id (UUID) de outra camada da mesma cena. Uma camada não hospeda a si mesma.");
                }
                else
                {
                    environment.LayerRefs?.Add(new(path, layerId.ToLowerInvariant()));
                }

                return JsonValue.Create(layerId);

            case AnimationPropSchema.Track:
                if (!RequireKind(value, JsonValueKind.Object, prop, path, sink))
                {
                    return null;
                }

                var use = new AnimationTrackUse(path, value, prop.Min!.Value, prop.Max!.Value);
                if (!environment.IsManifestDefault)
                {
                    environment.Tracks.Add(use);
                }
                else if (new[] { "points", "repeat", "wobble" }.Any(key => value.TryGetProperty(key, out _)))
                {
                    sink.Error(AnimationIssueCodes.PropsType, path, "O default de um valor animado é fixo: { \"value\": 0 }.");
                }
                else
                {
                    CheckTrack(use, new MotionTiming(null), sink);
                }

                return AnimationStrictJson.ToNode(value);

            case AnimationPropSchema.Path:
                if (!RequireKind(value, JsonValueKind.Object, prop, path, sink))
                {
                    return null;
                }

                foreach (var issue in MotionPath.Resolve(value).Issues)
                {
                    sink.Error(issue.Code, path + issue.Path, issue.Message);
                }

                return AnimationStrictJson.ToNode(value);

            case AnimationPropSchema.Pattern:
                if (!RequireKind(value, JsonValueKind.Object, prop, path, sink))
                {
                    return null;
                }

                foreach (var issue in MotionPattern.Resolve(value).Issues)
                {
                    sink.Error(issue.Code, path + issue.Path, issue.Message);
                }

                return AnimationStrictJson.ToNode(value);

            case AnimationPropSchema.List:
                return ValidateList(value, prop, path, environment, sink);

            case AnimationPropSchema.Object:
                if (!RequireKind(value, JsonValueKind.Object, prop, path, sink))
                {
                    return null;
                }

                return ValidateProps(value, prop.Fields!, path, environment, sink);

            default:
                // The manifest parser rejects unknown types, so this is a programming error.
                throw new InvalidOperationException($"Tipo de prop desconhecido: {prop.Type}.");
        }
    }

    /// <summary>
    /// Reports the errors of a track prop and returns it with its points on frames, or null (an error, or timing not
    /// known). Twin of <c>checkTrack</c> in animation/src/validate/props.ts.
    /// </summary>
    public static MotionTrack? CheckTrack(AnimationTrackUse use, MotionTiming timing, AnimationIssueSink sink)
    {
        var (track, issues) = MotionTrack.Resolve(use.Value, timing with
        {
            Prop = use.Prop,
            NodeAt = use.Along is null ? null : use.Along.NodeShare,
            NodesUnknown = use.WalksPath && use.Along is null,
        });
        if (track is not null)
        {
            issues = track.RangeIssues(use.Min, use.Max);
        }

        foreach (var issue in issues)
        {
            sink.Error(issue.Code, use.Path + issue.Path, issue.Message);
        }

        return issues.Count > 0 ? null : track;
    }

    /// <summary>
    /// A validated default as it enters the composition, with nested defaults applied. The
    /// manifest parser already proved the default valid, so no issue can come out of here.
    /// </summary>
    public static JsonNode? ResolveDefault(AnimationPropSchema prop, JsonElement defaultValue) =>
        ValidateValue(defaultValue, prop, "", AnimationPropEnvironment.ManifestDefault, new AnimationIssueSink());

    /// <summary>
    /// Parses <c>[[keyword]]</c> markup: no nesting, no empty keyword, no line break inside a
    /// keyword and no stray marker. Markers are matched left to right; single brackets are text.
    /// </summary>
    public static bool TryParseRichText(string raw, out string visible, out int keywords, out string? problem)
    {
        var builder = new StringBuilder(raw.Length);
        var open = false;
        var keywordLength = 0;
        keywords = 0;
        problem = null;
        for (var i = 0; i < raw.Length; i++)
        {
            var c = raw[i];
            var pair = i + 1 < raw.Length && raw[i + 1] == c;
            if (c == '[' && pair)
            {
                if (open)
                {
                    problem = "palavra-chave aninhada: \"[[\" dentro de outra palavra-chave";
                    break;
                }

                open = true;
                keywordLength = 0;
                i++;
                continue;
            }

            if (c == ']' && pair)
            {
                if (!open)
                {
                    problem = "\"]]\" sem \"[[\" correspondente";
                    break;
                }

                if (keywordLength == 0)
                {
                    problem = "palavra-chave vazia \"[[]]\"";
                    break;
                }

                open = false;
                keywords++;
                i++;
                continue;
            }

            if (open && c == '\n')
            {
                problem = "quebra de linha dentro de uma palavra-chave";
                break;
            }

            if (open)
            {
                keywordLength++;
            }

            builder.Append(c);
        }

        if (problem is null && open)
        {
            problem = "\"[[\" sem \"]]\" correspondente";
        }

        visible = builder.ToString();
        return problem is null;
    }

    /// <summary>
    /// Visible text of every text and richText value of resolved props (defaults included), recursively, for
    /// <c>text.reading_speed</c>. A richText value contributes its visible text; one that does not parse, its raw string.
    /// </summary>
    public static List<string> VisibleTexts(JsonObject resolved, IReadOnlyDictionary<string, AnimationPropSchema> schema)
    {
        var texts = new List<string>();
        CollectVisibleTexts(resolved, schema, texts);
        return texts;
    }

    private static void CollectVisibleTexts(JsonObject resolved, IReadOnlyDictionary<string, AnimationPropSchema> schema, List<string> texts)
    {
        foreach (var (name, prop) in schema)
        {
            if (resolved.TryGetPropertyValue(name, out var node))
            {
                CollectVisibleTexts(node, prop, texts);
            }
        }
    }

    private static void CollectVisibleTexts(JsonNode? node, AnimationPropSchema prop, List<string> texts)
    {
        switch (prop.Type)
        {
            case AnimationPropSchema.Text when node is JsonValue value && value.TryGetValue<string>(out var text):
                texts.Add(text);
                break;
            case AnimationPropSchema.RichText when node is JsonValue value && value.TryGetValue<string>(out var rich):
                texts.Add(TryParseRichText(rich, out var visible, out _, out _) ? visible : rich);
                break;
            case AnimationPropSchema.List when node is JsonArray items:
                foreach (var item in items)
                {
                    CollectVisibleTexts(item, prop.Of!, texts);
                }

                break;
            case AnimationPropSchema.Object when node is JsonObject fields:
                CollectVisibleTexts(fields, prop.Fields!, texts);
                break;
        }
    }

    /// <summary>
    /// Words the viewer reads for the first time, for <c>text.reading_speed</c> (user decision of 17/12/2026). A text
    /// value identical (ordinal string equality) to one already on screen in the previous scene does not count, and a
    /// value repeated inside the same props counts once. A persistent stage therefore does not warn: the node labels of
    /// <c>flow.handoff</c> travel unchanged between scenes, and map country codes repeat across keyframes, focus and scenes. Whole values are compared, not words, so a title that changes one
    /// word counts in full. Only the warning changes; validity, the composition and the pixels do not. MIRRORS
    /// <c>countNewWords</c> in animation/src/validate/props.ts; the shared fixture
    /// <c>reading-speed-persistent-text</c> keeps both in step.
    /// </summary>
    public static int CountNewWords(IEnumerable<string> texts, IReadOnlySet<string> alreadyOnScreen)
    {
        var seen = new HashSet<string>(alreadyOnScreen, StringComparer.Ordinal);
        var total = 0;
        foreach (var text in texts)
        {
            if (seen.Add(text))
            {
                total += CountWords(text);
            }
        }

        return total;
    }

    /// <summary>Words are runs of non-whitespace separated by Unicode white space.</summary>
    public static int CountWords(string text)
    {
        var count = 0;
        var inWord = false;
        foreach (var c in text)
        {
            if (char.IsWhiteSpace(c))
            {
                inWord = false;
            }
            else if (!inWord)
            {
                inWord = true;
                count++;
            }
        }

        return count;
    }

    private static void ValidateText(string raw, AnimationPropSchema prop, string path, AnimationIssueSink sink)
    {
        // Category Cc only (all in the BMP); \n is the single allowed control character.
        var controlIndex = FindControl(raw);
        if (controlIndex >= 0)
        {
            var control = raw[controlIndex];
            sink.Error(AnimationIssueCodes.PropsTextInvalidChar, path,
                $"O texto contém o caractere de controle U+{((int)control).ToString("X4", CultureInfo.InvariantCulture)}.",
                actual: JsonValue.Create("U+" + ((int)control).ToString("X4", CultureInfo.InvariantCulture)),
                hint: "Só \\n é aceito entre os caracteres de controle. Troque tabulação por espaço e remova \\r.");
        }

        var visible = raw;
        if (prop.Type == AnimationPropSchema.RichText)
        {
            if (!TryParseRichText(raw, out visible, out var keywords, out var problem))
            {
                sink.Error(AnimationIssueCodes.PropsRichTextMarkup, path,
                    $"Marcação [[ ]] inválida: {problem}.",
                    actual: JsonValue.Create(raw),
                    hint: "Marque cada palavra-chave como [[texto]], sem aninhar, sem vazio e sem quebra de linha dentro.");
                return;
            }

            if (prop.MaxKeywords is { } maxKeywords && keywords > maxKeywords)
            {
                sink.Error(AnimationIssueCodes.PropsRichTextTooManyKeywords, path,
                    $"O texto tem {keywords.ToString(CultureInfo.InvariantCulture)} palavras-chave; o máximo é {maxKeywords.ToString(CultureInfo.InvariantCulture)}.",
                    expected: JsonValue.Create(maxKeywords), actual: JsonValue.Create(keywords),
                    hint: "Destaque menos trechos com [[ ]].");
            }
        }

        var length = AnimationFormats.CodePointCount(visible);
        if (length < prop.EffectiveMinChars)
        {
            sink.Error(AnimationIssueCodes.PropsTextTooShort, path,
                $"O texto tem {length.ToString(CultureInfo.InvariantCulture)} caracteres visíveis; o mínimo é {prop.EffectiveMinChars.ToString(CultureInfo.InvariantCulture)}.",
                expected: AnimationFieldReader.Range(prop.EffectiveMinChars, prop.MaxChars!.Value), actual: JsonValue.Create(length),
                hint: "Escreva o texto ou remova a prop se ela for opcional.");
        }
        else if (length > prop.MaxChars)
        {
            sink.Error(AnimationIssueCodes.PropsTextTooLong, path,
                $"O texto tem {length.ToString(CultureInfo.InvariantCulture)} caracteres visíveis; o máximo é {prop.MaxChars.Value.ToString(CultureInfo.InvariantCulture)}.",
                expected: AnimationFieldReader.Range(prop.EffectiveMinChars, prop.MaxChars.Value), actual: JsonValue.Create(length),
                hint: "Encurte o texto. A contagem é por code point (um emoji vale 1) e ignora a marcação [[ ]].");
        }

        var lines = visible.Count(c => c == '\n') + 1;
        if (lines > prop.MaxLines)
        {
            sink.Error(AnimationIssueCodes.PropsTextTooManyLines, path,
                $"O texto tem {lines.ToString(CultureInfo.InvariantCulture)} linhas; o máximo é {prop.MaxLines.Value.ToString(CultureInfo.InvariantCulture)}.",
                expected: JsonValue.Create(prop.MaxLines.Value), actual: JsonValue.Create(lines),
                hint: "Cada \\n abre uma linha. Junte linhas ou encurte o texto.");
        }
    }

    private static int FindControl(string text)
    {
        for (var i = 0; i < text.Length; i++)
        {
            if (char.IsControl(text[i]) && text[i] != '\n')
            {
                return i;
            }
        }

        return -1;
    }

    private static JsonNode? ValidateNumber(JsonElement value, AnimationPropSchema prop, string path, AnimationIssueSink sink)
    {
        if (!RequireKind(value, JsonValueKind.Number, prop, path, sink))
        {
            return null;
        }

        if (!AnimationStrictJson.TryGetFinite(value, out var number))
        {
            new AnimationFieldReader(sink).NotFinite(path, value);
            return null;
        }

        if (prop.Type == AnimationPropSchema.Integer && Math.Floor(number) != number)
        {
            sink.Error(AnimationIssueCodes.PropsIntegerNotInteger, path,
                $"O valor {value.GetRawText()} tem parte fracionária; a prop é inteira.",
                actual: JsonValue.Create(number),
                hint: "Use um número inteiro (90 ou 90.0).");
            return JsonValue.Create(number);
        }

        if (number < prop.Min || number > prop.Max)
        {
            sink.Error(AnimationIssueCodes.PropsNumberOutOfRange, path,
                $"O valor {AnimationFieldReader.Num(number)} está fora do intervalo de {AnimationFieldReader.Num(prop.Min!.Value)} a {AnimationFieldReader.Num(prop.Max!.Value)}.",
                expected: AnimationFieldReader.Range(prop.Min!.Value, prop.Max!.Value), actual: JsonValue.Create(number),
                hint: "O intervalo é fechado: os dois extremos são aceitos.");
        }

        return JsonValue.Create(number);
    }

    private static void ValidateColor(string color, string path, AnimationPropEnvironment environment, AnimationIssueSink sink)
    {
        if (AnimationFormats.IsHexColor(color))
        {
            return;
        }

        if (!AnimationFormats.IsToken(color))
        {
            sink.Error(AnimationIssueCodes.PropsColorInvalid, path,
                $"\"{color}\" não é #RRGGBB nem um token de cor bem formado.",
                actual: JsonValue.Create(color),
                hint: "Use #RRGGBB com seis dígitos hexadecimais (não #RGB) ou um token da marca, como \"accent\".");
            return;
        }

        if (environment.IsManifestDefault)
        {
            if (!AnimationFormats.BaseColorTokens.Contains(color))
            {
                sink.Error(AnimationIssueCodes.PropsColorUnknownToken, path,
                    $"O token \"{color}\" não é um token base.",
                    expected: AnimationFieldReader.Strings(AnimationFormats.BaseColorTokens), actual: JsonValue.Create(color));
            }

            return;
        }

        if (environment.BrandColors is { } colors && !colors.ContainsKey(color))
        {
            sink.Error(AnimationIssueCodes.PropsColorUnknownToken, path,
                $"O token \"{color}\" não existe nas cores da marca do documento.",
                expected: AnimationFieldReader.Strings(colors.Keys), actual: JsonValue.Create(color),
                hint: "Use um token da marca (veja expected) ou um hex #RRGGBB.");
        }
    }

    private static void ValidateAsset(string assetId, AnimationPropSchema prop, string path, AnimationPropEnvironment environment, AnimationIssueSink sink)
    {
        if (environment.IsManifestDefault)
        {
            sink.Error(AnimationIssueCodes.PropsAssetNotFound, path, "Um default não pode apontar um asset: assets são do projeto.");
            return;
        }

        if (!AnimationFormats.IsUuid(assetId) || !environment.Assets.TryGetValue(Guid.Parse(assetId), out var kind))
        {
            sink.Error(AnimationIssueCodes.PropsAssetNotFound, path,
                $"O asset \"{assetId}\" não existe no store deste projeto.",
                actual: JsonValue.Create(assetId),
                hint: "Importe o arquivo no projeto e use o UUID devolvido pela API.");
            return;
        }

        if (!prop.Kinds!.Contains(kind, StringComparer.Ordinal))
        {
            sink.Error(AnimationIssueCodes.PropsAssetKindNotAllowed, path,
                $"O asset \"{assetId}\" é do tipo \"{kind}\"; esta prop aceita {string.Join(", ", prop.Kinds!)}.",
                expected: AnimationFieldReader.Strings(prop.Kinds!), actual: JsonValue.Create(kind),
                hint: "Escolha um asset de um dos tipos aceitos.");
        }
        else if (kind == "lottie" && environment.DocumentVersion == AnimationComposition.FirstVersion)
        {
            sink.Error(AnimationIssueCodes.PropsAssetKindNotAllowed, path,
                "Um asset do tipo lottie exige o documento na versão 2.",
                actual: JsonValue.Create(kind),
                hint: "Mude version para 2: os demais campos continuam iguais.");
        }
    }

    private static void ValidateDataRef(string seriesId, string path, AnimationPropEnvironment environment, AnimationIssueSink sink)
    {
        if (environment.IsManifestDefault)
        {
            sink.Error(AnimationIssueCodes.PropsDataRefNotFound, path, "Um default não pode apontar uma série: séries são do documento.");
            return;
        }

        environment.ReferencedData.Add(seriesId);
        if (environment.DataIds is { } ids && !ids.Contains(seriesId))
        {
            sink.Error(AnimationIssueCodes.PropsDataRefNotFound, path,
                $"A série \"{seriesId}\" não existe em data[].",
                expected: AnimationFieldReader.Strings(ids.Order(StringComparer.Ordinal)), actual: JsonValue.Create(seriesId),
                hint: "Use o id de uma série de data[] ou acrescente a série com fonte.");
        }
    }

    private static JsonNode? ValidateList(JsonElement value, AnimationPropSchema prop, string path, AnimationPropEnvironment environment, AnimationIssueSink sink)
    {
        if (!RequireKind(value, JsonValueKind.Array, prop, path, sink))
        {
            return null;
        }

        var count = value.GetArrayLength();
        if (count < prop.Min || count > prop.Max)
        {
            sink.Error(AnimationIssueCodes.PropsListLength, path,
                $"A lista tem {count.ToString(CultureInfo.InvariantCulture)} itens; o aceito é de {AnimationFieldReader.Num(prop.Min!.Value)} a {AnimationFieldReader.Num(prop.Max!.Value)}.",
                expected: AnimationFieldReader.Range(prop.Min!.Value, prop.Max!.Value), actual: JsonValue.Create(count));
        }

        var items = new JsonArray();
        var index = 0;
        foreach (var item in value.EnumerateArray())
        {
            items.Add(ValidateValue(item, prop.Of!, AnimationJsonPointer.Append(path, index++), environment, sink));
        }

        return items;
    }

    private static bool RequireKind(JsonElement value, JsonValueKind kind, AnimationPropSchema prop, string path, AnimationIssueSink sink)
    {
        if (value.ValueKind == kind)
        {
            return true;
        }

        TypeError(value, prop, path, sink);
        return false;
    }

    private static void TypeError(JsonElement value, AnimationPropSchema prop, string path, AnimationIssueSink sink) =>
        sink.Error(AnimationIssueCodes.PropsType, path,
            $"A prop é do tipo {prop.Type}, mas recebeu {AnimationStrictJson.KindName(value.ValueKind)}.",
            expected: JsonValue.Create(prop.Type),
            actual: JsonValue.Create(AnimationStrictJson.KindName(value.ValueKind)),
            hint: value.ValueKind == JsonValueKind.Null
                ? "null não equivale a ausência e não recebe default: remova a prop para usar o default."
                : DescribeExpectation(prop));

    private static string DescribeExpectation(AnimationPropSchema prop) => prop.Type switch
    {
        AnimationPropSchema.Text => $"Espera uma string de {prop.EffectiveMinChars} a {prop.MaxChars} caracteres e até {prop.MaxLines} linhas.",
        AnimationPropSchema.RichText => $"Espera uma string com palavras-chave em [[ ]], de {prop.EffectiveMinChars} a {prop.MaxChars} caracteres visíveis.",
        AnimationPropSchema.Number => $"Espera um número de {AnimationFieldReader.Num(prop.Min!.Value)} a {AnimationFieldReader.Num(prop.Max!.Value)}.",
        AnimationPropSchema.Integer => $"Espera um inteiro de {AnimationFieldReader.Num(prop.Min!.Value)} a {AnimationFieldReader.Num(prop.Max!.Value)}.",
        AnimationPropSchema.Boolean => "Espera true ou false.",
        AnimationPropSchema.Enum => "Espera um destes valores: " + string.Join(", ", prop.Values!) + ".",
        AnimationPropSchema.Color => "Espera #RRGGBB ou um token de cor da marca.",
        AnimationPropSchema.Asset => "Espera o UUID de um asset do projeto (" + string.Join(", ", prop.Kinds!) + ").",
        AnimationPropSchema.DataRef => "Espera o id de uma série de data[].",
        AnimationPropSchema.LayerRef => "Espera o id de outra camada da mesma cena.",
        AnimationPropSchema.Track => $"Espera um valor animado, {{ \"value\": n }} ou {{ \"points\": [ … ] }}, de {AnimationFieldReader.Num(prop.Min!.Value)} a {AnimationFieldReader.Num(prop.Max!.Value)}.",
        AnimationPropSchema.Path => "Espera um caminho, { \"nodes\": [{ \"x\": 120, \"y\": 900 }, … ] }, em pixels do documento.",
        AnimationPropSchema.Pattern => "Espera a regra de um padrão, { \"count\": 12, \"seed\": 7, \"place\": { … }, \"time\": { … } }.",
        AnimationPropSchema.List => $"Espera uma lista de {AnimationFieldReader.Num(prop.Min!.Value)} a {AnimationFieldReader.Num(prop.Max!.Value)} itens do tipo {prop.Of!.Type}.",
        AnimationPropSchema.Object => "Espera um objeto com os campos: " + string.Join(", ", prop.Fields!.Keys) + ".",
        _ => "",
    };
}
