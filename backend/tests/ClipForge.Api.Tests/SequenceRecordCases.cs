using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>The sequences of the record. Every ID and every time is fixed: the same code always writes the same bytes.</summary>
internal static partial class SequenceRecordCases
{
    internal const string RenderName = "render";
    private static readonly RecordWindow Export = new("exportacao", "export");
    private static readonly SequenceSourceStream Picture = new(0, "video", new(1, 15_360), 0, 184_320, null);
    /// <summary>12 s of 30 fps picture and 48 kHz sound, both from zero.</summary>
    private static readonly SequenceSource Plain = new(Id(9, 1), "fonte.mp4", new string('a', 64), 0, 12_000_000,
        [Picture, new(1, "audio", new(1, 48_000), 0, 576_000, 48_000)]);
    /// <summary>A live recording: clocks in milliseconds, 44.1 kHz, and the sound starts 23 ms after the picture.</summary>
    private static readonly SequenceSource Live = new(Id(9, 2), "live.mkv", new string('c', 64), 21_000, 12_000_000,
        [new(0, "video", new(1, 1_000), 21, null, null), new(1, "audio", new(1, 1_000), 44, null, 44_100)]);
    private static readonly AssemblyTranscript Transcript = new(Id(8, 1), new string('b', 64),
        [new(0, 0, .3m, "Você"), new(1, .3m, .7m, "avistou"), new(2, .7m, .9m, "a"), new(3, .9m, 1.3m, "Terra"), new(4, 1.3m, 1.9m, "inteira."),
            new(5, 2, 2.4m, "Que"), new(6, 2.4m, 2.9m, "jogada"), new(7, 2.9m, 3.4m, "incrível!"), new(8, 4.1m, 4.5m, "speede"), new(9, 4.5m, 4.9m, "chegou")]);
    private static readonly SequenceBrollCredit Credit = new("Sintético", "Teste", "CC0", "Autorizado", new DateOnly(2026, 12, 1), null, null, null, []);
    private static readonly SequenceBrollAsset Still = new("asset-foto", new(new string('d', 64), "png", 10, 1600, 900, null), Credit);
    private static readonly SequenceBrollAsset Film = new("asset-video", new(new string('e', 64), "mp4", 10, 1280, 720, 5), Credit);
    private static readonly SequenceGraphicsOverlay Overlay = new(Id(7, 1), new string('f', 64), 5);

    internal static IReadOnlyList<string> Names => Builders.Keys.ToArray();
    internal static RecordCase Build(string name) => (Builders.GetValueOrDefault(name) ?? FadeBuilders.GetValueOrDefault(name) ?? PictureBuilders.GetValueOrDefault(name) ?? ColorBuilders.GetValueOrDefault(name) ?? HorizontalBuilders[name])();

    private static readonly Dictionary<string, Func<RecordCase>> Builders = new()
    {
        ["v1-original"] = Original, ["v1-cortes"] = SavedCuts, ["v2-montagem"] = Assembled, ["v3-imagem"] = Images,
        ["v3-transicoes"] = Transitions, ["v3-zoom"] = Zooms, ["v3-seguir-a-pessoa"] = Follow, ["v3-textos"] = Texts,
        ["v3-som"] = Sound, ["v4-broll"] = Broll, ["v5-graficos"] = Graphics, ["v5-graficos-sobre-v1"] = GraphicsOverOriginal,
        ["montagem"] = Montage, [RenderName] = Rendered
    };

    private static RecordCase Original() => new("v1-original", SequenceProjection.Build(Id(5, 1), "Original", Plain,
        [new(Id(1, 0), null, null, Plain.FileName, 0, 12, new(Transcript.RevisionId, Transcript.ContentHash, null, null, null), [])]),
        NoEdits, [Export, new("trecho", "segment", 100, 160), new("som", "audio", 45, 75), new("conferencia", "qc", 0, 60)]);

