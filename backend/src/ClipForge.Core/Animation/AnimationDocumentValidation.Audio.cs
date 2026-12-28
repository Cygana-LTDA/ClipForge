using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// <c>audio.music</c> and <c>audio.sonify</c>, which exist from document v2 on
/// (docs/index.html#animacao-validacao, "Áudio da v2"). Same rules and suppression as the
/// TypeScript validator: any error inside the object stops its lookups (track, frequency range).
/// </summary>
internal sealed partial class AnimationDocumentValidation
{
    private static readonly string[] MusicFields = ["trackId", "volume", "duckUnderSpeech", "startSeconds"];
    private static readonly string[] SonifySoundFields = ["mode", "scale", "waveform", "minHz", "maxHz", "volume"];
    private static readonly string[] SonifyFields = ["enabled", .. SonifySoundFields, "scenes"];
    private static readonly string[] SonifySceneFields = ["scene", .. SonifySoundFields];
    private const int MaxSonifyScenes = 100;

    private AnimationCompositionMusic? music;
    private AnimationMusicTrack? musicTrack;
    private AnimationCompositionSonify? sonify;

    /// <summary>What <c>audio.sonify.scenes</c> names, checked when the scenes are known.</summary>
    private readonly List<(string Path, string Scene)> sonifyScenes = [];

    private void ReadMusic(JsonElement element, string path)
    {
        if (!reader.RequireObject(element, path, "audio.music"))
        {
            return;
        }

        var errors = sink.ErrorCount;
        reader.CheckUnknown(element, path, MusicFields);
        string? trackId = null;
        if (reader.TryGetRequired(element, "trackId", path, out var trackElement,
                hint: "Use o id de uma faixa do catálogo de trilhas (GET /api/vertical-ads/tracks).") &&
            reader.TryText(trackElement, path + "/trackId", 1, AnimationCompositionMusic.MaxTrackIdLength, out var trackText))
        {
            trackId = trackText;
        }

        var volume = ReadOptionalNumber(element, "volume", path, 0, 1) ?? AnimationCompositionMusic.DefaultVolume;
        var duck = AnimationCompositionMusic.DefaultDuckUnderSpeech;
        if (element.TryGetProperty("duckUnderSpeech", out var duckElement) &&
            reader.TryBoolean(duckElement, path + "/duckUnderSpeech", out var duckValue))
        {
            duck = duckValue;
        }

        var start = ReadOptionalNumber(element, "startSeconds", path, 0, AnimationCompositionMusic.MaxStartSeconds)
            ?? AnimationCompositionMusic.DefaultStartSeconds;
        if (sink.ErrorCount != errors || trackId is null)
        {
            return;
        }

        // Lookups in a fixed order, each meaningful only when the previous passed (same order in TypeScript):
        // track_not_found, track_unavailable, start_after_end.
        var track = context.MusicTracks.FirstOrDefault(item => string.Equals(item.TrackId, trackId, StringComparison.Ordinal));
        if (track is null)
        {
            sink.Error(AnimationIssueCodes.MusicTrackNotFound, path + "/trackId", $"A faixa \"{trackId}\" não existe no catálogo de trilhas.",
                expected: AnimationFieldReader.Strings(context.MusicTracks.Where(item => item.Available).Select(item => item.TrackId)),
                actual: JsonValue.Create(trackId),
                hint: context.MusicCatalogNotice ?? "Use um id de expected. O catálogo é o clipforge.track-catalog mantido por music.py scan.");
            return;
        }

        if (!track.Available)
        {
            sink.Error(AnimationIssueCodes.MusicTrackUnavailable, path + "/trackId",
                $"A faixa \"{trackId}\" está no catálogo, mas não pode ser mixada (sem nota de licença ou sem o arquivo de áudio).",
                actual: JsonValue.Create(trackId),
                hint: "Escolha uma faixa com licença registrada, ou guarde a nota de licença e o áudio na pasta do catálogo.");
            return;
        }

        if (track.DurationSeconds is { } duration && start >= duration)
        {
            sink.Error(AnimationIssueCodes.MusicStartAfterEnd, path + "/startSeconds",
                $"startSeconds = {AnimationFieldReader.Num(start)} não é menor que a duração da faixa ({AnimationFieldReader.Num(duration)} s).",
                expected: new JsonObject { ["lessThan"] = duration }, actual: JsonValue.Create(start),
                hint: "Comece a faixa antes do fim dela; o dropAt do catálogo é um bom ponto de partida.");
            return;
        }

        music = new(trackId, volume, duck, start);
        musicTrack = track;
    }

