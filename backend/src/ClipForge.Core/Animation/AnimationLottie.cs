using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClipForge.Core.Animation;

/// <summary>Size and length of an accepted Lottie; <see cref="Frames"/> counts whole frames at <see cref="FrameRate"/>.</summary>
public sealed record AnimationLottieInfo(double Width, double Height, double FrameRate, int Frames);

/// <summary><see cref="Info"/> exists only when there is no error.</summary>
public sealed record AnimationLottieResult(IReadOnlyList<AnimationIssue> Issues, AnimationLottieInfo? Info);

/// <summary>
/// Validator of a project asset of kind <c>lottie</c> (docs/index.html#animacao-assets): what the pinned lottie-web
/// (SVG player without expressions) draws the same way at any frame, in any seek order. Everything the player would
/// ignore, replace or fetch in silence is an error with the pointer of the offending node.
/// </summary>
/// <remarks>
/// Twin of <c>animation/src/validate/lottie.ts</c>, which the renderer runs again before drawing: same walk, same
/// limits and the same (code, path) set, checked by both over <c>animation/fixtures/lottie/cases.json</c>. The reason
/// of each rule is in the comments of the TypeScript file.
/// </remarks>
public static partial class AnimationLottie
{
    public const int MaxBytes = AnimationStrictJson.MaxBytes;
    public const int MaxSide = 8192;
    public const int MaxFrameRate = 120;
    public const int MaxSeconds = 600;
    /// <summary>Layers after every precomp is expanded: nested precomps multiply, so a small file could freeze the page.</summary>
    public const int MaxLayers = 2000;
    public const int MaxBlendMode = 15;

    /// <summary>Layer types the SVG player draws: precomp, solid, image, null, shape, text.</summary>
    public static readonly IReadOnlyList<int> LayerTypes = [0, 1, 2, 3, 4, 5];
    public static readonly IReadOnlyList<string> MaskModes = ["n", "a", "s", "i"];
    public static readonly IReadOnlyList<string> Transform3D = ["rx", "ry", "rz", "or"];

    /// <summary>Shape items the light player registers, with the properties it reads without checking.</summary>
    public static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> Shapes = new Dictionary<string, IReadOnlyList<string>>(StringComparer.Ordinal)
    {
        ["gr"] = [], ["sh"] = ["ks"], ["rc"] = ["s", "p", "r"], ["el"] = ["s", "p"], ["sr"] = ["p", "pt", "r", "or", "os"],
        ["fl"] = ["c", "o"], ["st"] = ["c", "o", "w"], ["gf"] = ["g", "s", "e", "o"], ["gs"] = ["g", "s", "e", "o", "w"], ["no"] = [],
        ["tr"] = [], ["tm"] = ["s", "e", "o"], ["rd"] = ["r"], ["pb"] = ["a"], ["zz"] = ["s", "r", "pt"], ["op"] = ["a", "ml"],
        ["rp"] = ["c", "o", "tr"],
    };

    // \z, not $: in .NET $ also matches before a final line feed, which JavaScript does not.
    [GeneratedRegex(@"^data:image/(?:png|jpeg|jpg|webp);base64,[A-Za-z0-9+/]+={0,2}\z", RegexOptions.CultureInvariant)]
    private static partial Regex EmbeddedImage();

    [GeneratedRegex(@"^#[0-9a-fA-F]{6}\z", RegexOptions.CultureInvariant)]
    private static partial Regex HexColor();

    [GeneratedRegex(@"^([0-9]{1,4})\.([0-9]{1,4})(?:\.([0-9]{1,4}))?\z", RegexOptions.CultureInvariant)]
    private static partial Regex Version();