    // The look of a saved cut without any finishing: layout, volume and fades in seconds, and each caption style.
    private static RecordCase SavedCuts()
    {
        var edits = Cuts([
            new("Karaokê", 0, .5),
            new("Mínimo recortado", 1, 1.517, new(1.25, -.4, .3, .1, .05, .6, .8), Style: CaptionStyles.Minimal),
            new("TikTok baixo", 2, 2.5, Audio: new(.5, .2, .1337), Style: CaptionStyles.Tiktok),
            new("Gaming alto", 3, 3.5, new(Scale: .7), new(1.8, 0, .25), CaptionStyles.Gaming),
            new("MrBeast", 4, 4.5, Audio: new(1, .1), Style: CaptionStyles.MrBeast),
            new("Limpo", 5, 5.5, Audio: new(0), Style: CaptionStyles.Clean),
            new("Próprio em cima", 6, 6.5, Style: CaptionStyles.Custom, Options: new("Georgia", "#12AB34", "#FFD400", 90, "top")),
            new("Próprio no meio", 7, 7.5, Style: CaptionStyles.Custom, Options: new(Position: "center")),
            new("Tela cheia", 8, 8.5, new(1.1, .2, 0, .25, 0, .5), Look: new(ClipAppearance.FullScreen)),
            new("Sem legenda", 9, 9.5, Captions: false)]);
        var document = Historical(Live, edits, 1);
        return new("v1-cortes", document, edits.Documents,
        [
            Export, new("trecho-no-fade", "segment", 33, 50), new("som", "audio"), new("som-em-janela", "audio", 34, 43),
            new("quadro", "frame", 38), new("prancha", "board", 0, 120, Board: 3), new("leitura", RecordWindow.Measuring, 0, 60)
        ]);
    }

    // Tracks, gaps, splits, trims, fades in frames and captions, with no finishing at all.
    private static RecordCase Assembled()
    {
        var edits = Cuts([new("Um", 0, 1.5, new(1.1, 0, .1)), new("Dois", 2, 3.5, Audio: new(.7, .4, .3)), new("Três", 4, 5, Look: new(ClipAppearance.FullScreen))]);
        var (one, two, three) = (Id(1, 0), Id(1, 1), Id(1, 2));
        var document = Assemble(Historical(Live, edits, 2), edits, "Montagem",
            new AddTrack("camera-2", "video", "Câmera 2"), new AddTrack("ambiente", "audio", "Ambiente"),
            new SplitSegment(one, Id(1, 10), 20), new TrimSegment(two, null, null, new(Transcript.RevisionId, Transcript.ContentHash, 5, 6), "keep"),
            new MoveSegment(three, 100), new RouteSegment(three, "video", "camera-2"), new RouteSegment(three, "audio", "ambiente"), new MoveSegment(three, 60),
            new InsertSegment(Id(1, 11), null, 95, "gap"), new TrimSegment(Id(1, 11), 100, 117, null, "close"), new RouteSegment(Id(1, 11), "audio", null),
            new SetFade(one, "video", 3, 5), new SetFade(Id(1, 10), "audio", 4, 4), new SetFade(three, "video", 0, 9),
            new PutCaption(two, "nova", 2, 14, "Legenda nova\nem duas linhas"), new DeleteCaption(two, "cue-1"), new SetCaptions(three, false));
        return new("v2-montagem", document, edits.Documents,
        [
            Export, new("trecho-na-divisao", "segment", 15, 28), new("som-em-janela", "audio", 58, 88), new("faixa-de-som", "audio", 50, 90, "ambiente"),
            new("camera-isolada", "segment", 55, 85, "camera-2"), new("conferencia", "qc", 80, 112)
        ]);
    }

