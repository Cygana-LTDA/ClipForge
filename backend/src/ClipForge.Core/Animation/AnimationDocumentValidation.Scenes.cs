using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Core.Motion;

namespace ClipForge.Core.Animation;

/// <summary>Scenes, layers, timing and duration rules.</summary>
internal sealed partial class AnimationDocumentValidation
{
    private static readonly string[] SceneFields = ["id", "name", "kind", "template", "timing", "props", "layers", "transition"];
    private static readonly string[] LayerFields = ["id", "element", "startFrame", "endFrame", "z", "props"];
    private static readonly string[] FirstVersionTimingFields = ["durationFrames", "wordStart", "wordEnd"];
    private static readonly string[] TimingFields = [.. FirstVersionTimingFields, "tailFrames"];
    private static readonly string[] SceneKinds = [AnimationCompositionScene.TemplateKind, AnimationCompositionScene.LayersKind];

    private readonly List<SceneState> scenes = [];
    private readonly HashSet<Guid> sceneIds = [];
    private readonly HashSet<string> sceneNames = new(StringComparer.Ordinal);
    private readonly HashSet<Guid> layerIds = [];
    private bool scenesUsable;

    /// <summary>Good track props of the whole document, for their warnings.</summary>
    private readonly List<(string Path, MotionTrack Track)> tracks = [];

    /// <summary>Links to another layer of the scene being read (<see cref="CheckLinks"/>).</summary>
    private readonly List<AnimationLinkUse> links = [];

    /// <summary>Those of them that wobble, with the time they are on screen.</summary>
    private readonly List<MotionPlacedWobble> wobbles = [];

    /// <summary>
    /// Absolute start of the next scene. It becomes null as soon as one scene has no duration;
    /// from then on the start checks of word-timed scenes, the total duration and the narration
    /// end are skipped instead of producing cascading errors.
    /// </summary>
    private int? cursor = 0;

    /// <summary>wordEnd of the previous word-timed scene whose indexes were usable.</summary>
    private int? previousWordEnd;

    private sealed class SceneState(string path)
    {
        public string Path { get; } = path;
        public string? Id { get; set; }
        public string? Name { get; set; }
        public string? Kind { get; set; }
        public AnimationEntryReference? TemplateReference { get; set; }
        public AnimationCatalogEntry? Template { get; set; }
        public JsonObject? Props { get; set; }
        public IReadOnlyList<AnimationTrackUse> Tracks { get; set; } = [];
        public List<LayerState> Layers { get; } = [];
        public AnimationSceneTiming? Timing { get; set; }
        public AnimationTransition Transition { get; set; } = new(AnimationTransition.Cut);
        public int? StartFrame { get; set; }
        public int? EndFrame { get; set; }

        /// <summary>
        /// Known independently of the start: a scene timed by durationFrames keeps its duration
        /// (and its duration-rule and layer checks) after a scene without one; only its absolute
        /// start is unknown. A word-timed scene has a duration only once it is placed.
        /// </summary>
        public int? DurationFrames { get; set; }
    }

    private sealed class LayerState(string path)
    {
        public string Path { get; } = path;
        public string? Id { get; set; }
        public AnimationEntryReference? ElementReference { get; set; }
        public AnimationCatalogEntry? Element { get; set; }
        public int? StartFrame { get; set; }
        public int? EndFrame { get; set; }
        public int? Z { get; set; }
        public JsonObject? Props { get; set; }
        public bool FramesValid => StartFrame is not null && EndFrame > StartFrame;
    }

    private void ReadScenes(JsonElement root)
    {
        if (!reader.TryGetRequired(root, "scenes", "", out var array, hint: $"Informe de 1 a {AnimationComposition.MaxScenes(format)} cenas.") ||
            !reader.RequireArray(array, "/scenes", "scenes"))
        {
            return;
        }

        var count = array.GetArrayLength();
        var maxScenes = AnimationComposition.MaxScenes(format);
        if (count < 1 || count > maxScenes)
        {
            sink.Error(AnimationIssueCodes.SchemaArrayLength, "/scenes",
                $"O documento tem {count} cenas; o aceito é de 1 a {maxScenes}.",
                expected: AnimationFieldReader.Range(1, maxScenes), actual: JsonValue.Create(count));
        }

        scenesUsable = count >= 1;
        var index = 0;
        foreach (var scene in array.EnumerateArray())
        {
            ReadScene(scene, AnimationJsonPointer.Append("/scenes", index++));
        }
    }