    public static AnimationLottieResult Validate(ReadOnlyMemory<byte> utf8)
    {
        var sink = new AnimationIssueSink();
        using var document = AnimationStrictJson.Parse(utf8, sink);
        if (document is null) return new(sink.Items, null);
        if (document.RootElement.ValueKind != JsonValueKind.Object)
        {
            sink.Error(AnimationIssueCodes.LottieStructureInvalid, "", "A raiz de um Lottie é um objeto JSON.");
            return new(sink.Items, null);
        }

        var info = new Walk(sink).Run(document.RootElement);
        return new(sink.Items, sink.ErrorCount == 0 ? info : null);
    }

    private sealed class Comp(IReadOnlyList<JsonElement> layers, string path)
    {
        public IReadOnlyList<JsonElement> Layers { get; } = layers;
        public string Path { get; } = path;
    }

    private sealed class Walk(AnimationIssueSink sink)
    {
        /// <summary>Asset id → its layers (precomp) or null (image). The first of a repeated id wins, as in the player.</summary>
        private readonly Dictionary<string, Comp?> assets = new(StringComparer.Ordinal);
        private readonly Dictionary<string, (string Family, string Style)> fonts = new(StringComparer.Ordinal);
        private readonly HashSet<(string Family, string Style, string Character)> glyphs = [];

        public AnimationLottieInfo? Run(JsonElement root)
        {
            foreach (var property in root.EnumerateObject())
            {
                if (property.Name != "meta") Anywhere(property.Value, property.Name, AnimationJsonPointer.Append("", property.Name));
            }

            var info = Header(root);
            Flat(root, "");
            if (root.TryGetProperty("slots", out _)) Unsupported("/slots", "Slots (temas) não são aceitos: exporte com os valores finais.");
            ReadFonts(root);
            var comps = ReadAssets(root);
            if (List(root, "layers", "") is not { } main) return null;
            if (main.Count == 0) Structure("/layers", "layers está vazio: não há nada para desenhar.");
            var first = new Comp(main, "/layers");
            Layers(first);
            foreach (var comp in comps) Layers(comp);
            Expansion(first, comps);
            return info;
        }

        // ---- Helpers ------------------------------------------------------------------------------------------------

        private void Structure(string path, string message) => sink.Error(AnimationIssueCodes.LottieStructureInvalid, path, message);
        private void Unsupported(string path, string message) => sink.Error(AnimationIssueCodes.LottieFeatureUnsupported, path, message);
        private void Reference(string path, string message) => sink.Error(AnimationIssueCodes.LottieReferenceInvalid, path, message);
        private void Range(string path, string message) => sink.Error(AnimationIssueCodes.LottieRangeInvalid, path, message);
        private void MissingFont(string path, string reason) => sink.Error(AnimationIssueCodes.LottieFontNotEmbedded, path,
            $"{reason}: exporte com \"Glyphs\" ligado ou converta o texto em formas.");

        private static JsonElement? Get(JsonElement parent, string key) => parent.TryGetProperty(key, out var value) ? value : null;

        private JsonElement? Object(JsonElement? node, string path, string what)
        {
            if (node is { ValueKind: JsonValueKind.Object }) return node;
            Structure(path, $"{what} precisa ser um objeto.");
            return null;
        }

        private IReadOnlyList<JsonElement>? List(JsonElement parent, string key, string path)
        {
            if (Get(parent, key) is { ValueKind: JsonValueKind.Array } list) return list.EnumerateArray().ToArray();
            Structure(AnimationJsonPointer.Append(path, key), $"{key} precisa ser uma lista.");
            return null;
        }

        private double? Number(JsonElement parent, string key, string path)
        {
            var node = Get(parent, key);
            if (node is not { ValueKind: JsonValueKind.Number } number)
            {
                Structure(AnimationJsonPointer.Append(path, key), $"{key} precisa ser um número.");
                return null;
            }

            // A number that overflows a double was already reported by Anywhere.
            return AnimationStrictJson.TryGetFinite(number, out var value) ? value : null;
        }