    private static RecordCase Images()
    {
        var edits = Cuts([new("Cor", 0, 1), new("Movimento com curvas", 1, 2), new("Recorte e desfoque", 2, 3), new("Janela sobre a imagem", 3, 4),
            new("Tela cheia", 4, 5), new("Opacidade e fade", 5, 6)], captions: false);
        var ids = Enumerable.Range(0, 6).Select(index => Id(1, index)).ToArray();
        var document = Assemble(Historical(Plain, edits, 3), edits, "Imagem",
            new SetVideoFinish(ids[0], new(Keys: Keys(("brightness", [new(0, -.1), new(12, .2, "ease-in"), new(29, 0)]), ("contrast", [new(0, 1.2)]),
                ("saturation", [new(5, 0, "ease-out"), new(20, 1.6)])))),
            new SetVideoFinish(ids[1], new(Background: "black", Keys: Keys(("x", [new(0, -200, "hold"), new(6, 0), new(12, 180.5, "ease-in"), new(29, 0)]),
                ("y", [new(0, 40, "ease-in-out"), new(20, -300)]), ("scaleX", [new(0, .8, "ease-out"), new(15, 1.3)]), ("scaleY", [new(0, .9)]),
                ("anchorX", [new(0, .25)]), ("anchorY", [new(0, .75), new(10, .5)]), ("rotation", [new(0, -3), new(29, 12.25)])))),
            new SetVideoFinish(ids[2], new("fill", "blur", new(.1, .05, .2, 0), 3.5)),
            new AddTrack("janela", "video", "Janela"), new RouteSegment(ids[3], "video", "janela"), new RouteSegment(ids[3], "audio", null),
            new SetVideoFinish(ids[3], SequenceFinishing.VideoPresets["picture-in-picture"]), new MoveSegment(ids[3], 65),
            new SetVideoFinish(ids[4], SequenceFinishing.VideoPresets["full-screen"]),
            new SetVideoFinish(ids[5], new("fit", "black", new(Top: .1), Keys: Keys(("opacity", [new(0, 1), new(10, .4, "ease-in-out"), new(25, .9)])))),
            new SetFade(ids[5], "video", 6, 4),
            // The curves keep their clock after a cut in the middle of them.
            new SplitSegment(ids[1], Id(1, 20), 41), new TrimSegment(ids[0], 4, 26, null, "keep"));
        return new("v3-imagem", document, edits.Documents,
            [Export, new("trecho-com-janela", "segment", 60, 100), new("quadro-em-movimento", "frame", 45), new("conferencia", "qc", 20, 50)]);
    }

    private static RecordCase Transitions()
    {
        var edits = Cuts(Enumerable.Range(0, 7).Select(index => new Cut(index == 0 ? "Entrada" :
            index == 6 ? "Sem anterior" : $"Passagem {SequenceFinishing.Transitions[index - 1]}", index, index + .5)).ToArray(), captions: false);
        var operations = SequenceFinishing.Transitions.Select((kind, index) => (AssemblyOperation)new SetVideoFinish(Id(1, index + 1),
            new(Background: index % 2 == 0 ? "blur" : "black", Transition: new(kind, 6 + index, SequenceFinishing.Curves[index])))).ToList();
        operations.Add(new MoveSegment(Id(1, 6), 95));
        operations.Add(new SetVideoFinish(Id(1, 6), new("fill", "transparent", Transition: new("dissolve", 5))));
        operations.Add(new SetFade(Id(1, 2), "video", 0, 5));
        return new("v3-transicoes", Assemble(Historical(Plain, edits, 4), edits, "Transições", [.. operations]), edits.Documents,
        [
            Export, new("no-meio-da-passagem", "segment", 32, 48), new("quadro-da-passagem", "frame", 63),
            new("trecho-isolado", "segment", 45, 60, "video", $"{Id(1, 3):N}:video")
        ]);
    }

    private static RecordCase Zooms()
    {
        var edits = Cuts([new("Aproximar", 0, 1.2, new(1.2, .1, -.2, .05, 0, .8)), new("Afastar", 2, 3.2, Look: new(ClipAppearance.FullScreen)),
            new("Soco", 4, 5.2), new("Progressivo", 6, 7.2)]);
        var region = new ZoomRegion(.6, .4, .3, .3);
        var document = Assemble(Historical(Plain, edits, 5), edits, "Zoom",
            new ZoomSegment(Id(1, 0), "in", null, new(Transcript.RevisionId, Transcript.ContentHash, 1), region, 1.4, 6, 30),
            new ZoomSegment(Id(1, 1), "out", 45, null, region, .8, 5, null),
            new ZoomSegment(Id(1, 2), "punch-in", 80, null, region with { Y = .2 }, 1.5, 0, 95),
            new ZoomSegment(Id(1, 3), "progressive", 110, null, region, 1.2, 18, null),
            new SplitSegment(Id(1, 3), Id(1, 20), 120));
        return new("v3-zoom", document, edits.Documents, [Export, new("trecho-na-rampa", "segment", 10, 24)]);
    }

