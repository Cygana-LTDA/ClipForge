using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace ClipForge.Core.Animation;

/// <summary>
/// Deterministic JSON for the composition and the render input, so the API can hash and write
/// them byte for byte the same way on every run. Record fields keep the order of the spec;
/// prop objects are written with keys in ordinal (UTF-16) order, the default order of
/// JavaScript's <c>sort()</c>. Strings are escaped exactly as <c>JSON.stringify</c> does and
/// numbers use the ECMAScript <c>Number.prototype.toString</c> form, so <c>230.0</c> becomes
/// <c>230</c> and <c>1e21</c> becomes <c>1e+21</c>. The output does not depend on the culture.
/// </summary>
public static class AnimationCanonicalJson
{
    public static string Serialize(AnimationComposition composition, bool indented = false)
    {
        var writer = new CanonicalWriter(indented);
        WriteComposition(writer, composition);
        return writer.ToString();
    }

    public static string Serialize(AnimationRenderInput input, bool indented = false)
    {
        var writer = new CanonicalWriter(indented);
        WriteRenderInput(writer, input);
        return writer.ToString();
    }

    /// <summary>UTF-8 without BOM, ready to hash or write.</summary>
    public static byte[] SerializeToUtf8(AnimationComposition composition, bool indented = false) =>
        Encoding.UTF8.GetBytes(Serialize(composition, indented));

    public static byte[] SerializeToUtf8(AnimationRenderInput input, bool indented = false) =>
        Encoding.UTF8.GetBytes(Serialize(input, indented));