        private string? Text(JsonElement parent, string key, string path)
        {
            if (Get(parent, key) is { ValueKind: JsonValueKind.String } text) return text.GetString();
            Structure(AnimationJsonPointer.Append(path, key), $"{key} precisa ser um texto.");
            return null;
        }

        private static bool IsNumber(JsonElement? node, double expected) =>
            node is { ValueKind: JsonValueKind.Number } number && AnimationStrictJson.TryGetFinite(number, out var value) && value == expected;

        /// <summary>The finite number under <paramref name="key"/>, or null, without reporting anything.</summary>
        private static double? Peek(JsonElement node, string key) =>
            node.ValueKind == JsonValueKind.Object && Get(node, key) is { ValueKind: JsonValueKind.Number } number &&
            AnimationStrictJson.TryGetFinite(number, out var value) ? value : null;

        /// <summary>A switch that must be absent or 0.</summary>
        private void Off(JsonElement node, string key, string path, string message)
        {
            if (Get(node, key) is { } value && !IsNumber(value, 0)) Unsupported(AnimationJsonPointer.Append(path, key), message);
        }

        // ---- Whole tree ---------------------------------------------------------------------------------------------

        private void Anywhere(JsonElement node, string? key, string path)
        {
            switch (node.ValueKind)
            {
                case JsonValueKind.String:
                    if (key == "x")
                    {
                        sink.Error(AnimationIssueCodes.LottieExpression, path,
                            "Expressões não são aceitas: converta em quadros-chave antes de exportar.");
                    }

                    break;
                case JsonValueKind.Number:
                    if (!AnimationStrictJson.TryGetFinite(node, out _)) Structure(path, "Número fora do alcance de um double.");
                    break;
                case JsonValueKind.Object:
                    foreach (var property in node.EnumerateObject())
                        Anywhere(property.Value, property.Name, AnimationJsonPointer.Append(path, property.Name));
                    break;
                case JsonValueKind.Array:
                    var index = 0;
                    foreach (var item in node.EnumerateArray()) Anywhere(item, null, AnimationJsonPointer.Append(path, index++));
                    break;
            }
        }

        private AnimationLottieInfo? Header(JsonElement root)
        {
            if (Text(root, "v", "") is { } version)
            {
                var match = Version().Match(version);
                if (!match.Success || int.Parse(match.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture) * 10000 +
                    int.Parse(match.Groups[2].Value, System.Globalization.CultureInfo.InvariantCulture) < 40008)
                {
                    sink.Error(AnimationIssueCodes.LottieVersionUnsupported, "/v",
                        "Versão do formato anterior à 4.8 (ou ilegível): exporte de novo com o Bodymovin 5 ou mais novo.");
                }
            }

            double? Inside(string key, double min, double max)
            {
                if (Number(root, key, "") is not { } value) return null;
                if (value >= min && value <= max) return value;
                Range("/" + key, $"{key} precisa ficar entre {min} e {max}.");
                return null;
            }

            var width = Inside("w", 1, MaxSide);
            var height = Inside("h", 1, MaxSide);
            var frameRate = Inside("fr", 1, MaxFrameRate);
            var start = Inside("ip", 0, MaxFrameRate * MaxSeconds);
            var end = Number(root, "op", "");
            if (width is not { } w || height is not { } h || frameRate is not { } fr || start is not { } ip || end is not { } op) return null;
            var frames = Math.Floor(op - ip);
            if (frames < 1 || frames > fr * MaxSeconds)
            {
                Range("/op", $"A animação precisa durar de 1 quadro a {MaxSeconds} s (op − ip).");
                return null;
            }

            return new(w, h, fr, (int)frames);
        }

        private void Flat(JsonElement node, string path) => Off(node, "ddd", path, "3D não é desenhado pelo player SVG.");

        private void Transform(JsonElement? node, string path)
        {
            if (Object(node, path, "A transformação") is not { } transform) return;
            foreach (var key in Transform3D)
            {
                if (Get(transform, key) is not null) Unsupported(AnimationJsonPointer.Append(path, key), "Rotação 3D não é desenhada pelo player SVG.");
            }
        }