    private static RecordCase Follow()
    {
        var edits = Cuts([new("Pessoa andando", 0, 3), new("Pessoa parada", 4, 5), new("Janela com curvas", 6, 7), new("Metade da tela", 8, 9)], captions: false);
        // Someone who crosses the picture, is lost for a moment and stops.
        var walk = Enumerable.Range(0, 12).Select(index => index is 5 or 6 ? new ReframeSample(index * 8, null, null, "no-face") :
            new ReframeSample(index * 8, new(.1 + Math.Min(index, 9) * .07, .2 + index * .005, .12, .4), .9, null)).ToArray();
        var path = SequenceReframing.Follow(Id(1, 0), null, new(), walk, 0, 90, 1920, 1080)!.Value;
        var still = SequenceReframing.Suggest(Id(1, 1), null, new(), [new(93, new(.7, .3, .06, .12), .95, null), new(110, new(.72, .31, .06, .12), .95, null)], 1920, 1080, false);
        var document = Assemble(Historical(Plain, edits, 6), edits, "Seguir a pessoa", path.Operation, still.Operation!,
            new SetVideoFinish(Id(1, 2), new("fill", "black", Framing: new([new(0, .1, .5, "ease-in"), new(8, .4, .6, "hold"), new(14, .5, .5, "ease-in-out"), new(29, .9, .3)], .6))),
            new SetVideoFinish(Id(1, 3), new(Background: "black", Framing: new([new(0, .3, .5)], .8, 1.125), Keys: Keys(("y", [new(0, -480)])))),
            new SplitSegment(Id(1, 0), Id(1, 20), 37));
        return new("v3-seguir-a-pessoa", document, edits.Documents,
        [
            Export, new("trecho-seguindo", "segment", 30, 60), new("quadro", "frame", 50),
            new("origem-para-o-detector", RecordWindow.Source, 90, 120, "video", $"{Id(1, 1):N}:video")
        ]);
    }

    private static RecordCase Texts()
    {
        var edits = Cuts([new("Título parado", 0, .5), new("Título animado", 1, 1.5, Style: CaptionStyles.Gaming), new("Cor na palavra", 0, 1.9), new("Palavra com fundo na linha", 2, 3.4),
            new("Caixa cheia", 0, 1.9), new("Caixa vazada, palavra sozinha", 4.1, 4.9), new("Destaque no estilo do corte", 2, 3.4, Style: CaptionStyles.Clean)]);
        var ids = Enumerable.Range(0, 7).Select(index => Id(1, index)).ToArray();
        WordCaptions Spoken(int segment, int words, CaptionPosition? position = null, params CaptionWordText[] texts) =>
            new(ids[segment], Transcript.RevisionId, Transcript.ContentHash, words, Position: position, Texts: texts.Length == 0 ? null : texts);
        var document = Assemble(Historical(Plain, edits, 7), edits, "Textos",
            new SetTextFinish(ids[0], new("PRIMEIRO\nTÍTULO", CaptionStyle: new("serif", 72, false, "#FFE800", "left", 2.5, 0, X: 90, Y: 1300))),
            new LayoutCaption(ids[0], "cue-1", "Legenda\ndo corte", new(300, 900)),
            new SetTextFinish(ids[1], new("Anda", new("mono", 100, Align: "right", Tracking: 3, Box: true), Keys: Keys(("x", [new(0, 200, "ease-out"), new(10, 800)]), ("y", [new(0, 500)]),
                ("opacity", [new(0, 0), new(6, 1)])))),
            Spoken(2, 5), new SetTextFinish(ids[2], new(CaptionStyle: new(Size: 80), Highlight: new("#FFE800", 1.2))),
            Spoken(3, 3, new(540, 700)), new SetTextFinish(ids[3], new(CaptionStyle: new(Size: 64, Box: true, Align: "left", X: 80), Highlight: new("#FFE800", 1.3))),
            // Four pieces of text in the block, the two of «TERRA nova» included.
            Spoken(4, 4, null, new CaptionWordText(3, "TERRA nova"), new CaptionWordText(2, "")),
            new SetTextFinish(ids[4], new(CaptionStyle: new(Size: 92, Outline: 4, Shadow: 0, Weight: SequenceFinishing.HeavyWeight, Align: "right", X: 1000),
                Highlight: new("#101010", 1.15, new("#FFD400", 14, 16, 4, 6, .12)))),
            Spoken(5, 1), new SetTextFinish(ids[5], new(CaptionStyle: new(Size: 110), Highlight: new("#FFFFFF", 1.25, new("#69FF47", 20, 18, 8, 5, .1, 6, .6)))),
            Spoken(6, 4), new SetTextFinish(ids[6], new(Highlight: new("#FF4FA3", 1.1))),
            new PutTitle(Id(6, 1), "GANCHO {\\b1}\nduas cores", 5, 60, new(Size: 90, X: 540, Y: 300, Tracking: -1), ["#FFFFFF", "#FFD400"], 4, 6),
            new PutTitle(Id(6, 2), "Aviso", 70, 90, new("Fonte inexistente", 40, Align: "left", X: 60, Y: 1800)));
        return new("v3-textos", document, edits.Documents,
        [
            Export, new("trecho-na-palavra", "segment", 95, 125), new("quadro-da-caixa", "frame", 140), new("leitura", RecordWindow.Measuring),
            new("so-titulos", "segment", 0, 40, SequenceTitles.TrackId)
        ]);
    }

