using System.Globalization;

namespace ClipForge.Core.Color;

/// <summary>Something to show to the person. It blocks nothing.</summary>
/// <param name="LayerId">Null when it is about the recording or the whole grade.</param>
/// <param name="Code">Stable, for a screen or an agent.</param>
public sealed record GradeNotice(string? LayerId, string Code, string Message);

/// <summary>What is probably wrong or lost in a valid grade, from the document and the marks of the file (docs/index.html#cor-entrada).</summary>
public static class GradeNotices
{
    /// <summary>Conversions made twice, missing, late or for another kind of recording.</summary>
    /// <param name="source">Null when nobody read the marks of the file.</param>
    public static IReadOnlyList<GradeNotice> Conversions(GradeDocument grade, GradeSource? source = null)
    {
        var notices = new List<GradeNotice>();
        // What the picture is at this point, by the names of the lut options; null when nobody knows.
        var now = source is null ? null : source.IsHlg ? "hlg" : source.IsPq ? "pq" : source.SaysOrdinary ? LutLayer.Ordinary : null;
        var (converted, styled) = (false, false);
        foreach (var layer in grade.Layers.Where(Grading.On))
        {
            void Say(string code, string message) => notices.Add(new(layer.Id, code, message));
            var role = GradeStages.IsLut(layer) ? layer.Options?.GetValueOrDefault("role") : null;
            var (expects, produces) = layer.Type switch
            {
                "hdr" => (layer.Options?.GetValueOrDefault("transfer"), LutLayer.Ordinary),
                "log" => (layer.Options?.GetValueOrDefault("profile"), LutLayer.Ordinary),
                "lut" => (Known(layer.Options?.GetValueOrDefault("expects")) ?? (role == LutLayer.Creative ? LutLayer.Ordinary : null),
                    // A technical table that says nothing is taken for the usual one, to ordinary video.
                    Known(layer.Options?.GetValueOrDefault("produces")) ?? LutLayer.Ordinary),
                _ => (LutLayer.Ordinary, LutLayer.Ordinary)
            };
            if (GradeStages.IsConversion(layer) || role == LutLayer.Technical)
            {
                if (converted) Say("converted-twice", "A gravação já foi convertida por uma camada anterior. Converter de novo estraga a cor: deixe só uma conversão.");
                else if (now == LutLayer.Ordinary && expects != LutLayer.Ordinary)
                    Say("source-ordinary", "O arquivo diz que a gravação já é de cor comum (BT.709). Só converta se tiver certeza de que ela é Log ou HDR.");
                else if (Differ(now, expects)) Say("wrong-source", $"Esta conversão espera {Label(expects!)}, e a imagem chega em {Label(now!)}.");
                if (styled && role == LutLayer.Technical) Say("conversion-late", "Esta LUT técnica está depois de outra camada de cor. A conversão da gravação vem primeiro.");
                (converted, now) = (true, produces);
                continue;
            }
            if (role == LutLayer.Creative)
            {
                if (Differ(now, expects)) Say("wrong-input", $"Esta LUT espera {Label(expects!)}, e a imagem chega em {Label(now!)}. Converta antes, ou troque a LUT.");
                now = produces;
            }
            styled = true;
        }
        if (source?.IsHdr == true && !converted) notices.Add(new(null, "hdr-not-converted", "A gravação é HDR e está sem conversão. As cores saem lavadas até você converter."));
        else if (converted && now != LutLayer.Ordinary) notices.Add(new(null, "not-ordinary", $"O resultado sai em {Label(now!)}, e o vídeo é de cor comum (BT.709). Falta uma conversão."));
        return notices;

        static string? Known(string? word) => word == LutLayer.Unknown ? null : word;
        static bool Differ(string? now, string? expects) => now is not null && expects is not null && now != expects;
        static string Label(string name) => name switch { LutLayer.Ordinary => "cor comum (BT.709)", "hlg" => "HDR (HLG)", "pq" => "HDR (PQ)", _ => GradeLogProfiles.Find(name)?.Label ?? name };
    }

    /// <summary>
    /// What a <c>.cube</c> of this grade leaves out or needs the person to know. The file is one table of colours: it has no time, no place in the picture and no
    /// field to say what it expects.
    /// </summary>
    /// <param name="find">The imported table of a SHA-256; without it, the loss of folding one is not measured.</param>
    /// <param name="size">The points of the file; without it, <see cref="GradeStages.Size"/>. With fewer than that, what the file loses is measured.</param>
    public static IReadOnlyList<GradeNotice> Export(GradeDocument grade, Func<string, CubeLut?>? find = null, int? size = null, CancellationToken ct = default)
    {
        var notices = new List<GradeNotice>();
        foreach (var layer in grade.Layers.Where(Grading.On))
        {
            void Say(string code, string message) => notices.Add(new(layer.Id, code, message));
            if (GradeSteps.IsPlaced(layer)) Say("mask", "A máscara não vai: uma LUT não sabe em que parte da imagem está. A camada valeria para a imagem inteira.");
            if (layer.Keys?.Where(pair => pair.Value.Any(point => point.Value != pair.Value[0].Value)).Select(pair => pair.Key).ToArray() is { Length: > 0 } moving)
                Say("animation", $"A animação não vai ({string.Join(", ", moving)}): uma LUT guarda um momento só.");
            if (GradeStages.IsConversion(layer) || GradeStages.IsLut(layer) && layer.Options?.GetValueOrDefault("role") == LutLayer.Technical)
                Say("needs-source", "A LUT leva a conversão junto. Ela só serve para gravações do mesmo tipo, sem conversão antes.");
            if (GradeStages.IsLut(layer)) Say("license", "O resultado contém uma LUT importada. Confira se a licença dela deixa repassar.");
        }
        if (GradeEffects.Halates(grade)) notices.Add(new(null, "halation", "O halo não vai: ele depende dos pontos vizinhos, e uma LUT só conhece uma cor por vez."));
        if (GradeEffects.Grains(grade)) notices.Add(new(null, "grain", "O grão não vai: ele muda a cada quadro, e uma LUT é parada."));
        if (!grade.Layers.All(Grading.On)) notices.Add(new(null, "layer-off", "As camadas desligadas ou com força 0 não vão."));
        var (needed, folded) = (GradeStages.Size(grade), grade.Layers.Any(layer => Grading.On(layer) && GradeStages.IsLut(layer)));
        // A file smaller than the table of the picture bends less than the colour does, also with no imported table inside: in Log with 17 points, 14 levels.
        if (folded ? find is not null : size < needed)
        {
            var fit = GradeStages.Fold(Grading.Compile(Grading.At(GradeSteps.Everywhere(grade), 0), find is null ? null : CubeLut.Context(find)), size ?? needed, ct);
            if (!folded && fit.Ninetynine > 1)
                notices.Add(new(null, "precision", string.Create(CultureInfo.GetCultureInfo("pt-BR"), $"Com {size} pontos, o arquivo perde precisão: até {fit.Ninetynine:F1} níveis de 255 em 99% das cores, e {fit.Worst:F1} no pior caso. Com {needed}, ele sai como no vídeo.")));
            else if (folded && !fit.Fits)
                notices.Add(new(null, "precision", string.Create(CultureInfo.GetCultureInfo("pt-BR"), $"Uma LUT importada perde precisão ao ser juntada: até {fit.Ninetynine:F1} níveis de 255 em 99% das cores, e {fit.Worst:F1} no pior caso.")));
        }
        return notices;
    }
}