        private void Blend(JsonElement node, string path)
        {
            if (Get(node, "bm") is null) return;
            if (Peek(node, "bm") is not { } mode || mode != Math.Floor(mode) || mode < 0 || mode > MaxBlendMode)
                Unsupported(AnimationJsonPointer.Append(path, "bm"), $"Modo de mesclagem fora de 0 a {MaxBlendMode}: o player o ignora.");
        }

        // ---- Fonts and assets ---------------------------------------------------------------------------------------

        private void ReadFonts(JsonElement root)
        {
            var chars = Get(root, "chars");
            if (chars is { ValueKind: not JsonValueKind.Array }) Structure("/chars", "chars precisa ser uma lista.");
            if (chars is { ValueKind: JsonValueKind.Array } items)
            {
                var index = 0;
                foreach (var item in items.EnumerateArray()) ReadGlyph(item, AnimationJsonPointer.Append("/chars", index++));
            }

            if (Get(root, "fonts") is not { } fontsNode || Object(fontsNode, "/fonts", "fonts") is not { } table ||
                List(table, "list", "/fonts") is not { } list) return;
            for (var index = 0; index < list.Count; index++)
            {
                var path = AnimationJsonPointer.Append("/fonts/list", index);
                if (Object(list[index], path, "A fonte") is not { } font) continue;
                var name = Text(font, "fName", path);
                var family = Text(font, "fFamily", path);
                var style = Text(font, "fStyle", path);
                if (chars is null) MissingFont(path, "A fonte não está embutida");
                if (name is not null && family is not null && style is not null) fonts.TryAdd(name, (family, style));
            }
        }

        private void ReadGlyph(JsonElement item, string path)
        {
            if (Object(item, path, "O glifo") is not { } glyph) return;
            var character = Text(glyph, "ch", path);
            var style = Text(glyph, "style", path);
            var family = Text(glyph, "fFamily", path);
            Number(glyph, "size", path);
            Number(glyph, "w", path);
            Off(glyph, "t", path, "Glifo em precomposição não é aceito: só em formas.");
            if (Object(Get(glyph, "data"), AnimationJsonPointer.Append(path, "data"), "data") is { } data && Get(data, "shapes") is { } shapes)
            {
                var at = path + "/data/shapes";
                if (shapes.ValueKind != JsonValueKind.Array || shapes.GetArrayLength() == 0)
                {
                    Structure(at, "shapes do glifo precisa ser uma lista com um grupo (ou ficar ausente no espaço).");
                }
                else
                {
                    if (!(shapes[0].ValueKind == JsonValueKind.Object && Get(shapes[0], "ty") is { ValueKind: JsonValueKind.String } type && type.GetString() == "gr"))
                        Structure(AnimationJsonPointer.Append(at, 0), "O primeiro item do glifo precisa ser um grupo (gr).");
                    ShapeItems(shapes.EnumerateArray().ToArray(), at);
                }
            }

            if (character is not null && style is not null && family is not null) glyphs.Add((family, style, character));
        }

