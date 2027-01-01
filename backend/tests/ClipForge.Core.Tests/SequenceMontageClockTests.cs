using System.Text.Json;
using ClipForge.Core.Editing;

namespace ClipForge.Core.Tests;

/// <summary>Sound, picture, window and words of a montage obey one rule of time (docs/index.html#montagem-clipe). The picture here is what FFmpeg does with
/// <c>fps=30:round=up</c> (SequenceRenderPlan.Sampled): an API test checks the same thing in a real file.</summary>
public sealed class SequenceMontageClockTests
{
    private const long Cut = -1;
    /// <param name="Frame">Ticks of one frame.</param>
    /// <param name="Milliseconds">Its frames can be told from the instant in milliseconds, which is how people write it.</param>
    private sealed record Recording(long Ticks, long Frame, bool Milliseconds)
    {
        public decimal At(long frame, bool rounded = false) => rounded ? decimal.Round((decimal)(frame * Frame) / Ticks, 3) : (decimal)(frame * Frame) / Ticks;
    }
    private sealed record Piece(decimal Start, decimal End, long SeamFrame = Cut, (decimal Seconds, long Frame)? Window = null, (int From, int To)? Words = null);
    private sealed record Clip(decimal[][] Segments, decimal[][] Words, int CaptionWords);

    private static readonly Recording[] Recordings = [new(24_000, 1001, false), new(90_000, 3600, true), new(30_000, 1001, false), new(90_000, 3000, true), new(90_000, 1500, true)];

    [Fact]
    public void SoundPictureWindowAndWordsObeyOneClock()
    {
        var json = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Fixtures", "clip-seams.json"));
        foreach (var clip in JsonDocument.Parse(json).RootElement.GetProperty("clips").Deserialize<Clip[]>(new JsonSerializerOptions(JsonSerializerDefaults.Web))!)
            Assert.Equal(clip.CaptionWords, Check("real", Recordings[0], [.. clip.Segments.Select(piece => new Piece(piece[0], piece[1]))], clip.Words, 3));

        var random = new Random(20270101);
        foreach (var recording in Recordings)
            for (var round = 0; round < 40; round++)
            {
                var words = Speech(random);
                Check($"{recording.Ticks}/{recording.Frame}, {round}", recording, round % 4 == 0 ? ByWords(random, words) : BySeconds(random, recording), words, 1 + round % 3);
            }
    }

    private static decimal[][] Speech(Random random)
    {
        var words = new List<decimal[]>();
        for (var at = random.Next(50) / 100m; at < 24;)
        {
            var end = at + (random.Next(6) switch { 0 => 0, 1 => .02m, _ => random.Next(8, 60) / 100m });
            words.Add([at, end]);
            at = end + (random.Next(8) switch { 0 => .9m, 1 => .04m, _ => 0 });
        }
        return [.. words];
    }

    private static Piece[] BySeconds(Random random, Recording recording)
    {
        var pieces = new List<Piece>();
        for (var start = random.Next(2000) / 1000m; pieces.Count < 9;)
        {
            var rounded = recording.Milliseconds && random.Next(2) == 0;
            // Half of the seams are on a cut of the camera, where a wrong rounding shows a frame of the other picture.
            var frame = random.Next(2) == 0 ? (long)((start + random.Next(400, 2200) / 1000m) / recording.At(1)) + 1 : Cut;
            var end = frame == Cut ? start + random.Next(400, 2200) / 1000m : recording.At(frame, rounded);
            var inside = (long)((start + .1m + (end - start - .15m) * (decimal)random.NextDouble()) / recording.At(1)) + 1;
            pieces.Add(new(start, end, frame, (recording.At(inside, rounded), inside)));
            start = random.Next(4) == 0 ? Math.Ceiling(end * 1000) / 1000 + .5m : end;
        }
        return [.. pieces];
    }

    private static Piece[] ByWords(Random random, decimal[][] words)
    {
        var pieces = new List<Piece>();
        for (var from = 0; from < words.Length && pieces.Count < 12;)
        {
            var to = Math.Min(words.Length - 1, from + random.Next(1, 5));
            // With a frame for each word and one for the seam: more blocks than frames cannot all be shown.
            if ((words[to][1] - words[from][0]) * 30 > to - from + 2) pieces.Add(new(words[from][0], words[to][1], Words: (from, to)));
            from = to + 1;
        }
        return [.. pieces];
    }