    private static RecordCase Sound()
    {
        var edits = Cuts([new("Fala com fades", 0, 1.5, Audio: new(.8, .3, .2)), new("Fala com ganho em curva", 2, 3.5, Audio: new(1.4)), new("Outra pessoa", 5, 6.5, Audio: new(1, 0, .5)),
            new("Ambiente", 8, 11), new("Faixa muda", 6, 7)], captions: false);
        var ids = Enumerable.Range(0, 5).Select(index => Id(1, index)).ToArray();
        var document = Assemble(Historical(Live, edits, 8), edits, "Som",
            new AddTrack("ambiente", "audio", "Ambiente"), new AddTrack("muda", "audio", "Muda"), new AddTrack("fundo", "video", "Fundo"), new AddTrack("fundo-2", "video", "Fundo 2"),
            new RouteSegment(ids[3], "audio", "ambiente"), new RouteSegment(ids[3], "video", "fundo"), new MoveSegment(ids[3], 20),
            new RouteSegment(ids[4], "audio", "muda"), new RouteSegment(ids[4], "video", "fundo-2"), new MoveSegment(ids[4], 40),
            new SetAudioFinish(ids[1], new(Keys(("gain", [new(0, -12, "ease-in"), new(15, 3, "hold"), new(30, -3, "ease-in-out"), new(44, 0)]),
                ("pan", [new(0, -.8), new(20, .6, "ease-out"), new(40, 0)])))),
            new SetAudioFinish(ids[3], new(Keys(("gain", [new(0, -20)])))),
            new SetTrackMix("audio", new(-1.5, .1)), new SetTrackMix("ambiente", new(-6.25, -.4)), new SetTrackMix("muda", new(3, 0, true)),
            new SetFade(ids[3], "audio", 10, 12), new SetFade(ids[1], "audio", 5, 7),
            // The curve goes on in the second half.
            new SplitSegment(ids[1], Id(1, 20), 62));
        return new("v3-som", document, edits.Documents,
        [
            Export, new("trecho", "segment", 40, 70), new("som-inteiro", "audio"), new("som-em-janela", "audio", 50, 66),
            new("som-no-fade-de-entrada", "audio", 3, 8), new("faixa-isolada", "audio", 25, 60, "ambiente"),
            new("item-isolado", "audio", 50, 80, "audio", $"{Id(1, 20):N}:audio"), new("reducao-de-ruido", SequenceReviewRequest.AudioRecoveryMode, 50, 66),
            new("conferencia", "qc", 40, 70)
        ]);
    }

    private static RecordCase Broll()
    {
        var edits = Cuts([new("Fala", 0, 2, Audio: new(.9, .2, .2)), new("Depois", 3, 4)]);
        var document = Assemble(Historical(Plain, edits, 9), edits, "B-roll",
            new SetVideoFinish(Id(1, 0), new("fill", "black")), new PutBroll(Id(6, 1), Film.Id, 10, 40, true), new PutBroll(Id(6, 2), Still.Id, 40, 75, true),
            new PutTitle(Id(6, 3), "Por cima", 15, 50, new(Y: 300)));
        return new("v4-broll", document, edits.Documents, [Export, new("trecho-dentro-do-broll", "segment", 25, 55), new("som", "audio", 20, 50)]);
    }