        private List<Comp> ReadAssets(JsonElement root)
        {
            var comps = new List<Comp>();
            if (Get(root, "assets") is null || List(root, "assets", "") is not { } list) return comps;
            for (var index = 0; index < list.Count; index++)
            {
                var path = AnimationJsonPointer.Append("/assets", index);
                if (Object(list[index], path, "O asset") is not { } asset) continue;
                var id = Text(asset, "id", path);
                if (id is not null && assets.ContainsKey(id)) Reference(AnimationJsonPointer.Append(path, "id"), "O id repete o de outro asset.");
                if (Get(asset, "layers") is not null)
                {
                    var layers = List(asset, "layers", path);
                    var comp = new Comp(layers ?? [], path + "/layers");
                    if (id is not null) assets.TryAdd(id, comp);
                    if (layers is not null) comps.Add(comp);
                    continue;
                }

                if (id is not null) assets.TryAdd(id, null);
                if (Get(asset, "t") is not null)
                {
                    Unsupported(AnimationJsonPointer.Append(path, "t"), "Dados externos e sequências de imagens não são aceitos.");
                    continue;
                }

                Number(asset, "w", path);
                Number(asset, "h", path);
                if (Get(asset, "p") is not { ValueKind: JsonValueKind.String } file || !EmbeddedImage().IsMatch(file.GetString()!) || !IsNumber(Get(asset, "e"), 1))
                {
                    sink.Error(AnimationIssueCodes.LottieImageExternal, AnimationJsonPointer.Append(path, "p"),
                        "A imagem precisa estar dentro do arquivo (e: 1 e p com data:image/png, jpeg ou webp em base64).");
                }
            }

            return comps;
        }

        // ---- Layers -------------------------------------------------------------------------------------------------

        private void Layers(Comp comp)
        {
            var indexes = new Dictionary<double, int>();
            for (var index = 0; index < comp.Layers.Count; index++)
            {
                if (Peek(comp.Layers[index], "ind") is { } ind) indexes.TryAdd(ind, index);
            }

            for (var index = 0; index < comp.Layers.Count; index++)
            {
                var path = AnimationJsonPointer.Append(comp.Path, index);
                if (Object(comp.Layers[index], path, "A camada") is not { } layer) continue;
                Flat(layer, path);
                Blend(layer, path);
                Number(layer, "ip", path);
                Number(layer, "op", path);
                Number(layer, "st", path);
                if (Number(layer, "ty", path) is not { } type) continue;
                if (!LayerTypes.Any(accepted => accepted == type))
                {
                    Unsupported(AnimationJsonPointer.Append(path, "ty"),
                        FormattableString.Invariant($"Tipo de camada {type} não é aceito: use precomposição, sólido, imagem, nulo, forma ou texto."));
                    continue;
                }

                Transform(Get(layer, "ks"), AnimationJsonPointer.Append(path, "ks"));
                Effects(layer, "ef", "Efeito", path);
                Effects(layer, "sy", "Estilo de camada", path);
                Masks(layer, path);
                Links(comp, layer, index, path, indexes);
                switch ((int)type)
                {
                    case 0:
                        Number(layer, "w", path);
                        Number(layer, "h", path);
                        Asset(layer, path, comp: true);
                        break;
                    case 1:
                        Number(layer, "sw", path);
                        Number(layer, "sh", path);
                        if (Text(layer, "sc", path) is { } color && !HexColor().IsMatch(color)) Structure(AnimationJsonPointer.Append(path, "sc"), "sc precisa ser #RRGGBB.");
                        break;
                    case 2:
                        Asset(layer, path, comp: false);
                        break;
                    case 4:
                        if (List(layer, "shapes", path) is { } shapes) ShapeItems(shapes, AnimationJsonPointer.Append(path, "shapes"));
                        break;
                    case 5:
                        TextLayer(layer, path);
                        break;
                }
            }
        }

        private void Effects(JsonElement layer, string key, string what, string path)
        {
            if (Get(layer, key) is not { } list) return;
            var at = AnimationJsonPointer.Append(path, key);
            if (list.ValueKind != JsonValueKind.Array)
            {
                Structure(at, $"{key} precisa ser uma lista.");
                return;
            }

            for (var index = 0; index < list.GetArrayLength(); index++)
                Unsupported(AnimationJsonPointer.Append(at, index), $"{what} não é desenhado pelo player: converta em formas ou remova.");
        }