    private void ReadScene(JsonElement scene, string path)
    {
        var state = new SceneState(path);
        scenes.Add(state);
        if (!reader.RequireObject(scene, path, "A cena"))
        {
            cursor = null;
            return;
        }

        reader.CheckUnknown(scene, path, SceneFields,
            "Remova a propriedade. A duração vai em timing ({ durationFrames } ou { wordStart, wordEnd }).");

        if (ReadUuid(scene, "id", path) is { } id)
        {
            if (!sceneIds.Add(Guid.Parse(id)))
            {
                sink.Error(AnimationIssueCodes.SchemaDuplicate, path + "/id", $"O id de cena {id} já foi usado por outra cena.",
                    actual: JsonValue.Create(id), hint: "Gere um UUID novo para cada cena; ids são comparados sem diferenciar maiúsculas.");
            }

            state.Id = id;
        }

        state.Name = ReadSceneName(scene, path);
        state.Kind = ReadSceneKind(scene, path);

        if (state.Kind == AnimationCompositionScene.TemplateKind)
        {
            ReadTemplateScene(scene, state);
        }
        else if (state.Kind == AnimationCompositionScene.LayersKind)
        {
            ReadLayersScene(scene, state);
        }

        ReadTransition(scene, state);
        var sceneStart = cursor; // ReadTiming moves it to the next scene
        ReadTiming(scene, state);
        CheckTransitionFits(state);
        CheckTracks(state.Path, state.Tracks, state.DurationFrames, sceneStart);
        CheckLinks([], []);

        if (state.DurationFrames is not { } duration)
        {
            return;
        }

        if (state.Template is { } template)
        {
            var wordTimed = state.Timing!.IsWordTimed;
            CheckDurationRule(template.DurationRule, duration, wordTimed, state.Props,
                wordTimed ? path + "/timing" : path + "/timing/durationFrames", path + "/timing", path, isLayer: false);
            if (state.Props is { } resolved)
            {
                foreach (var (pointer, value) in AnimationSceneFrames.BeyondScene(template, resolved, duration))
                {
                    sink.Error(AnimationIssueCodes.FrameBeyondScene, path + "/props" + pointer,
                        $"O quadro {value} fica depois do fim da cena ({duration} quadros, de 0 a {duration - 1}): isso nunca apareceria.",
                        expected: new JsonObject { ["max"] = duration - 1 }, actual: JsonValue.Create(value),
                        hint: "O quadro é contado do início da cena (com o padrão do manifesto quando a prop não foi escrita). Diminua o valor ou alongue a cena.");
                }
            }
        }

        foreach (var layer in state.Layers.Where(layer => layer.FramesValid && layer.EndFrame > duration))
        {
            sink.Error(AnimationIssueCodes.LayerOutsideScene, layer.Path + "/endFrame",
                $"A camada termina no quadro {layer.EndFrame} da cena, mas a cena tem {duration} quadros.",
                expected: new JsonObject { ["max"] = duration }, actual: JsonValue.Create(layer.EndFrame!.Value),
                hint: "startFrame e endFrame são relativos ao início da cena, com fim exclusivo; endFrame vai até a duração da cena.");
        }
    }

    private string? ReadSceneName(JsonElement scene, string path)
    {
        if (!reader.TryGetRequired(scene, "name", path, out var element, hint: "Dê um nome único à cena; ele identifica a cena nos ajustes.") ||
            !reader.TryText(element, path + "/name", 1, 80, out var name))
        {
            return null;
        }

        if (string.IsNullOrWhiteSpace(name))
        {
            // Aligned with the TypeScript validator: a blank name is a format problem, not a length one.
            sink.Error(AnimationIssueCodes.SchemaFormat, path + "/name", "O nome da cena não pode ter só espaços.",
                actual: JsonValue.Create(name), hint: "Dê um nome legível e único, como \"Gancho\".");
            return null;
        }

        if (!sceneNames.Add(name))
        {
            sink.Error(AnimationIssueCodes.SchemaDuplicate, path + "/name", $"O nome \"{name}\" já foi usado por outra cena.",
                actual: JsonValue.Create(name), hint: "Nomes de cena são únicos: agentes pedem ajustes pelo nome.");
        }

        return name;
    }

    private string? ReadSceneKind(JsonElement scene, string path)
    {
        if (!reader.TryGetRequired(scene, "kind", path, out var element, hint: "Use \"template\" ou \"layers\".") ||
            !reader.TryString(element, path + "/kind", out var kind))
        {
            return null;
        }

        if (SceneKinds.Contains(kind))
        {
            return kind;
        }

        sink.Error(AnimationIssueCodes.SchemaEnum, path + "/kind", $"\"{kind}\" não é um tipo de cena.",
            expected: AnimationFieldReader.Strings(SceneKinds), actual: JsonValue.Create(kind),
            hint: "Use \"template\" (template + props) ou \"layers\" (camadas livres).");
        return null;
    }

    private void ReadTemplateScene(JsonElement scene, SceneState state)
    {
        if (scene.TryGetProperty("layers", out _))
        {
            // v2 takes layers over a template (docs/index.html#animacao-documento). Read before the props: each one
            // clears the tracks and links it leaves in the environment.
            if (documentVersion < 2) KindMismatch(state.Path + "/layers", "layers", AnimationCompositionScene.TemplateKind);
            else ReadLayers(scene, state);
        }

        (state.TemplateReference, state.Template) = ReadEntryReference(scene, "template", state.Path, isTemplate: true);

        if (!reader.TryGetRequired(scene, "props", state.Path, out var props, hint: "Use {} quando o template não precisa de props.") ||
            !reader.RequireObject(props, state.Path + "/props", "props"))
        {
            return;
        }

        // An unknown template suppresses prop validation for this scene.
        if (state.Template is { } template)
        {
            state.Props = ValidateEntryProps(props, template, state.Path + "/props");
            state.Tracks = environment.Tracks;
        }
    }