    private static RecordCase Graphics()
    {
        var basis = Broll();
        var document = Assemble(basis.Document, null, "Gráficos", new PutGraphics(Id(6, 4), Id(7, 2), Id(7, 3), 100, 160, 20, .8),
            new PutGraphics(Id(6, 5), Id(7, 2), Id(7, 3), 0, 9, 80));
        return new("v5-graficos", document, basis.Edits, [Export, new("trecho-dentro-do-grafico", "segment", 50, 85), new("som", "audio", 20, 50)]);
    }

    private static RecordCase GraphicsOverOriginal()
    {
        var edits = Cuts([new("Corte com fades", 0, 1, new(1.3, .1, .1), new(.6, .15, .25))]);
        // A batch with only visual layers does not turn a v1 into an assembly.
        var document = SequenceGraphics.Project(SequenceBroll.Project(Historical(Live, edits, 10), "Camadas", [new(Id(6, 1), 5, 15, Still)]), "Camadas",
            [new(Id(6, 2), Id(7, 2), Id(7, 3), new string('9', 64), 0, 10, 12, 22, Overlay)]);
        return new("v5-graficos-sobre-v1", document, edits.Documents, [Export]);
    }

    /// <summary>The clip of a single request: every layout, captions by word, titles, sound and loudness.</summary>
    private static RecordCase Montage()
    {
        using var json = JsonDocument.Parse("""
            {"contract":"clipforge.clip-montage","version":1,"requestId":"<pedido>","expectedCurrentRevisionId":null,"name":"Clipe",
             "transcript":{"revisionId":"<transcricao>","contentHash":"<hash>"},
             "segments":[
               {"label":"Fala inteira","words":{"start":0,"end":4,"tailSeconds":0.1},"layout":{"kind":"fit","background":"black"},"volume":{"gainDb":2,"fadeInFrames":3,"fadeOutFrames":6}},
               {"label":"Tela cheia seguindo","startSeconds":2,"endSeconds":3.5,"layout":{"kind":"full-screen","view":{"size":0.8,"points":[{"seconds":2,"x":0.3,"y":0.5},{"seconds":3,"x":0.7,"y":0.5,"curve":"ease-out"},{"seconds":3.5,"x":0.5,"y":0.4}]}}},
               {"label":"Tela dividida","startSeconds":4,"endSeconds":5,"layout":{"kind":"split","dividerY":960,"gap":16,"top":{"points":[{"x":0.2,"y":0.5}],"size":0.5},"bottom":{"points":[{"seconds":4,"x":0.7,"y":0.5},{"seconds":5,"x":0.8,"y":0.6}],"size":0.6}},"captions":{"maxWords":1,"position":{"x":540,"y":960}}},
               {"label":"Câmera e jogo","startSeconds":6,"endSeconds":6.8,"layout":{"kind":"camera-game","camera":{"x":0,"y":0.43,"width":0.2,"height":0.22},"faceX":0.1,"cameraHeight":860,"game":{"points":[{"x":0.6,"y":0.5}],"size":0.7}},"volume":{"muted":true}},
               {"label":"Sem layout","startSeconds":7,"endSeconds":7.5,"captions":{"enabled":false}}],
             "captions":{"maxWords":3,"style":{"size":90,"y":1450},"highlight":{"color":"#101010","scale":1.1,"box":{"color":"#FFD400","radius":14,"paddingX":16,"paddingY":4,"moveFrames":4,"overshoot":0.1}},"replace":[{"word":8,"text":"Speed"}]},
             "titles":[{"text":"OLHA\nISSO","startSeconds":0,"endSeconds":1.5,"style":{"size":110,"y":380},"lineColors":["#FFFFFF","#69FF47"],"fadeInFrames":3}],
             "volume":{"gainDb":-3,"loudness":{"targetLufs":-14,"toleranceLufs":1,"maxTruePeakDbtp":-1.5,"limiter":true}}}
            """.Replace("<pedido>", Id(4, 1).ToString(), StringComparison.Ordinal).Replace("<transcricao>", Transcript.RevisionId.ToString(), StringComparison.Ordinal)
            .Replace("<hash>", Transcript.ContentHash, StringComparison.Ordinal));
        var result = SequenceMontage.Compile(SequenceMontageContract.Parse(json.RootElement), new(Id(5, 11), Plain, 1920, 1080, Transcript));
        return new("montagem", result.Document, NoEdits,
        [
            Export, new("trecho-dividido", "segment", 110, 130), new("som", "audio"), new("som-em-janela", "audio", 50, 70), new("leitura", RecordWindow.Measuring)
        ]);
    }