        private void Masks(JsonElement layer, string path)
        {
            if (Get(layer, "masksProperties") is null || List(layer, "masksProperties", path) is not { } masks) return;
            for (var index = 0; index < masks.Count; index++)
            {
                var at = AnimationJsonPointer.Append(path + "/masksProperties", index);
                if (Object(masks[index], at, "A máscara") is not { } mask) continue;
                if (Text(mask, "mode", at) is { } mode && !MaskModes.Contains(mode, StringComparer.Ordinal))
                    Unsupported(at + "/mode", $"Modo de máscara \"{mode}\" não é aceito: use somar, subtrair ou interseção.");
                Object(Get(mask, "pt"), at + "/pt", "O caminho da máscara");
                Object(Get(mask, "o"), at + "/o", "A opacidade da máscara");
            }
        }

        /// <summary>Parent and track matte: a missing target is dropped by the player in silence; a parent cycle never ends.</summary>
        private void Links(Comp comp, JsonElement layer, int index, string path, Dictionary<double, int> indexes)
        {
            int? Position(double ind) => indexes.TryGetValue(ind, out var found) ? found : null;
            if (Get(layer, "parent") is not null && Number(layer, "parent", path) is { } parent)
            {
                var at = AnimationJsonPointer.Append(path, "parent");
                var position = Position(parent);
                if (position is null) Reference(at, FormattableString.Invariant($"Nenhuma camada da composição tem ind {parent}."));
                for (var step = 0; position is { } current && step < comp.Layers.Count; step++)
                {
                    if (current == index)
                    {
                        Reference(at, "A camada é ascendente de si mesma.");
                        break;
                    }

                    position = Peek(comp.Layers[current], "parent") is { } next ? Position(next) : null;
                }
            }

            if (Get(layer, "tt") is null || Number(layer, "tt", path) is not { } mode || mode == 0) return;
            if (mode != Math.Floor(mode) || mode < 0 || mode > 4) Unsupported(AnimationJsonPointer.Append(path, "tt"), "Tipo de matte desconhecido: 1 a 4.");
            if (Get(layer, "tp") is not null)
            {
                if (Number(layer, "tp", path) is { } target && Position(target) is null)
                    Reference(AnimationJsonPointer.Append(path, "tp"), FormattableString.Invariant($"Nenhuma camada da composição tem ind {target}."));
            }
            else if (index == 0)
            {
                Reference(AnimationJsonPointer.Append(path, "tt"), "A camada usa a de cima como matte e é a primeira.");
            }
        }

        private void Asset(JsonElement layer, string path, bool comp)
        {
            if (Text(layer, "refId", path) is not { } id) return;
            if (!assets.TryGetValue(id, out var asset) || asset is not null != comp)
                Reference(AnimationJsonPointer.Append(path, "refId"), $"\"{id}\" não é {(comp ? "uma precomposição" : "uma imagem")} de assets.");
        }

        private void TextLayer(JsonElement layer, string path)
        {
            var at = AnimationJsonPointer.Append(path, "t");
            if (Object(Get(layer, "t"), at, "O texto") is not { } text) return;
            Object(Get(text, "p"), at + "/p", "p");
            Object(Get(text, "m"), at + "/m", "m");
            var animators = List(text, "a", at) ?? [];
            for (var index = 0; index < animators.Count; index++)
            {
                var item = AnimationJsonPointer.Append(at + "/a", index);
                if (Object(animators[index], item, "O animador") is not { } animator) continue;
                Object(Get(animator, "a"), item + "/a", "a");
                // The player shuffles the letters with Math.random.
                if (Object(Get(animator, "s"), item + "/s", "O seletor") is { } selector) Off(selector, "rn", item + "/s", "Ordem aleatória do texto muda a cada render.");
            }

            if (Object(Get(text, "d"), at + "/d", "d") is not { } source || List(source, "k", at + "/d") is not { } keys) return;
            if (keys.Count == 0) Structure(at + "/d/k", "O texto precisa de ao menos um quadro-chave.");
            for (var index = 0; index < keys.Count; index++)
            {
                var key = AnimationJsonPointer.Append(at + "/d/k", index);
                if (Object(keys[index], key, "O quadro-chave do texto") is not { } frame || Object(Get(frame, "s"), key + "/s", "s") is not { } value) continue;
                var name = Text(value, "f", key + "/s");
                var content = Text(value, "t", key + "/s");
                if (name is null || content is null) continue;
                if (!fonts.TryGetValue(name, out var font))
                {
                    MissingFont(key + "/s/f", $"A fonte \"{name}\" não está em fonts.list");
                    continue;
                }

                // Line breaks (CR, LF, ETX) have no glyph. Runes match the code points JavaScript iterates.
                foreach (var rune in content.EnumerateRunes())
                {
                    if (rune.Value is '\r' or '\n' or 3 || glyphs.Contains((font.Family, font.Style, rune.ToString()))) continue;
                    MissingFont(key + "/s/t", $"Falta em chars o glifo de \"{rune}\"");
                    break;
                }
            }
        }