    /// <summary>
    /// ECMAScript Number::toString for finite values: the shortest round-trip digits, plain
    /// notation for exponents from -7 to 20 and <c>d.ddde±n</c> otherwise. Negative zero is <c>0</c>.
    /// </summary>
    public static string FormatNumber(double value)
    {
        if (!double.IsFinite(value))
        {
            throw new ArgumentOutOfRangeException(nameof(value), "JSON só aceita números finitos.");
        }

        if (value == 0)
        {
            return "0";
        }

        if (value < 0)
        {
            return "-" + FormatNumber(-value);
        }

        // "R" is the shortest round-trip representation since .NET Core 3.0, e.g. "1.2345E-07".
        var roundTrip = value.ToString("R", CultureInfo.InvariantCulture);
        var exponentIndex = roundTrip.IndexOfAny(['E', 'e']);
        var mantissa = exponentIndex < 0 ? roundTrip : roundTrip[..exponentIndex];
        var exponent = exponentIndex < 0 ? 0 : int.Parse(roundTrip[(exponentIndex + 1)..], NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
        var point = mantissa.IndexOf('.');
        var allDigits = point < 0 ? mantissa : mantissa.Remove(point, 1);
        var integerDigits = point < 0 ? mantissa.Length : point;

        var leadingZeros = allDigits.Length - allDigits.TrimStart('0').Length;
        var digits = allDigits.Trim('0');
        // value = 0.digits × 10^n
        var n = integerDigits + exponent - leadingZeros;
        var k = digits.Length;

        if (k <= n && n <= 21)
        {
            return digits + new string('0', n - k);
        }

        if (0 < n && n <= 21)
        {
            return digits[..n] + "." + digits[n..];
        }

        if (-6 < n && n <= 0)
        {
            return "0." + new string('0', -n) + digits;
        }

        var e = n - 1;
        var sign = e < 0 ? "-" : "+";
        var magnitude = Math.Abs(e).ToString(CultureInfo.InvariantCulture);
        return k == 1
            ? digits + "e" + sign + magnitude
            : digits[0] + "." + digits[1..] + "e" + sign + magnitude;
    }

    private static void WriteComposition(CanonicalWriter w, AnimationComposition c)
    {
        w.BeginObject();
        w.Name("contract").String(c.Contract);
        w.Name("version").Int(c.Version);
        w.Name("revisionId").Guid(c.RevisionId);
        w.Name("documentSha256").String(c.DocumentSha256);
        w.Name("manifestSha256").String(c.ManifestSha256);
        w.Name("width").Int(c.Width);
        w.Name("height").Int(c.Height);
        w.Name("fps").Int(c.Fps);
        w.Name("durationFrames").Int(c.DurationFrames);
        w.Name("brand").String(c.Brand);
        // Only when the document has it: every composition from before the field keeps its bytes.
        if (c.Destination is { } destination)
        {
            w.Name("destination").String(destination);
        }

        w.Name("narration");
        if (c.Narration is { } narration)
        {
            w.BeginObject();
            w.Name("narrationRevisionId").String(narration.NarrationRevisionId);
            w.Name("transcriptRevisionId").String(narration.TranscriptRevisionId);
            w.Name("transcriptContentHash").String(narration.TranscriptContentHash);
            w.EndObject();
        }
        else
        {
            w.Null();
        }

        w.Name("words");
        if (c.Words is { } words)
        {
            w.BeginArray();
            foreach (var word in words)
            {
                w.BeginObject();
                w.Name("index").Int(word.Index);
                w.Name("text").String(word.Text);
                w.Name("startFrame").Int(word.StartFrame);
                w.Name("endFrame").Int(word.EndFrame);
                w.EndObject();
            }

            w.EndArray();
        }
        else
        {
            w.Null();
        }

        // v2 keys only in a v2 composition: a v1 composition keeps its v1 bytes (read compatibility).
        if (c.Version >= 2)
        {
            WriteAudio(w, c);
        }

        w.Name("data").BeginArray();
        foreach (var series in c.Data)
        {
            WriteSeries(w, series);
        }

        w.EndArray();

        w.Name("scenes").BeginArray();
        foreach (var scene in c.Scenes)
        {
            WriteScene(w, scene);
        }

        w.EndArray();
        w.EndObject();
    }

    private static void WriteAudio(CanonicalWriter w, AnimationComposition c)
    {
        w.Name("music");
        if (c.Music is { } music)
        {
            w.BeginObject()
                .Name("trackId").String(music.TrackId)
                .Name("volume").Number(music.Volume)
                .Name("duckUnderSpeech").Raw(music.DuckUnderSpeech ? "true" : "false")
                .Name("startSeconds").Number(music.StartSeconds)
                .EndObject();
        }
        else
        {
            w.Null();
        }

        w.Name("sonify");
        if (c.Sonify is { } sonify)
        {
            w.BeginObject()
                .Name("mode").String(sonify.Mode)
                .Name("scale").String(sonify.Scale)
                .Name("waveform").String(sonify.Waveform)
                .Name("minHz").Number(sonify.MinHz)
                .Name("maxHz").Number(sonify.MaxHz)
                .Name("volume").Number(sonify.Volume);
            // Written only when the document has it, so the composition of every other document keeps its bytes.
            if (sonify.Scenes is { } scenes)
            {
                w.Name("scenes").BeginArray();
                foreach (var (scene, sound) in scenes)
                {
                    w.BeginObject()
                        .Name("scene").String(scene)
                        .Name("mode").String(sound.Mode)
                        .Name("scale").String(sound.Scale)
                        .Name("waveform").String(sound.Waveform)
                        .Name("minHz").Number(sound.MinHz)
                        .Name("maxHz").Number(sound.MaxHz)
                        .Name("volume").Number(sound.Volume)
                        .EndObject();
                }

                w.EndArray();
            }

            w.EndObject();
        }
        else
        {
            w.Null();
        }
    }

    private static void WriteSeries(CanonicalWriter w, AnimationDataSeries series)
    {
        w.BeginObject();
        w.Name("id").String(series.Id);
        w.Name("label").String(series.Label);
        if (series.Unit is not null)
        {
            w.Name("unit").String(series.Unit);
        }

        w.Name("curve").String(series.Curve);
        w.Name("points").BeginArray();
        foreach (var point in series.Points)
        {
            w.BeginArray().Number(point.X).Number(point.Y).EndArray();
        }

        w.EndArray();
        w.Name("source").BeginObject();
        w.Name("publisher").String(series.Source.Publisher);
        if (series.Source.Title is not null)
        {
            w.Name("title").String(series.Source.Title);
        }

        if (series.Source.Url is { } url)
        {
            w.Name("url").String(url);
        }

        if (series.Source.Origin is { } origin)
        {
            w.Name("origin").String(origin);
        }

        if (series.Source.Note is { } note)
        {
            w.Name("note").String(note);
        }

        w.Name("accessedAt").String(series.Source.AccessedAt);
        w.EndObject();
        w.EndObject();
    }

    private static void WriteScene(CanonicalWriter w, AnimationCompositionScene scene)
    {
        w.BeginObject();
        w.Name("id").String(scene.Id);
        w.Name("name").String(scene.Name);
        w.Name("kind").String(scene.Kind);
        w.Name("startFrame").Int(scene.StartFrame);
        w.Name("endFrame").Int(scene.EndFrame);
        w.Name("durationFrames").Int(scene.DurationFrames);
        w.Name("timing").BeginObject();
        if (scene.Timing.DurationFrames is { } frames)
        {
            w.Name("durationFrames").Int(frames);
        }

        if (scene.Timing.WordStart is { } wordStart)
        {
            w.Name("wordStart").Int(wordStart);
        }

        if (scene.Timing.WordEnd is { } wordEnd)
        {
            w.Name("wordEnd").Int(wordEnd);
        }

        // Only when the document writes it, so the composition of a document without it does not change.
        if (scene.Timing.TailFrames is { } tail)
        {
            w.Name("tailFrames").Int(tail);
        }

        w.EndObject();
        w.Name("transition").BeginObject().Name("kind").String(scene.Transition.Kind);
        if (scene.Transition.DurationFrames is { } entering)
        {
            w.Name("durationFrames").Int(entering);
        }

        if (scene.Transition.Curve is { } curve)
        {
            w.Name("curve").String(curve);
        }

        if (scene.Transition.Direction is { } direction)
        {
            w.Name("direction").String(direction);
        }

        w.EndObject();

        if (scene.Template is { } template)
        {
            w.Name("template");
            WriteReference(w, template);
            w.Name("props");
            WriteNode(w, scene.Props ?? []);
        }

        if (scene.Layers is { } layers)
        {
            w.Name("layers").BeginArray();
            foreach (var layer in layers)
            {
                w.BeginObject();
                w.Name("id").String(layer.Id);
                w.Name("element");
                WriteReference(w, layer.Element);
                w.Name("startFrame").Int(layer.StartFrame);
                w.Name("endFrame").Int(layer.EndFrame);
                w.Name("z").Int(layer.Z);
                w.Name("props");
                WriteNode(w, layer.Props);
                w.EndObject();
            }

            w.EndArray();
        }

        w.EndObject();
    }

    private static void WriteReference(CanonicalWriter w, AnimationEntryReference reference) =>
        w.BeginObject().Name("id").String(reference.Id).Name("version").Int(reference.Version).EndObject();

    private static void WriteNode(CanonicalWriter w, JsonNode? node)
    {
        switch (node)
        {
            case null:
                w.Null();
                break;
            case JsonObject obj:
                w.BeginObject();
                foreach (var (name, value) in obj.OrderBy(pair => pair.Key, StringComparer.Ordinal))
                {
                    w.Name(name);
                    WriteNode(w, value);
                }

                w.EndObject();
                break;
            case JsonArray array:
                w.BeginArray();
                foreach (var item in array)
                {
                    WriteNode(w, item);
                }

                w.EndArray();
                break;
            case JsonValue value:
                switch (value.GetValueKind())
                {
                    case JsonValueKind.String:
                        w.String(value.GetValue<string>());
                        break;
                    case JsonValueKind.Number:
                        w.Number(double.Parse(value.ToJsonString(), NumberStyles.Float, CultureInfo.InvariantCulture));
                        break;
                    case JsonValueKind.True:
                        w.Raw("true");
                        break;
                    case JsonValueKind.False:
                        w.Raw("false");
                        break;
                    default:
                        w.Null();
                        break;
                }

                break;
        }
    }

    private static void WriteRenderInput(CanonicalWriter w, AnimationRenderInput input)
    {
        w.BeginObject();
        w.Name("contract").String(AnimationRenderInput.ContractName);
        // v3 only for an overlay render: every other input keeps the v2 bytes (fixtures in animation/fixtures/render-input).
        w.Name("version").Int(input.ContractVersion);
        w.Name("jobId").Guid(input.JobId);
        w.Name("projectId").Guid(input.ProjectId);
        w.Name("revisionId").Guid(input.RevisionId);
        w.Name("profile").String(input.Profile);
        w.Name("composition");
        WriteComposition(w, input.Composition);

        w.Name("runtime").BeginObject()
            .Name("contractVersion").Int(input.Runtime.ContractVersion)
            .Name("entry").String(input.Runtime.Entry)
            .Name("bundleSha256").String(input.Runtime.BundleSha256)
            .EndObject();

        w.Name("browser").BeginObject()
            .Name("executablePath").String(input.Browser.ExecutablePath)
            .Name("version").String(input.Browser.Version)
            .Name("sha256").String(input.Browser.Sha256)
            .Name("gpu").BeginObject()
            .Name("mode").String(input.Browser.Gpu.Mode)
            .Name("adapterLuid").StringOrNull(input.Browser.Gpu.AdapterLuid)
            .Name("expectedAdapter").StringOrNull(input.Browser.Gpu.ExpectedAdapter)
            .EndObject()
            .EndObject();

        w.Name("ffmpeg").BeginObject().Name("executablePath").String(input.Ffmpeg.ExecutablePath).EndObject();

        w.Name("fonts").BeginArray();
        foreach (var font in input.Fonts)
        {
            w.BeginObject()
                .Name("token").String(font.Token)
                .Name("family").String(font.Family)
                .Name("path").String(font.Path)
                .Name("sha256").String(font.Sha256)
                .Name("weight").BeginObject().Name("min").Int(font.Weight.Min).Name("max").Int(font.Weight.Max).EndObject()
                .Name("style").String(font.Style)
                .EndObject();
        }

        w.EndArray();

        w.Name("assets").BeginArray();
        foreach (var asset in input.Assets)
        {
            w.BeginObject()
                .Name("assetId").String(asset.AssetId)
                .Name("kind").String(asset.Kind)
                .Name("path").String(asset.Path)
                .Name("sha256").String(asset.Sha256)
                .EndObject();
        }

        w.EndArray();

        w.Name("allowedRoots").BeginArray();
        foreach (var root in input.AllowedRoots)
        {
            w.String(root);
        }

        w.EndArray();
        w.Name("workDir").String(input.WorkDir);

        var capture = input.Capture;
        w.Name("capture").BeginObject()
            .Name("method").String(capture.Method)
            .Name("fallback").StringOrNull(capture.Fallback)
            .Name("format").String(capture.Format)
            .Name("quality");
        if (capture.Quality is { } quality)
        {
            w.Int(quality);
        }
        else
        {
            w.Null();
        }

        w.Name("deviceScaleFactor").Number(capture.DeviceScaleFactor)
            .Name("outputWidth").Int(capture.OutputWidth)
            .Name("outputHeight").Int(capture.OutputHeight)
            .EndObject();

        w.Name("plan").BeginObject().Name("workers").Int(input.Plan.Workers).Name("chunkFrames");
        if (input.Plan.ChunkFrames is { } chunkFrames)
        {
            w.Int(chunkFrames);
        }
        else
        {
            w.Null();
        }

        // Only a plan cut by scenes in perspective has the field: the other inputs keep their bytes.
        if (input.Plan.Cuts is { } cuts)
        {
            w.Name("cuts").BeginArray();
            foreach (var cut in cuts)
            {
                w.Int(cut);
            }

            w.EndArray();
        }

        w.Name("chunks").BeginArray();
        foreach (var chunk in input.Plan.Chunks)
        {
            w.BeginObject()
                .Name("index").Int(chunk.Index)
                .Name("startFrame").Int(chunk.StartFrame)
                .Name("endFrame").Int(chunk.EndFrame)
                .Name("worker").Int(chunk.Worker)
                .EndObject();
        }

        w.EndArray().EndObject();

        if (input.Frames is { } frames)
        {
            w.Name("frames").BeginArray();
            foreach (var frame in frames)
            {
                w.Int(frame);
            }

            w.EndArray();
        }

        if (input.Overlay is { } overlay)
        {
            w.Name("overlay").BeginObject()
                .Name("startFrame").Int(overlay.StartFrame)
                .Name("endFrame").Int(overlay.EndFrame)
                .EndObject();
        }

        w.Name("encoder");
        if (input.Encoder is { } encoder)
        {
            w.BeginObject().Name("preference").BeginArray();
            foreach (var name in encoder.Preference)
            {
                w.String(name);
            }

            w.EndArray().EndObject();
        }
        else
        {
            w.Null();
        }

        w.Name("audio");
        if (input.Audio is { } audio)
        {
            w.BeginObject().Name("mix").BeginObject()
                .Name("path").String(audio.Mix.Path)
                .Name("sha256").String(audio.Mix.Sha256)
                .Name("durationSeconds").Number(audio.Mix.DurationSeconds)
                .EndObject().EndObject();
        }
        else
        {
            w.Null();
        }

        w.Name("output").BeginObject();
        if (input.Output.PartialPath is not null)
        {
            w.Name("partialPath").String(input.Output.PartialPath);
        }

        if (input.Output.FinalPath is not null)
        {
            w.Name("finalPath").String(input.Output.FinalPath);
        }

        if (input.Output.FramesDir is not null)
        {
            w.Name("framesDir").String(input.Output.FramesDir);
        }

        if (input.Output.LintPath is not null)
        {
            w.Name("lintPath").String(input.Output.LintPath);
        }

        w.Name("frameHashesPath").String(input.Output.FrameHashesPath);
        w.EndObject();
        w.EndObject();
    }

    /// <summary>Minimal writer: compact by default, two-space indentation when asked.</summary>
    private sealed class CanonicalWriter(bool indented)
    {
        private readonly StringBuilder builder = new();
        private readonly Stack<bool> hasItems = new();
        private bool afterName;

        public override string ToString() => builder.ToString();

        public CanonicalWriter BeginObject() => Open('{');

        public CanonicalWriter EndObject() => Close('}');

        public CanonicalWriter BeginArray() => Open('[');

        public CanonicalWriter EndArray() => Close(']');

        public CanonicalWriter Name(string name)
        {
            Separator();
            AppendString(name);
            builder.Append(indented ? ": " : ":");
            afterName = true;
            return this;
        }

        public CanonicalWriter String(string value) => Value(() => AppendString(value));

        public CanonicalWriter StringOrNull(string? value) => value is null ? Null() : String(value);

        public CanonicalWriter Int(long value) => Raw(value.ToString(CultureInfo.InvariantCulture));

        public CanonicalWriter Number(double value) => Raw(FormatNumber(value));

        public CanonicalWriter Guid(Guid? value) => value is { } id ? String(id.ToString("D")) : Null();

        public CanonicalWriter Null() => Raw("null");

        public CanonicalWriter Raw(string text) => Value(() => builder.Append(text));

        private CanonicalWriter Value(Action write)
        {
            Separator();
            write();
            return this;
        }

        private CanonicalWriter Open(char token)
        {
            Separator();
            builder.Append(token);
            hasItems.Push(false);
            return this;
        }

        private CanonicalWriter Close(char token)
        {
            var any = hasItems.Pop();
            if (indented && any)
            {
                NewLine();
            }

            builder.Append(token);
            return this;
        }

        private void Separator()
        {
            if (afterName)
            {
                afterName = false;
                return;
            }

            if (hasItems.Count == 0)
            {
                return;
            }

            if (hasItems.Peek())
            {
                builder.Append(',');
            }
            else
            {
                hasItems.Pop();
                hasItems.Push(true);
            }

            if (indented)
            {
                NewLine();
            }
        }

        private void NewLine()
        {
            builder.Append('\n');
            builder.Append(' ', hasItems.Count * 2);
        }

        /// <summary>JSON.stringify escaping: quote, backslash, C0 controls and lone surrogates only.</summary>
        private void AppendString(string value)
        {
            builder.Append('"');
            for (var i = 0; i < value.Length; i++)
            {
                var c = value[i];
                switch (c)
                {
                    case '"': builder.Append("\\\""); break;
                    case '\\': builder.Append("\\\\"); break;
                    case '\b': builder.Append("\\b"); break;
                    case '\f': builder.Append("\\f"); break;
                    case '\n': builder.Append("\\n"); break;
                    case '\r': builder.Append("\\r"); break;
                    case '\t': builder.Append("\\t"); break;
                    default:
                        var lone = char.IsSurrogate(c) &&
                            !(char.IsHighSurrogate(c) && i + 1 < value.Length && char.IsLowSurrogate(value[i + 1])) &&
                            !(char.IsLowSurrogate(c) && i > 0 && char.IsHighSurrogate(value[i - 1]));
                        if (c < ' ' || lone)
                        {
                            builder.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        }
                        else
                        {
                            builder.Append(c);
                        }

                        break;
                }
            }

            builder.Append('"');
        }
    }
}