    /// <summary>Props of a template or element: the manifest schema, then the rules the schema cannot express.</summary>
    private JsonObject ValidateEntryProps(JsonElement props, AnimationCatalogEntry entry, string path)
    {
        environment.EntryId = entry.Id;
        environment.Tracks = [];
        var resolved = AnimationPropValidator.ValidateProps(props, entry.Props, path, environment, sink);
        foreach (var (at, message, hint) in AnimationRouteCheck.Wrong(entry.Id, props))
        {
            sink.Error(AnimationIssueCodes.PropsRouteCrossesBorder, path + at, message, hint: hint);
        }

        foreach (var shot in AnimationShotCheck.WithoutStart(entry, props))
        {
            sink.Error(AnimationIssueCodes.PropsShotWithoutStart, $"{path}/shots/{shot}/at",
                $"Na cena \"{scenes[^1].Name ?? "sem nome"}\", a tomada {shot + 1} de {entry.Id} (shots/{shot}) não diz quando começa.",
                hint: "Escreva at (quadro, contado do começo da camada) ou atWord (índice da palavra). Só a primeira tomada pode ficar sem os dois.");
        }

        foreach (var hit in AnimationTex.Invalid(entry, resolved))
        {
            sink.Error(AnimationIssueCodes.PropsTexInvalid, path + hit.Pointer,
                $"TeX recusado na posição {hit.Error.At + 1}: {hit.Error.Message}.",
                actual: JsonValue.Create(hit.Tex),
                hint: "A lista fechada de comandos está em docs/index.html#animacao-validacao.");
        }

        return resolved;
    }

    /// <param name="owner">Path of the layer or template scene.</param>
    /// <param name="uses">Its track props.</param>
    /// <param name="durationFrames">Of that layer or scene; null when it is not known.</param>
    /// <param name="startFrame">Its absolute start; null when it is not known.</param>
    private void CheckTracks(string owner, IReadOnlyList<AnimationTrackUse> uses, int? durationFrames, int? startFrame)
    {
        // Without narration a point by word is an error. With one in error, or an unknown start, nobody can tell.
        var timing = narrationState == NarrationState.Absent ? new MotionTiming(durationFrames, Links: true)
            : narrationState == NarrationState.Ok && startFrame is { } start
                ? new(durationFrames, word => word < transcript!.Words.Count ? AnimationTiming.WordStartFrame(transcript.Words[word]) - start : null, Links: true)
                : new(durationFrames, WordsUnknown: true, Links: true);
        foreach (var use in uses)
        {
            if (AnimationPropValidator.CheckTrack(use, timing, sink) is { } track)
            {
                tracks.Add((use.Path, track));
                if (track.Follows is { } source) links.Add(new(use.Path, owner, source));
                if (track.Wobble is { } wobble)
                {
                    var from = startFrame ?? 0;
                    wobbles.Add(new(use.Path, owner, use.Prop, from, from + (durationFrames ?? 0), wobble));
                }
            }
        }
    }

    /// <summary>The links of a scene, once every layer of it was read.</summary>
    /// <param name="ids">Of every layer; null where one is not readable, and then nobody can tell what is missing.</param>
    private void CheckLinks(IReadOnlyList<AnimationHostingLayer> layers, IReadOnlyList<string?> ids)
    {
        if (!ids.Contains(null))
        {
            foreach (var issue in AnimationLinks.Wrong(links, layers, ids.Select(id => id!).ToHashSet(), layer =>
                [.. context.Manifest.Elements.First(entry => entry.Id == layer.Element && entry.Version == layer.Version)
                    .Props.Where(prop => prop.Value.Type == AnimationPropSchema.Track).Select(prop => prop.Key)]))
            {
                sink.Error(issue.Code, issue.Path, issue.Message);
            }
        }

        links.Clear();
    }

    private void ReadLayersScene(JsonElement scene, SceneState state)
    {
        foreach (var field in new[] { "template", "props" })
        {
            if (scene.TryGetProperty(field, out _))
            {
                KindMismatch(AnimationJsonPointer.Append(state.Path, field), field, AnimationCompositionScene.LayersKind);
            }
        }

        ReadLayers(scene, state);
    }