    /// <summary>27 frames that go through every part at once; the only sequence FFmpeg really draws.</summary>
    private static RecordCase Rendered()
    {
        // The clocks FFmpeg gives the synthetic Matroska of SequenceRecordTests.
        var source = new SequenceSource(Id(9, 3), "fonte.mkv", new string('7', 64), 0, 5_000_000,
            [new(0, "video", new(1, 1_000), 0, null, null), new(1, "audio", new(1, 1_000), 0, null, 48_000)]);
        var edits = Cuts([new("Corte salvo", 0, .3, new(1.1, .05, 0, .1, 0, .8), new(.8, .1)), new("Dividida em cima", .3, .5),
            new("Dividida embaixo", .3, .5), new("Cor, zoom e passagem", 4.1, 4.5), new("Outra fala", 1, 1.4)], captions: false);
        var ids = Enumerable.Range(0, 5).Select(index => Id(1, index)).ToArray();
        var half = 1080d / 960;
        var document = Assemble(Historical(source, edits, 12), edits, "Render",
            new AddTrack("video-2", "video", "Vídeo 2"), new AddTrack("fala-2", "audio", "Fala 2"), new RouteSegment(ids[2], "video", "video-2"),
            new RouteSegment(ids[2], "audio", null), new RouteSegment(ids[4], "video", null), new RouteSegment(ids[4], "audio", "fala-2"),
            new MoveSegment(ids[2], 9), new MoveSegment(ids[3], 15), new MoveSegment(ids[4], 6),
            new SetVideoFinish(ids[1], new(Background: "black", Framing: new([new(0, .2, .5), new(5, .6, .5, "ease-out")], .7, half), Keys: Keys(("y", [new(0, -480)])))),
            new SetVideoFinish(ids[2], new(Background: "transparent", Framing: new([new(0, .8, .5)], .5, half), Keys: Keys(("y", [new(0, 480)])))),
            new SetVideoFinish(ids[3], new("fill", "black", Transition: new("dissolve", 4), Keys: Keys(("brightness", [new(0, .1)]), ("saturation", [new(0, .5), new(8, 1.5)])))),
            new ZoomSegment(ids[3], "in", 18, null, new(.5, .5, .3, .3), 1.2, 3, null),
            new SetCaptions(ids[3], true), new WordCaptions(ids[3], Transcript.RevisionId, Transcript.ContentHash, 2),
            new SetTextFinish(ids[3], new(CaptionStyle: new(Size: 110), Highlight: new("#101010", 1.15, new("#FFD400", 14, 16, 4, 3, .12)))),
            new PutTitle(Id(6, 1), "Título", 2, 12, new(Size: 120, Y: 400), FadeInFrames: 3),
            new PutBroll(Id(6, 2), Film.Id, 6, 9, true), new PutGraphics(Id(6, 3), Id(7, 2), Id(7, 3), 0, 6, 12, .8),
            new SetAudioFinish(ids[1], new(Keys(("gain", [new(0, -9, "ease-in"), new(5, 0)]), ("pan", [new(0, -1), new(5, 1)])))),
            new SetTrackMix("fala-2", new(-6, .3)), new SetFade(ids[4], "audio", 2, 4));
        // Moving a piece keeps the blank frames behind it; here they would only cost render time.
        document = document with { DurationFrames = 27, Assembly = document.Assembly! with { DurationFrames = 27 } };
        return new(RenderName, document, edits.Documents, [Export, new("som", "audio"), new("som-em-janela", "audio", 10, 14)]);
    }

    private sealed record Cut(string Title, double Start, double End, EditLayout? Layout = null, EditAudio? Audio = null,
        string Style = CaptionStyles.Karaoke, CaptionStyleOptions? Options = null, ClipAppearance? Look = null, bool Captions = true);