    /// <summary>How many words the captions have.</summary>
    private static int Check(string name, Recording recording, Piece[] pieces, decimal[][] words, int maxWords)
    {
        var last = (long)(pieces[^1].End + 5);
        var source = new SequenceSource(Guid.NewGuid(), "gravacao.mp4", new string('a', 64), 0, last * 1_000_000,
            [new(0, "video", new(1, (int)recording.Ticks), 0, last * recording.Ticks, null), new(1, "audio", new(1, 48_000), 0, last * 48_000, 48_000)]);
        var transcript = new AssemblyTranscript(Guid.NewGuid(), new string('b', 64), [.. words.Select((word, index) => new AssemblyWord(index, word[0], word[1], $"p{index}"))]);
        var still = new MontagePoint(null, .5, .5, null);
        var montage = new ClipMontage(SequenceMontage.Contract, 1, Guid.NewGuid(), null, "Clipe", null, new(transcript.RevisionId, transcript.ContentHash),
            [.. pieces.Select((piece, index) =>
            {
                // The point on the edge that was asked is accepted, and the one on the camera cut is what has to match the picture.
                MontageView view = piece.Window is { } cut ? new([still with { Seconds = piece.Start, Curve = "hold" }, still with { Seconds = cut.Seconds, X = .4 }], .5) : new([still], .5);
                var layout = new MontageLayout(index % 2 == 0 ? "split" : "full-screen", null, index % 2 == 0 ? null : view, index % 2 == 0 ? view : null,
                    index % 2 == 0 ? view : null, index % 2 == 0 ? 960 : null, null, null, null, null, null, null);
                return new MontageSegment(null, piece.Words is null ? piece.Start : null, piece.Words is null ? piece.End : null,
                    piece.Words is { } range ? new(range.From, range.To, null, null) : null, layout, null, null);
            })], new(maxWords, null, null, null), null, null);
        var result = SequenceMontage.Compile(montage, new(Guid.NewGuid(), source, 1920, 1080, transcript));
        var document = result.Document;
        var entries = document.Assembly!.Segments.ToDictionary(entry => entry.Input.Id);
        SequenceItem[] Of(string track) => [.. document.Tracks.Single(item => item.Id == track).Items];
        var (sound, pictures) = (Of("audio"), Of("video"));
        Assert.Equal(pieces.Length, sound.Length);

        for (var i = 0; i < pieces.Length; i++)
        {
            var where = $"{name}, trecho {i}";
            Assert.True(Math.Abs(sound[i].End - sound[i].Start - (sound[i].Source!.EndPts - sound[i].Source!.StartPts)) <= 1, where);
            foreach (var id in pieces[i].Window is null ? [] : result.Segments[i].SegmentIds)
            {
                // A cut so close to the end that its picture never comes in does not move the window either.
                var turns = entries[id].VideoFinish!.Settings.Framing!.Points is [_, var turn] ? turn.Frame : pictures[i].End - pictures[i].Start;
                Assert.True(ShownAt(pictures[i], pieces[i].Window!.Value.Frame) == turns, $"{where}: a janela muda no quadro {turns}");
            }
            if (i + 1 == pieces.Length || pieces[i].End != pieces[i + 1].Start) continue;
            Assert.True(sound[i].End == sound[i + 1].Start, $"{where}: silêncio de {sound[i + 1].Start - sound[i].End} amostras");
            Assert.True(sound[i].Source!.EndPts == sound[i + 1].Source!.StartPts, $"{where}: o som pula ou se repete");
            if (pieces[i].SeamFrame is var frame && frame == Cut) continue;
            Assert.True(ShownAt(pictures[i], frame) >= pictures[i].End - pictures[i].Start, $"{where}: a câmera nova aparece antes da emenda");
            Assert.True(ShownAt(pictures[i + 1], frame) <= 0, $"{where}: a câmera antiga aparece depois da emenda");
        }

        // The words of each side are those of the instants that were asked, and a word without duration at a seam is of the side that comes next.
        var expected = pieces.Index().SelectMany(item => transcript.Words.Where(word => word.StartSeconds >= item.Item.Start && word.EndSeconds <= item.Item.End &&
            !(item.Index + 1 < pieces.Length && pieces[item.Index + 1].Start == item.Item.End && word.StartSeconds == item.Item.End))).Select(word => word.Index).ToArray();
        OneBlockAtATime(document);
        // Asked again later, with another size, the words are still the same ones.
        var spoken = document.Assembly.Segments.Where(entry => entry.Input.Captions.Count != 0).ToArray();
        var again = SequenceAssembler.Apply(document.Assembly, [.. spoken.Select(entry => new WordCaptions(entry.Input.Id, transcript.RevisionId, transcript.ContentHash, 1))], true,
            new Dictionary<int, AssemblySegment>(), spoken.Index().ToDictionary(item => item.Index, _ => transcript));
        OneBlockAtATime(SequenceAssembler.Project(document, "Clipe", again));
        return expected.Length;

        void OneBlockAtATime(SequenceDocument shown)
        {
            var cues = shown.Assembly!.Segments.SelectMany(entry => entry.Input.Captions).ToArray();
            Assert.True(expected.SequenceEqual(cues.SelectMany(cue => cue.Words!).Select(word => word.Index)), $"{name}: as palavras da legenda mudaram");
            var items = shown.Tracks.Single(track => track.Kind == "captions").Items;
            Assert.True(cues.Length == items.Count, $"{name}: {cues.Length - items.Count} blocos não aparecem");
            foreach (var (one, next) in items.Zip(items.Skip(1))) Assert.True(one.End <= next.Start, $"{name}: dois blocos no quadro {next.Start}");
        }

        // The output frame, from the start of the segment, in which a frame of the recording comes in.
        long ShownAt(SequenceItem picture, long frame) => (long)Math.Ceiling((frame * recording.Frame - picture.Source!.StartPts) * 30m / recording.Ticks);
    }
}