    /// <summary>The layers of a scene, alone or over its template.</summary>
    private void ReadLayers(JsonElement scene, SceneState state)
    {
        var layersPath = state.Path + "/layers";
        if (!reader.TryGetRequired(scene, "layers", state.Path, out var layers, hint: "Uma cena de camadas tem de 1 a 32 camadas.") ||
            !reader.RequireArray(layers, layersPath, "layers"))
        {
            return;
        }

        var count = layers.GetArrayLength();
        if (count is < 1 or > AnimationDocumentValidator.MaxLayersPerScene)
        {
            sink.Error(AnimationIssueCodes.SchemaArrayLength, layersPath,
                $"A cena tem {count} camadas; o aceito é de 1 a {AnimationDocumentValidator.MaxLayersPerScene}.",
                expected: AnimationFieldReader.Range(1, AnimationDocumentValidator.MaxLayersPerScene), actual: JsonValue.Create(count),
                hint: "Divida a cena em duas ou use um template.");
        }

        var sceneIds = layers.EnumerateArray()
            .Select(layer => layer.ValueKind == JsonValueKind.Object && layer.TryGetProperty("id", out var id) && id.ValueKind == JsonValueKind.String
                ? id.GetString()!.ToLowerInvariant()
                : null)
            .ToList();
        var index = 0;
        var hosting = new List<AnimationHostingLayer>();
        foreach (var layer in layers.EnumerateArray())
        {
            var own = sceneIds[index];
            environment.SiblingLayerIds = sceneIds.Contains(null) ? null : sceneIds.Where(id => id != own).Select(id => id!).ToHashSet();
            var layerState = new LayerState(AnimationJsonPointer.Append(layersPath, index++));
            state.Layers.Add(layerState);
            var refs = environment.LayerRefs = [];
            ReadLayer(layer, layerState);
            if (layerState is { Id: { } id, Element: not null, FramesValid: true })
            {
                hosting.Add(new(id.ToLowerInvariant(), layerState.Element.Id, layerState.Element.Version, layerState.StartFrame!.Value, layerState.EndFrame!.Value, refs, layerState.Path,
                    layer.TryGetProperty("props", out var props) ? props : default));
            }
        }

        environment.SiblingLayerIds = new HashSet<string>();
        environment.LayerRefs = null;
        foreach (var reference in AnimationLayerHosting.Cycles(hosting))
        {
            sink.Error(AnimationIssueCodes.PropsLayerRefCycle, reference.Path,
                "As camadas se hospedam em círculo enquanto estão na tela juntas: nenhuma apareceria no quadro.", actual: JsonValue.Create(reference.Target),
                hint: "Uma camada desenhada dentro de outra não pode hospedar quem a desenha. Aponte outra camada, ou separe os trechos no tempo.");
        }

        foreach (var reference in AnimationLayerHosting.Grounds(hosting))
        {
            sink.Error(AnimationIssueCodes.PropsLayerRefGround, reference.Path,
                "Uma camada de fundo não pode ser movida: dentro de outra ela deixa de dizer a cor das letras da cena.", actual: JsonValue.Create(reference.Target),
                hint: "Aponte a camada que se move e deixe o fundo como camada comum, parado.");
        }

        foreach (var (reference, child, host, owner) in AnimationLayerHosting.WrongMembers(hosting))
        {
            if (owner is not null)
            {
                sink.Error(AnimationIssueCodes.PropsLayerRefOwner, reference.Path,
                    "Uma camada só pode estar em um lugar, e esta já está em outro elemento da cena, ou repetida neste.", actual: JsonValue.Create(reference.Target),
                    hint: "Tire a camada de um dos dois. Para mover tudo, ponha um motion.move dentro do outro.");
                continue;
            }

            sink.Error(AnimationIssueCodes.PropsLayerRefInterval, reference.Path,
                $"A camada vai do quadro {child.StartFrame} ao {child.EndFrame}, e o elemento que a leva, do {host.StartFrame} ao {host.EndFrame}: fora dele ela saltaria para o lugar dela.",
                expected: AnimationFieldReader.Range(host.StartFrame, host.EndFrame),
                actual: new JsonObject { ["startFrame"] = child.StartFrame, ["endFrame"] = child.EndFrame },
                hint: "Aumente o tempo de quem leva, ou diminua o da camada.");
        }

        foreach (var (code, at, message) in AnimationLayerHosting.WrongPatterns(hosting)) sink.Error(code, at, message);

        foreach (var (at, lacks) in AnimationLayerHosting.Squashes(hosting))
        {
            sink.Error(AnimationIssueCodes.PropsSquashUnsupported, at, $"Para amassar no quique é preciso que {string.Join("; que ", lacks)}.",
                hint: "Amassar é só para ícone que cai. Tire squash, ou acerte o que falta.");
        }

        CheckLinks(hosting, sceneIds);
    }

    private void KindMismatch(string path, string field, string kind) =>
        sink.Error(AnimationIssueCodes.SceneKindFieldMismatch, path,
            $"Uma cena \"{kind}\" não aceita \"{field}\".",
            hint: kind == AnimationCompositionScene.TemplateKind
                ? "Cena de template usa template + props; para camadas livres, crie uma cena \"layers\"."
                : "Cena de camadas usa só layers; props ficam dentro de cada camada.");

