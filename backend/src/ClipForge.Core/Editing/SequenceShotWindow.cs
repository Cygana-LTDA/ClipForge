namespace ClipForge.Core.Editing;

/// <summary>A face, in fractions of the picture from its top-left corner.</summary>
public sealed record ShotFace(double X, double Y, double Width, double Height)
{
    internal double Right => X + Width;
    internal double Bottom => Y + Height;
    internal double CentreX => X + Width / 2;
    internal double CentreY => Y + Height / 2;
}

/// <summary>What was seen in one frame of a shot, in seconds of the original.</summary>
public sealed record ShotLook(double Seconds, IReadOnlyList<ShotFace> Faces);

/// <param name="Points">In the format of <c>view.points</c> of <c>clipforge.clip-montage</c>. The last one holds, so that the window of the next shot comes in with the cut.</param>
/// <param name="Inside">For each look, how many of its faces are whole in the window.</param>
/// <param name="Seen">In how many looks there is a face.</param>
/// <param name="Followed">In how many looks the person the window follows was seen, and in how many of them (<paramref name="Kept"/>) they are whole in it.</param>
public sealed record ShotProposal(IReadOnlyList<MontagePoint> Points, IReadOnlyList<int> Inside, int Seen, int Followed, int Kept);

/// <summary>A window for one shot of a recording that nobody framed yet (docs/index.html#mapa-planos). It is only a proposal.</summary>
public static class SequenceShotWindow
{
    /// <summary>How far the centre of a person goes between two looks, in heights of their face. Who was not seen for a while may be farther, up to three times.</summary>
    private const double Reach = 2.5;
    /// <summary>A face this much smaller than the one the window follows is in the background, and does not pull the window.</summary>
    private const double Peer = .5;
    /// <summary>What is left between a face and the edge of the window, in widths of the face, when there is room.</summary>
    private const double Air = .15;
    /// <summary>The network draws the same still face a little differently in each frame.</summary>
    private const double Slack = .03;

    private sealed record Seen(int Look, ShotFace Face);

    public static ShotProposal Propose(double start, IReadOnlyList<ShotLook> looks, int width, int height, double aspect)
    {
        var people = People(looks);
        // Who the shot is about: the largest face for the longest time.
        var main = people.MaxBy(Weight);
        if (main is null) return Report([new((decimal)start, .5, .5, "hold")], null);
        var window = SequenceFraming.Window(new([new(0, .5, .5)], 1, aspect), 0, width, height);
        var (wide, tall) = (window.Width / width, window.Height / height);

        // The others come along when they stay for most of the shot and everybody fits together from the first to the last look.
        var group = new List<List<Seen>> { main };
        foreach (var other in people.Where(one => one != main).OrderByDescending(Weight))
            if (other.Count * 2 >= main.Count && other.Average(item => item.Face.Height) >= Peer * main.Average(item => item.Face.Height) && Boxes([.. group, other]).All(Fits)) group.Add(other);
        var boxes = Boxes(group);

        var still = (X: Rest(box => box.X, box => box.Right, box => Air * box.Width, wide, .5), Y: Rest(box => box.Y, box => box.Bottom, box => Air * box.Height, tall, Head));
        if (still is { X: { } x, Y: { } y }) return Report([new((decimal)start, Round(x), Round(y), "hold")], main);

        // Somebody moves more than the window holds: it goes along, over the looks where they were seen.
        var frames = boxes.Select(box => (long)Math.Round((looks[box.Look].Seconds - start) * 30)).ToArray();
        var (across, down) = (boxes.Select(box => Inside(box.Face.CentreX, wide)).ToArray(), boxes.Select(box => Inside(box.Face.CentreY + (.5 - Head) * tall, tall)).ToArray());
        (across, down) = (Smooth(across), Smooth(down));
        // The fewest points that keep the person whole: the room around the face is what lets the window ignore a small step.
        var room = Math.Max(0, Math.Min(wide - boxes.Max(box => box.Face.Width) * (1 + 2 * Air), tall - boxes.Max(box => box.Face.Height))) / 2 / wide;
        for (var detail = Math.Max(SequenceFollow.Tolerance, .5 * room); ; detail *= .7)
        {
            var path = SequenceFollow.Simplify(frames, across, down, wide, tall, detail, mayRest: false);
            var found = Report(path.Select((point, index) => new MontagePoint(index == 0 ? (decimal)start : (decimal)looks[boxes[Array.IndexOf(frames, point.Frame)].Look].Seconds,
                point.X, point.Y, index == path.Length - 1 ? "hold" : "linear")).ToArray(), main);
            if (found.Kept == found.Followed || detail < SequenceFollow.Tolerance) return found;
        }

        bool Fits(Seen box) => box.Face.Width * (1 + Air) <= wide && box.Face.Height * (1 + Air) <= tall;

        // The centre of one window that holds every box, as near as possible to the place of the middle one, or null.
        double? Rest(Func<ShotFace, double> from, Func<ShotFace, double> to, Func<ShotFace, double> air, double size, double place)
        {
            if (size > 1 - 1e-9) return .5;
            var low = boxes.Max(box => Math.Min(1, to(box.Face) + air(box.Face)) - size / 2);
            var high = boxes.Min(box => Math.Max(0, from(box.Face) - air(box.Face)) + size / 2);
            var middles = boxes.Select(box => (from(box.Face) + to(box.Face)) / 2).Order().ToArray();
            return low > high ? null : Inside(Math.Clamp(middles[middles.Length / 2] + (.5 - place) * size, low, high), size);
        }

        ShotProposal Report(MontagePoint[] points, List<Seen>? followed)
        {
            // Counted on the window that will be drawn, and not on the one that was wished for.
            var framing = new SourceFraming(points.Select(point => new FramingPoint((long)Math.Round(((double)point.Seconds! - start) * 30), point.X!.Value, point.Y!.Value, point.Curve!)).ToArray(), 1, aspect);
            bool Whole(int look, ShotFace face)
            {
                var at = SequenceFraming.Window(framing, (looks[look].Seconds - start) * 30, width, height);
                var (spareX, spareY) = (Slack * face.Width * width, Slack * face.Height * height);
                return face.X * width >= at.Left - spareX && face.Right * width <= at.Left + at.Width + spareX &&
                    face.Y * height >= at.Top - spareY && face.Bottom * height <= at.Top + at.Height + spareY;
            }
            return new(points, looks.Select((look, index) => look.Faces.Count(face => Whole(index, face))).ToArray(), looks.Count(look => look.Faces.Count != 0),
                followed?.Count ?? 0, followed?.Count(item => Whole(item.Look, item.Face)) ?? 0);
        }
    }