    private void ReadSonify(JsonElement element, string path)
    {
        if (!reader.RequireObject(element, path, "audio.sonify"))
        {
            return;
        }

        var errors = sink.ErrorCount;
        reader.CheckUnknown(element, path, SonifyFields);
        var enabled = false;
        if (reader.TryGetRequired(element, "enabled", path, out var enabledElement, hint: "Use true para gerar o som dos dados ou false para desligar.") &&
            reader.TryBoolean(enabledElement, path + "/enabled", out var enabledValue))
        {
            enabled = enabledValue;
        }

        var sound = ReadSonifySound(element, path, new(AnimationCompositionSonify.PitchMode, AnimationCompositionSonify.SeriesScale,
            AnimationCompositionSonify.DefaultWaveform, AnimationCompositionSonify.DefaultMinHz, AnimationCompositionSonify.DefaultMaxHz,
            AnimationCompositionSonify.DefaultVolume));
        if (sink.ErrorCount != errors || sound is null)
        {
            return;
        }

        var scenes = element.TryGetProperty("scenes", out var list) ? ReadSonifyScenes(list, path + "/scenes", sound) : null;
        if (enabled && sink.ErrorCount == errors)
        {
            sonify = sound with { Scenes = scenes };
        }
    }

    /// <summary>A scene with its own sound says only what changes; the rest is the document's.</summary>
    private List<AnimationSceneSonify>? ReadSonifyScenes(JsonElement list, string path, AnimationCompositionSonify inherited)
    {
        if (!reader.RequireArray(list, path, "audio.sonify.scenes"))
        {
            return null;
        }

        var count = list.GetArrayLength();
        if (count is < 1 or > MaxSonifyScenes)
        {
            sink.Error(AnimationIssueCodes.SchemaRange, path, $"audio.sonify.scenes aceita de 1 a {MaxSonifyScenes} cenas; veio {count}.",
                expected: AnimationFieldReader.Range(1, MaxSonifyScenes), actual: JsonValue.Create(count));
            return null;
        }

        var scenes = new List<AnimationSceneSonify>();
        var index = 0;
        foreach (var item in list.EnumerateArray())
        {
            var itemPath = $"{path}/{index++}";
            if (!reader.RequireObject(item, itemPath, "audio.sonify.scenes"))
            {
                continue;
            }

            reader.CheckUnknown(item, itemPath, SonifySceneFields);
            var hasScene = reader.TryGetRequired(item, "scene", itemPath, out var sceneElement, hint: "Use o id de uma cena data-sound.* deste documento.");
            var scene = "";
            hasScene = hasScene && reader.TryString(sceneElement, itemPath + "/scene", out scene);
            var sound = ReadSonifySound(item, itemPath, inherited);
            if (hasScene)
            {
                sonifyScenes.Add((itemPath + "/scene", scene));
            }

            if (hasScene && sound is not null)
            {
                scenes.Add(new(scene, sound));
            }
        }

        return scenes;
    }