    private void ReadLayer(JsonElement layer, LayerState state)
    {
        var path = state.Path;
        if (!reader.RequireObject(layer, path, "A camada"))
        {
            return;
        }

        reader.CheckUnknown(layer, path, LayerFields);
        if (ReadUuid(layer, "id", path) is { } id)
        {
            if (!layerIds.Add(Guid.Parse(id)))
            {
                sink.Error(AnimationIssueCodes.SchemaDuplicate, path + "/id", $"O id de camada {id} já foi usado no documento.",
                    actual: JsonValue.Create(id), hint: "Ids de camada são únicos no documento inteiro.");
            }

            state.Id = id;
        }

        (state.ElementReference, state.Element) = ReadEntryReference(layer, "element", path, isTemplate: false);

        if (reader.TryGetRequired(layer, "startFrame", path, out var start) &&
            reader.TryInteger(start, path + "/startFrame", 0, int.MaxValue, out var startFrame))
        {
            state.StartFrame = startFrame;
        }

        int? endFrame = null;
        if (reader.TryGetRequired(layer, "endFrame", path, out var end) &&
            reader.TryInteger(end, path + "/endFrame", 0, int.MaxValue, out var endValue))
        {
            endFrame = endValue;
        }

        if (state.StartFrame is { } first && endFrame is { } last)
        {
            if (last <= first)
            {
                sink.Error(AnimationIssueCodes.LayerFramesInverted, path + "/endFrame",
                    $"endFrame ({last}) precisa ser maior que startFrame ({first}).",
                    expected: new JsonObject { ["greaterThan"] = first }, actual: JsonValue.Create(last),
                    hint: "endFrame é exclusivo: uma camada de um quadro vai de n a n + 1.");
            }
            else
            {
                state.EndFrame = last;
            }
        }

        if (reader.TryGetRequired(layer, "z", path, out var z) &&
            reader.TryInteger(z, path + "/z", -100, 100, out var zValue, hint: "z vai de -100 a 100; empate segue a ordem do array."))
        {
            state.Z = zValue;
        }

        if (reader.TryGetRequired(layer, "props", path, out var props, hint: "Use {} quando o elemento não precisa de props.") &&
            reader.RequireObject(props, path + "/props", "props") &&
            state.Element is { } element)
        {
            state.Props = ValidateEntryProps(props, element, path + "/props");
            // Layers are read before the timing of their scene, so the cursor is still the start of the scene.
            CheckTracks(path, environment.Tracks, state.FramesValid ? state.EndFrame - state.StartFrame : null, cursor + state.StartFrame);
        }

        // The layer rule applies to endFrame − startFrame and does not depend on the scene duration.
        // A violation points at endFrame (the field to change); fromWords without narration points at the layer.
        if (state.Element is { } entry && state.FramesValid)
        {
            CheckDurationRule(entry.DurationRule, state.EndFrame!.Value - state.StartFrame!.Value, wordTimed: false, state.Props,
                path + "/endFrame", path, path, isLayer: true);
        }
    }

    /// <summary>
    /// Reads <c>{ id, version }</c> and resolves it in the manifest. Any problem leaves the entry
    /// unknown, which suppresses prop and duration-rule validation of that node. An entry
    /// without the size of the document is reported but suppresses nothing.
    /// </summary>
    private (AnimationEntryReference? Reference, AnimationCatalogEntry? Entry) ReadEntryReference(
        JsonElement parent, string field, string parentPath, bool isTemplate)
    {
        var path = AnimationJsonPointer.Append(parentPath, field);
        var noun = isTemplate ? "template" : "elemento";
        if (!reader.TryGetRequired(parent, field, parentPath, out var reference, hint: $"Informe o {noun} como {{ \"id\": \"…\", \"version\": 1 }}.") ||
            !reader.RequireObject(reference, path, field))
        {
            return (null, null);
        }

        reader.CheckUnknown(reference, path, ["id", "version"]);
        string? id = null;
        if (reader.TryGetRequired(reference, "id", path, out var idElement) &&
            reader.TryText(idElement, path + "/id", 1, AnimationFormats.EntryIdMaxLength, out var idText))
        {
            if (AnimationFormats.IsEntryId(idText))
            {
                id = idText;
            }
            else
            {
                sink.Error(AnimationIssueCodes.SchemaFormat, path + "/id", $"\"{idText}\" não é um id de {noun} válido.",
                    actual: JsonValue.Create(idText), hint: "Ids são minúsculos, com segmentos separados por ponto, como basic.title-card.");
            }
        }

        int? version = null;
        if (reader.TryGetRequired(reference, "version", path, out var versionElement) &&
            reader.TryInteger(versionElement, path + "/version", 1, int.MaxValue, out var versionValue))
        {
            version = versionValue;
        }

        if (id is null || version is null)
        {
            return (null, null);
        }

        var catalog = isTemplate ? context.Manifest.Templates : context.Manifest.Elements;
        var candidates = catalog.Where(entry => entry.Id == id).ToArray();
        if (candidates.Length == 0)
        {
            sink.Error(isTemplate ? AnimationIssueCodes.TemplateNotFound : AnimationIssueCodes.ElementNotFound, path + "/id",
                AnimationRetired.Entry(id) ?? $"O {noun} \"{id}\" não existe no manifesto.",
                expected: AnimationFieldReader.Strings(catalog.Select(entry => entry.Id).Distinct().Order(StringComparer.Ordinal)),
                actual: JsonValue.Create(id),
                hint: $"Use um {noun} do catálogo (veja expected). As props e a regra de duração só são conferidas depois que o {noun} existir.");
            return (null, null);
        }

        var match = candidates.FirstOrDefault(entry => entry.Version == version);
        if (match is null)
        {
            sink.Error(isTemplate ? AnimationIssueCodes.TemplateVersionNotFound : AnimationIssueCodes.ElementVersionNotFound, path + "/version",
                $"O {noun} \"{id}\" não tem a versão {version}.",
                expected: new JsonArray(candidates.Select(entry => entry.Version).Order().Select(value => (JsonNode?)JsonValue.Create(value)).ToArray()),
                actual: JsonValue.Create(version.Value),
                hint: "Use uma das versões de expected.");
            return (null, null);
        }

        if (!match.SupportsSize(format.Width, format.Height))
        {
            var other = candidates.LastOrDefault(entry => entry.SupportsSize(format.Width, format.Height));
            var alternative = other is null
                ? $"outro {noun} que declare {SizeText(format)} em constraints.sizes no manifesto"
                : $"\"{id}\" v{other.Version}";
            sink.Error(AnimationIssueCodes.ConstraintSizeUnsupported, path,
                $"O {noun} \"{id}\" v{version} ainda não tem arranjo para {SizeText(format)}.",
                expected: new JsonArray(match.Constraints.Sizes.Select(size => (JsonNode?)JsonValue.Create($"{size.Width}x{size.Height}")).ToArray()),
                actual: JsonValue.Create($"{format.Width}x{format.Height}"),
                hint: $"Use {alternative}, ou faça a peça em {string.Join(" ou ", match.Constraints.Sizes.Select(size => $"{size.Width} × {size.Height}"))}.");
        }

        return (new(id, version.Value), match.ForFormat(format));
    }