    /// <summary>Where the middle of a face goes in a window with room above and below it.</summary>
    private const double Head = .42;

    private static double Weight(List<Seen> person) => person.Sum(item => item.Face.Width * item.Face.Height);
    private static double Round(double value) => Math.Round(value, 4);
    private static double Inside(double centre, double size) => Math.Clamp(centre, size / 2, Math.Max(size / 2, 1 - size / 2));

    /// <summary>A hand-held camera shakes, and the window does not have to shake with it.</summary>
    private static double[] Smooth(double[] path) => path.Select((_, index) => path[Math.Max(0, index - 1)..Math.Min(path.Length, index + 2)].Average()).ToArray();

    /// <summary>One box around the group in each look where somebody of it was seen.</summary>
    private static Seen[] Boxes(List<List<Seen>> group) => group.SelectMany(person => person).GroupBy(item => item.Look).OrderBy(look => look.Key).Select(look =>
    {
        var (left, top) = (look.Min(item => item.Face.X), look.Min(item => item.Face.Y));
        return new Seen(look.Key, new(left, top, look.Max(item => item.Face.Right) - left, look.Max(item => item.Face.Bottom) - top));
    }).ToArray();

    /// <summary>The same person from one look to the next is the nearest face. Someone who comes back after turning away is still the same when they are near.</summary>
    private static List<List<Seen>> People(IReadOnlyList<ShotLook> looks)
    {
        var people = new List<List<Seen>>();
        for (var index = 0; index < looks.Count; index++)
        {
            var free = looks[index].Faces.ToList();
            var pairs = people.SelectMany(person => free.Select(face => (Person: person, Face: face, Away: Distance(person[^1].Face, face))))
                .Where(pair => pair.Away <= Reach * Math.Min(3, index - pair.Person[^1].Look))
                // Who was there a moment ago comes first: someone who left must not take the face that walked into their place.
                .OrderBy(pair => index - pair.Person[^1].Look).ThenBy(pair => pair.Away).ToArray();
            foreach (var (person, face, _) in pairs)
                if (person[^1].Look != index && free.Remove(face)) person.Add(new(index, face));
            people.AddRange(free.Select(face => new List<Seen> { new(index, face) }));
        }
        return people;

        // In heights of the larger face, which also tells a close face from one in the background.
        static double Distance(ShotFace one, ShotFace other) =>
            Math.Max(one.Height, other.Height) is var tall && Math.Min(one.Height, other.Height) < tall / 2 ? double.PositiveInfinity
                : Math.Sqrt(Math.Pow((one.CentreX - other.CentreX) / one.Width * one.Height, 2) + Math.Pow(one.CentreY - other.CentreY, 2)) / tall;
    }
}