        private void ShapeItems(IReadOnlyList<JsonElement> items, string path)
        {
            for (var index = 0; index < items.Count; index++)
            {
                var at = AnimationJsonPointer.Append(path, index);
                if (Object(items[index], at, "O item de forma") is not { } shape || Text(shape, "ty", at) is not { } type) continue;
                if (!Shapes.TryGetValue(type, out var required))
                {
                    var hint = type == "mm" ? " (mesclar caminhos): aplique a operação antes de exportar" : "";
                    Unsupported(at + "/ty", $"Item de forma \"{type}\" não é aceito{hint}.");
                    continue;
                }

                Blend(shape, at);
                foreach (var key in required) Object(Get(shape, key), AnimationJsonPointer.Append(at, key), key);
                switch (type)
                {
                    case "gr":
                        if (List(shape, "it", at) is { } children) ShapeItems(children, at + "/it");
                        break;
                    case "tr":
                        Transform(shape, at);
                        break;
                    case "rp":
                        if (Get(shape, "tr") is { ValueKind: JsonValueKind.Object } copy) Transform(copy, at + "/tr");
                        break;
                    case "sr":
                        // Only a star (sy 1) has the inner radius and roundness.
                        if (Number(shape, "sy", at) == 1)
                        {
                            Object(Get(shape, "ir"), at + "/ir", "ir");
                            Object(Get(shape, "is"), at + "/is", "is");
                        }

                        break;
                }
            }
        }

        /// <summary>Precomp cycles (each closing reference is reported) and the number of layers once everything is expanded.</summary>
        private void Expansion(Comp main, List<Comp> comps)
        {
            // Doubles, like the TypeScript twin: nested precomps overflow an integer and the sum only has to pass the limit.
            var totals = new Dictionary<Comp, double>();
            var open = new HashSet<Comp>();
            var cyclic = false;
            double Visit(Comp comp)
            {
                if (totals.TryGetValue(comp, out var known)) return known;
                open.Add(comp);
                var total = 0d;
                for (var index = 0; index < comp.Layers.Count; index++)
                {
                    total++;
                    var layer = comp.Layers[index];
                    if (Peek(layer, "ty") is not 0 || Get(layer, "refId") is not { ValueKind: JsonValueKind.String } id ||
                        !assets.TryGetValue(id.GetString()!, out var target) || target is null) continue;
                    if (open.Contains(target))
                    {
                        cyclic = true;
                        Reference($"{AnimationJsonPointer.Append(comp.Path, index)}/refId", "A precomposição contém a si mesma.");
                    }
                    else
                    {
                        total += Visit(target);
                    }
                }

                open.Remove(comp);
                totals[comp] = total;
                return total;
            }

            foreach (var comp in comps) Visit(comp);
            var all = Visit(main);
            if (!cyclic && all > MaxLayers)
                sink.Error(AnimationIssueCodes.LottieLimitExceeded, "/layers", $"Com as precomposições expandidas são mais de {MaxLayers} camadas.");
        }
    }
}