    /// <summary>
    /// Leaves <see cref="SceneState.Transition"/> as <c>cut</c> when it is absent or has an error (the document is
    /// refused anyway). Twin of <c>checkTransition</c> in animation/src/validate/document.ts.
    /// </summary>
    private void ReadTransition(JsonElement scene, SceneState state)
    {
        if (!scene.TryGetProperty("transition", out var transition))
        {
            return;
        }

        var transitionPath = state.Path + "/transition";
        if (!reader.RequireObject(transition, transitionPath, "transition"))
        {
            return;
        }

        if (documentVersion >= 2)
        {
            ReadAnimatedTransition(transition, transitionPath, state);
            return;
        }

        reader.CheckUnknown(transition, transitionPath, ["kind"]);
        if (reader.TryGetRequired(transition, "kind", transitionPath, out var kind) &&
            reader.TryString(kind, transitionPath + "/kind", out var kindText) &&
            kindText != AnimationTransition.Cut)
        {
            sink.Error(AnimationIssueCodes.SchemaEnum, transitionPath + "/kind", $"A transição \"{kindText}\" não existe na v1.",
                expected: AnimationFieldReader.Strings([AnimationTransition.Cut]), actual: JsonValue.Create(kindText),
                hint: "A v1 só tem corte seco: use { \"kind\": \"cut\" }, omita transition ou passe o documento para a v2.");
        }
    }

    private void ReadAnimatedTransition(JsonElement transition, string path, SceneState state)
    {
        var kind = reader.TryGetRequired(transition, "kind", path, out _) ? ReadOptionalEnum(transition, "kind", path, AnimationTransition.Kinds) : null;
        var directed = kind is null || AnimationTransition.DirectedKinds.Contains(kind);
        // Without a kind nobody knows which fields belong: only what no kind has is reported.
        string[] allowed = kind == AnimationTransition.Cut ? ["kind"]
            : directed ? ["kind", "durationFrames", "curve", "direction"]
            : ["kind", "durationFrames", "curve"];
        reader.CheckUnknown(transition, path, allowed);
        if (kind is null or AnimationTransition.Cut)
        {
            return;
        }

        if (scenes.Count == 1)
        {
            sink.Error(AnimationIssueCodes.TransitionFirstScene, path + "/kind", "A primeira cena não tem cena anterior de onde vir.",
                expected: JsonValue.Create(AnimationTransition.Cut), actual: JsonValue.Create(kind),
                hint: "Tire transition da primeira cena; a entrada dela se anima com os próprios elementos.");
        }

        int? frames = reader.TryGetRequired(transition, "durationFrames", path, out var framesElement) &&
            reader.TryInteger(framesElement, path + "/durationFrames", AnimationTransition.MinFrames, AnimationTransition.MaxFrames, out var value)
                ? value
                : null;
        var curve = ReadOptionalEnum(transition, "curve", path, AnimationTransition.Curves) ?? AnimationTransition.DefaultCurve;
        var direction = directed ? ReadOptionalEnum(transition, "direction", path, AnimationTransition.Directions) ?? AnimationTransition.DefaultDirection : null;
        if (frames is { } durationFrames)
        {
            state.Transition = new AnimationTransition(kind, durationFrames, curve, direction);
        }
    }

    /// <summary>At least one frame of the scene alone: it is also the frame the next transition holds.</summary>
    private void CheckTransitionFits(SceneState state)
    {
        if (scenes.Count == 1 || state.Transition.DurationFrames is not { } entering || state.DurationFrames is not { } duration || entering < duration)
        {
            return;
        }

        sink.Error(AnimationIssueCodes.TransitionTooLong, state.Path + "/transition/durationFrames",
            $"A transição tem {entering} quadros e a cena, {duration}: a cena nunca apareceria sozinha.",
            expected: new JsonObject { ["max"] = duration - 1 }, actual: JsonValue.Create(entering),
            hint: "Encurte a transição ou alongue a cena.");
    }

    private void ReadTiming(JsonElement scene, SceneState state)
    {
        ResolveTiming(scene, state);
        cursor = cursor is { } start && state.DurationFrames is { } duration ? start + duration : null;
    }