    private sealed record CutSet(IReadOnlyList<EditRevision> Rows, IReadOnlyList<Cut> Cuts)
    {
        internal IReadOnlyDictionary<Guid, EditDocument> Documents { get; } = Rows.ToDictionary(row => row.Id, EditRevisionService.Parse);
    }

    private static readonly IReadOnlyDictionary<Guid, EditDocument> NoEdits = new Dictionary<Guid, EditDocument>();

    private static CutSet Cuts(IReadOnlyList<Cut> cuts, bool captions = true) => new(cuts.Select((cut, index) => new EditRevision
    {
        Id = Id(2, index), ClipId = Id(3, index), RevisionNumber = 1,
        DocumentJson = SequenceReviewJson.Write(new EditDocument(1, cut.Start, cut.End, cut.Layout ?? new(), cut.Audio ?? new(),
            new(captions && cut.Captions, [new("cue-1", .05, .3, "Legenda do corte"), new("cue-2", .3, .45, @"Chaves {\b1} e barra \N")], cut.Style, cut.Options), cut.Look))
    }).ToArray(), cuts);

    // What SequenceService.SaveAsync builds from saved cuts.
    private static SequenceDocument Historical(SequenceSource source, CutSet cuts, int number) =>
        SequenceProjection.Build(Id(5, number), "Cortes", source, cuts.Rows.Select((row, index) =>
        {
            var edit = cuts.Documents[row.Id];
            var captions = edit.Captions.Enabled
                ? edit.Captions.Cues.Select(cue => new SequenceCaption(cue.Id, (decimal)cue.StartSeconds, (decimal)cue.EndSeconds, cue.Text)).ToArray() : [];
            return new SequenceSegmentInput(Id(1, index), row.Id, row.ClipId, cuts.Cuts[index].Title, (decimal)edit.StartSeconds, (decimal)edit.EndSeconds, null, captions);
        }).ToArray());

    // What SequenceService.CompileAsync does with a batch, without the database.
    private static SequenceDocument Assemble(SequenceDocument basis, CutSet? cuts, string name, params AssemblyOperation[] operations)
    {
        var rows = (cuts?.Rows ?? []).ToDictionary(row => row.Id);
        var insertions = new Dictionary<int, AssemblySegment>();
        var transcripts = new Dictionary<int, AssemblyTranscript>();
        var assets = new Dictionary<int, SequenceBrollAsset>();
        var graphics = new Dictionary<int, SequenceGraphicsSource>();
        for (var index = 0; index < operations.Length; index++)
        {
            transcripts[index] = Transcript;
            if (operations[index] is InsertSegment insert)
                insertions[index] = SequenceAssembler.FromCut(new(insert.NewSegmentId, null, null, basis.Source.FileName, 0,
                    basis.Source.DurationMicroseconds / 1_000_000m, null, []), insert.AtFrame, true, captionsEnabled: true);
            if (operations[index] is PutBroll broll) assets[index] = broll.AssetId == Film.Id ? Film : Still;
            if (operations[index] is PutGraphics put)
                graphics[index] = new(put.AnimationProjectId, put.AnimationRevisionId, new string('9', 64), 30, 300, put.FromFrame, put.ToFrame, Overlay,
                    basis.Format);
        }
        var framing = cuts?.Documents.ToDictionary(edit => edit.Key, edit => SequenceService.CutFraming(edit.Value.Layout, edit.Value.Appearance));
        return SequenceAssembler.Project(basis, name, SequenceAssembler.Apply(SequenceService.AssemblyBasis(basis, rows, true), operations, true,
            insertions, transcripts, default, framing, visualAssets: assets, graphicsSources: graphics));
    }

    private static Dictionary<string, FinishKey[]> Keys(params (string Name, FinishKey[] Points)[] keys) => keys.ToDictionary(key => key.Name, key => key.Points);

    /// <summary>Fixed IDs, by kind: 1 segment, 2 cut revision, 3 cut, 4 request, 5 sequence, 6 layer, 7 animation, 8 transcript, 9 project.</summary>
    private static Guid Id(int kind, int number) => new(kind, (short)number, 0x4000, 0x80, 0, 0, 0, 0, 0, 0, 1);
}