    /// <summary>Runs after the scenes are read, also when the Sonify is off: the reference is wrong either way.</summary>
    private void CheckSonifyScenes()
    {
        var named = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var (path, id) in sonifyScenes)
        {
            var known = scenes.Any(scene => string.Equals(scene.Id, id, StringComparison.OrdinalIgnoreCase) &&
                scene.TemplateReference is { } reference && AnimationSonify.IsSonifiedTemplate(reference));
            if (known && named.Add(id))
            {
                continue;
            }

            sink.Error(AnimationIssueCodes.SonifySceneInvalid, path,
                known ? $"A cena {id} já tem um som em audio.sonify.scenes." : $"\"{id}\" não é o id de uma cena data-sound.* deste documento.",
                actual: JsonValue.Create(id), hint: "Cada item muda o som de uma cena data-sound.*, uma vez só.");
        }
    }

    private AnimationCompositionSonify? ReadSonifySound(JsonElement element, string path, AnimationCompositionSonify inherited)
    {
        var errors = sink.ErrorCount;
        var mode = ReadOptionalEnum(element, "mode", path, AnimationCompositionSonify.Modes) ?? inherited.Mode;
        var scale = ReadOptionalEnum(element, "scale", path, AnimationCompositionSonify.Scales) ?? inherited.Scale;
        var waveform = ReadOptionalEnum(element, "waveform", path, AnimationCompositionSonify.Waveforms) ?? inherited.Waveform;
        var minHz = ReadOptionalNumber(element, "minHz", path, AnimationCompositionSonify.LowestHz, AnimationCompositionSonify.HighestHz) ?? inherited.MinHz;
        var maxHz = ReadOptionalNumber(element, "maxHz", path, AnimationCompositionSonify.LowestHz, AnimationCompositionSonify.HighestHz) ?? inherited.MaxHz;
        var volume = ReadOptionalNumber(element, "volume", path, 0, 1) ?? inherited.Volume;
        if (sink.ErrorCount != errors)
        {
            return null;
        }

        // Checked with the defaults applied, also when enabled is false: the range is invalid either way.
        if (maxHz <= minHz)
        {
            sink.Error(AnimationIssueCodes.SonifyFrequencyRangeInverted, path,
                $"maxHz ({AnimationFieldReader.Num(maxHz)}) precisa ser maior que minHz ({AnimationFieldReader.Num(minHz)}), com os padrões aplicados.",
                expected: new JsonObject { ["minHz"] = minHz, ["maxHzGreaterThan"] = minHz }, actual: JsonValue.Create(maxHz),
                hint: $"Os padrões são minHz {AnimationFieldReader.Num(AnimationCompositionSonify.DefaultMinHz)} e maxHz {AnimationFieldReader.Num(AnimationCompositionSonify.DefaultMaxHz)}; informe os dois quando mudar um.");
            return null;
        }

        return new(mode, scale, waveform, minHz, maxHz, volume);
    }

    /// <summary>An optional finite number in <c>[min, max]</c>; out of range is <c>schema.range</c>. Null when absent or invalid.</summary>
    private double? ReadOptionalNumber(JsonElement obj, string name, string path, double min, double max)
    {
        if (!obj.TryGetProperty(name, out var element))
        {
            return null;
        }

        var fieldPath = path + "/" + name;
        if (!reader.TryNumber(element, fieldPath, out var value))
        {
            return null;
        }

        if (value < min || value > max)
        {
            sink.Error(AnimationIssueCodes.SchemaRange, fieldPath,
                $"O valor {AnimationFieldReader.Num(value)} está fora do intervalo de {AnimationFieldReader.Num(min)} a {AnimationFieldReader.Num(max)}.",
                expected: AnimationFieldReader.Range(min, max), actual: JsonValue.Create(value));
            return null;
        }

        return value;
    }

    private string? ReadOptionalEnum(JsonElement obj, string name, string path, IReadOnlyList<string> values)
    {
        if (!obj.TryGetProperty(name, out var element))
        {
            return null;
        }

        var fieldPath = path + "/" + name;
        if (!reader.TryString(element, fieldPath, out var text))
        {
            return null;
        }

        if (values.Contains(text))
        {
            return text;
        }

        sink.Error(AnimationIssueCodes.SchemaEnum, fieldPath, $"\"{text}\" não está entre {string.Join(", ", values)}.",
            expected: AnimationFieldReader.Strings(values), actual: JsonValue.Create(text));
        return null;
    }

    /// <summary>Audio warnings; called only when the document has no error, like every other warning.</summary>
    private void AddAudioWarnings(int total)
    {
        if (music is not null && musicTrack?.DurationSeconds is { } duration)
        {
            // Integer microseconds, as everywhere else, so C# and TypeScript agree on the boundary.
            var available = AnimationTiming.SecondsToMicroseconds(duration) - AnimationTiming.SecondsToMicroseconds(music.StartSeconds);
            if (available * AnimationTiming.Fps < total * AnimationTiming.MicrosecondsPerSecond)
            {
                sink.Warning(AnimationIssueCodes.MusicEndsEarly, "/audio/music",
                    $"A faixa tem {AnimationFieldReader.Num(duration)} s e, começando em {AnimationFieldReader.Num(music.StartSeconds)} s, acaba antes do fim do documento ({Seconds(total)} s).",
                    expected: new JsonObject { ["minSeconds"] = total / (double)AnimationTiming.Fps },
                    actual: JsonValue.Create(available / (double)AnimationTiming.MicrosecondsPerSecond),
                    hint: "O fim fica sem música (ela não é repetida). Use startSeconds menor ou uma faixa mais longa.");
            }
        }

        if (sonify is not null && !scenes.Any(scene => scene.TemplateReference is { } reference && AnimationSonify.IsSonifiedTemplate(reference)))
        {
            sink.Warning(AnimationIssueCodes.SonifyNoDataScenes, "/audio/sonify",
                "O Sonify está ligado, mas nenhuma cena usa data-sound.metric ou data-sound.sequence; a trilha sairá em silêncio.",
                expected: AnimationFieldReader.Strings(AnimationSonify.SonifiedTemplates.Select(item => item.Id + "@" + item.Version)),
                hint: "Use um template DataSound ou desligue o Sonify (enabled: false).");
        }
    }
}