    private void ResolveTiming(JsonElement scene, SceneState state)
    {
        var path = state.Path + "/timing";
        if (!scene.TryGetProperty("timing", out var timing))
        {
            TimingMissing(path);
            return;
        }

        if (!reader.RequireObject(timing, path, "timing"))
        {
            return;
        }

        var errors = sink.ErrorCount;
        var first = documentVersion == AnimationComposition.FirstVersion;
        reader.CheckUnknown(timing, path, first ? FirstVersionTimingFields : TimingFields,
            first ? "timing aceita { durationFrames } ou { wordStart, wordEnd }."
                : "timing aceita { durationFrames } ou { wordStart, wordEnd }, este com tailFrames opcional.");
        var hasFrames = timing.TryGetProperty("durationFrames", out var framesElement);
        var hasStart = timing.TryGetProperty("wordStart", out var startElement);
        var hasEnd = timing.TryGetProperty("wordEnd", out var endElement);
        var hasTail = timing.TryGetProperty("tailFrames", out var tailElement) && !first;

        if (hasFrames && (hasStart || hasEnd))
        {
            sink.Error(AnimationIssueCodes.TimingAmbiguous, path, "timing tem durationFrames e índices de palavra ao mesmo tempo.",
                hint: "Escolha um formato: { durationFrames } ou { wordStart, wordEnd }.");
            return;
        }

        if (!hasFrames && !hasStart && !hasEnd)
        {
            TimingMissing(path);
            return;
        }

        if (hasFrames && hasTail)
        {
            sink.Error(AnimationIssueCodes.TimingAmbiguous, path, "tailFrames só acompanha wordStart e wordEnd.",
                hint: "Com durationFrames, some a folga na própria duração.");
            return;
        }

        if (hasFrames)
        {
            if (reader.TryInteger(framesElement, path + "/durationFrames", 1, format.MaxFrames, out var frames,
                    hint: $"durationFrames vai de 1 a {format.MaxFrames} (30 quadros = 1 s).") &&
                sink.ErrorCount == errors)
            {
                state.Timing = new(frames, null, null);
                state.DurationFrames = frames;
                if (cursor is { } start)
                {
                    state.StartFrame = start;
                    state.EndFrame = start + frames;
                }
            }

            return;
        }

        if (!hasStart)
        {
            Incomplete(path + "/wordStart", "wordStart");
        }

        if (!hasEnd)
        {
            Incomplete(path + "/wordEnd", "wordEnd");
        }

        var wordStart = 0;
        var wordEnd = 0;
        var startOk = hasStart && reader.TryInteger(startElement, path + "/wordStart", 0, int.MaxValue, out wordStart);
        var endOk = hasEnd && reader.TryInteger(endElement, path + "/wordEnd", 0, int.MaxValue, out wordEnd);
        var tail = 0;
        if (hasTail)
        {
            reader.TryInteger(tailElement, path + "/tailFrames", 0, format.MaxFrames, out tail,
                hint: "Quadros que a cena segura depois da última palavra (30 = 1 s).");
        }

        if (narrationState == NarrationState.Absent)
        {
            sink.Error(AnimationIssueCodes.TimingRequiresNarration, path, "Timing por palavras exige audio.narration no documento.",
                hint: "Declare audio.narration com a narração e a transcrição, ou use { durationFrames }.");
            return;
        }

        // A narration with errors makes the scene unresolvable without further errors here.
        if (narrationState != NarrationState.Ok || !startOk || !endOk || sink.ErrorCount != errors)
        {
            return;
        }

        ResolveWords(state, path, wordStart, wordEnd, hasTail ? tail : null);
    }

    private void ResolveWords(SceneState state, string path, int wordStart, int wordEnd, int? tailFrames)
    {
        var words = transcript!.Words;
        var last = words.Count - 1;
        var outOfRange = false;
        foreach (var (name, value) in new[] { ("wordStart", wordStart), ("wordEnd", wordEnd) })
        {
            if (value > last)
            {
                outOfRange = true;
                sink.Error(AnimationIssueCodes.TimingWordOutOfRange, path + "/" + name,
                    $"A palavra {value} não existe; a revisão tem as palavras 0 a {last}.",
                    expected: AnimationFieldReader.Range(0, last), actual: JsonValue.Create(value),
                    hint: "Os índices vêm da revisão de transcrição referenciada e começam em 0.");
            }
        }

        if (outOfRange)
        {
            return;
        }

        if (wordEnd < wordStart)
        {
            sink.Error(AnimationIssueCodes.TimingWordRangeInverted, path, $"wordEnd ({wordEnd}) é menor que wordStart ({wordStart}).",
                expected: new JsonObject { ["min"] = wordStart }, actual: JsonValue.Create(wordEnd),
                hint: "wordEnd é inclusivo e precisa ser maior ou igual a wordStart.");
            return;
        }

        var previous = previousWordEnd;
        previousWordEnd = wordEnd;
        if (previous is { } before && wordStart <= before)
        {
            sink.Error(AnimationIssueCodes.TimingWordsOutOfOrder, path + "/wordStart",
                $"wordStart ({wordStart}) não passa do wordEnd ({before}) da cena anterior por palavras.",
                expected: new JsonObject { ["min"] = before + 1 }, actual: JsonValue.Create(wordStart),
                hint: "Os intervalos de palavras precisam crescer sem sobreposição, na ordem das cenas.");
            return;
        }

        var firstWordFrame = AnimationTiming.WordStartFrame(words[wordStart]);
        // The next scene, or the word the cut would split, says when the tail is too long: nothing is shortened here.
        var end = AnimationTiming.SceneEndFrame(words[wordStart], words[wordEnd]) + (tailFrames ?? 0);
        if (cursor is not { } start)
        {
            // An earlier scene has no duration: this scene's start is unknown, so it has none either.
            return;
        }

        if (start > firstWordFrame)
        {
            sink.Error(AnimationIssueCodes.TimingStartsAfterFirstWord, path + "/wordStart",
                $"As cenas anteriores terminam no quadro {start}, depois do início da palavra {wordStart} (quadro {firstWordFrame}).",
                expected: JsonValue.Create(firstWordFrame), actual: JsonValue.Create(start),
                hint: $"Encurte as cenas anteriores para terminarem até o quadro {firstWordFrame}, ou comece esta cena numa palavra posterior.");
            return;
        }

        state.Timing = new(null, wordStart, wordEnd, tailFrames);
        state.StartFrame = start;
        state.EndFrame = end;
        state.DurationFrames = end - start;
    }

    private void TimingMissing(string path) =>
        sink.Error(AnimationIssueCodes.TimingMissing, path, "A cena não tem timing.",
            hint: "Use { \"durationFrames\": n } (30 quadros = 1 s) ou { \"wordStart\": i, \"wordEnd\": j } com narração.");

    private void Incomplete(string path, string name) =>
        sink.Error(AnimationIssueCodes.TimingIncomplete, path, $"Timing por palavras sem {name}.",
            hint: "Informe wordStart e wordEnd (inclusivo) juntos.");

    /// <summary>
    /// Checks a <c>durationRule</c>. For a scene the pointer is <c>timing/durationFrames</c> when
    /// timed by frames and <c>timing</c> when timed by words; for a layer it is <c>endFrame</c>,
    /// except <c>fromWords</c> without narration, which points at the layer itself.
    /// </summary>
    private void CheckDurationRule(AnimationDurationRule rule, int duration, bool wordTimed, JsonObject? props,
        string valuePath, string timingPath, string nodePath, bool isLayer)
    {
        switch (rule.Kind)
        {
            case AnimationDurationRule.Fixed:
                if (wordTimed)
                {
                    RuleViolation(timingPath, $"Este template exige exatamente {rule.Frames} quadros por durationFrames; palavras não são aceitas.",
                        JsonValue.Create(rule.Frames!.Value), duration, "Use { \"durationFrames\": " + rule.Frames + " }.");
                }
                else if (duration != rule.Frames)
                {
                    RuleViolation(valuePath, $"A duração precisa ser exatamente {rule.Frames} quadros; recebeu {duration}.",
                        JsonValue.Create(rule.Frames!.Value), duration,
                        isLayer ? $"Faça endFrame − startFrame = {rule.Frames}." : $"Use durationFrames = {rule.Frames}.");
                }

                break;
            case AnimationDurationRule.Range:
                if (duration < rule.MinFrames || duration > rule.MaxFrames)
                {
                    RuleViolation(valuePath, $"A duração de {duration} quadros está fora do intervalo de {rule.MinFrames} a {rule.MaxFrames}.",
                        AnimationFieldReader.Range(rule.MinFrames!.Value, rule.MaxFrames!.Value), duration,
                        wordTimed ? "Ajuste wordStart/wordEnd para mudar a duração." : null);
                }

                break;
            case AnimationDurationRule.PerItem:
                // Without a usable list (type error or absent without default) the rule cannot be evaluated.
                if (props is null || !props.TryGetPropertyValue(rule.ItemsProp!, out var listNode) || listNode is not JsonArray list)
                {
                    break;
                }

                var min = list.Count * rule.MinFramesPerItem!.Value;
                var max = list.Count * rule.MaxFramesPerItem!.Value;
                if (duration < min || duration > max)
                {
                    RuleViolation(valuePath,
                        $"Com {list.Count} itens em {rule.ItemsProp}, a duração vai de {min} a {max} quadros; recebeu {duration}.",
                        new JsonObject { ["min"] = min, ["max"] = max, ["items"] = list.Count }, duration,
                        $"Cada item ocupa de {rule.MinFramesPerItem} a {rule.MaxFramesPerItem} quadros: ajuste a duração ou a quantidade de itens.");
                }

                break;
            case AnimationDurationRule.FromWords:
                if (isLayer)
                {
                    if (narrationState == NarrationState.Absent)
                    {
                        RuleViolation(nodePath, "Este elemento acompanha a narração e exige audio.narration no documento.",
                            JsonValue.Create("audio.narration"), duration, "Declare audio.narration ou use outro elemento.");
                    }
                }
                else if (!wordTimed)
                {
                    RuleViolation(timingPath, "Este template exige timing por palavras ({ wordStart, wordEnd }).",
                        JsonValue.Create("wordStart/wordEnd"), duration, "Troque durationFrames por wordStart e wordEnd da narração.");
                }

                break;
        }
    }

    private void RuleViolation(string path, string message, JsonNode expected, int actual, string? hint) =>
        sink.Error(AnimationIssueCodes.DurationRuleViolation, path, message, expected: expected, actual: JsonValue.Create(actual), hint: hint);
}
