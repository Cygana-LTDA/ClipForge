using System.Globalization;
using static ClipForge.Core.Color.ProposalSolver;

namespace ClipForge.Core.Color;

/// <summary>What a pair of regions shows.</summary>
public enum MatchSubject
{
    /// <summary>The same wall, clothes, product or floor.</summary>
    SameThing,
    /// <summary>The skin of one person in both shots.</summary>
    SamePerson,
    /// <summary>The skin of two people. It is never compared: matching it would make one person lighter or darker to look like another.</summary>
    DifferentPeople
}

/// <summary>The same thing in the two shots, measured in each with the weights of its region.</summary>
/// <param name="Name">What the person calls it; used in the messages.</param>
public sealed record MatchRegion(string Name, ShotMeasure Reference, ShotMeasure Shot, MatchSubject Subject = MatchSubject.SameThing);

/// <param name="Before">Mean difference in OKLab times 100; about 2 is what an eye sees side by side.</param>
/// <param name="After">The same with the proposal, by the formulas of the layer.</param>
public sealed record MatchedRegion(string Name, double Before, double After);

/// <param name="Before">Mean of the regions, as in <see cref="MatchedRegion"/>.</param>
/// <param name="Comparable">False when the shots have nothing to compare; the proposal is then empty.</param>
public sealed record MatchProposal(GradeProposal Proposal, double Before, double After, IReadOnlyList<MatchedRegion> Regions, bool Comparable);

/// <summary>Color Match (docs/index.html#cor-automatico): the few controls of <c>adjust</c> that take one shot to the look of another, found on regions that show the same thing.</summary>
public static class ColorMatch
{
    /// <summary>Each region is compared in fifths, from its darkest part to its brightest: the mean gives light and white, and the distance between the fifths gives contrast.</summary>
    private const int Bands = 5;
    /// <summary>A difference past this counts less and less: a shadow or a reflection that is only in one of the shots does not lead.</summary>
    private const double Outlier = 8;
    /// <summary>Under this the shots already match, and a control that brings less than <see cref="LeastGain"/> is left out.</summary>
    private const double Matched = 1.2, LeastGain = .15;
    /// <summary>How much two sets of colours overlap, 0 to 1.</summary>
    private const double NothingInCommon = .45;
    /// <summary>How alike the framing of two shots is, -1 to 1: under the first the whole pictures show different things.</summary>
    private const double OtherFraming = .5, SameFraming = .9;
    private const double SameColour = .035;
    /// <summary>Only for a proposal that would spoil the ends of the picture: it is the one control that bends the middle and leaves black and white in place.</summary>
    private static readonly Knob Gamma = new("gamma", 1, .7, 1.4, .5, 2);
    /// <summary>A region that is still this different did not show the same thing.</summary>
    private const double NotTheSame = 7;

    private readonly record struct Band(double L, double A, double B, double Trust);
    private sealed record Pair(string Name, Band[] Reference, (Rgb Colour, double Share)[][] Shot, double[] Trust);

    /// <param name="reference">The whole shot whose look is wanted.</param>
    /// <param name="shot">The whole shot to be changed.</param>
    /// <param name="regions">Pairs that show the same thing. Without them the whole pictures are compared, which only works when they show about the same scene.</param>
    public static MatchProposal Propose(ShotMeasure reference, ShotMeasure shot, IReadOnlyList<MatchRegion>? regions = null)
    {
        reference.Check();
        shot.Check();
        var notes = new List<string>();
        var marked = regions ?? [];
        foreach (var region in marked)
        {
            region.Reference.Check();
            region.Shot.Check();
        }
        var used = marked.Where(region => region.Subject != MatchSubject.DifferentPeople).ToArray();
        if (used.Length < marked.Count)
            notes.Add("Pele de pessoas diferentes não entra na comparação: igualar uma à outra mudaria o tom de pele de alguém.");
        if (used.Any(region => region.Subject == MatchSubject.SamePerson))
            notes.Add("A comparação de pele supõe a mesma pessoa nas duas tomadas. Se forem pessoas diferentes, marque outra coisa que apareça nas duas.");
        if (marked.Count > 0 && used.Length == 0)
        {
            notes.Add("Marque algo que apareça nas duas tomadas, como parede, roupa ou produto.");
            return new(new([], notes), 0, 0, [], false);
        }

        var whole = used.Length == 0;
        if (whole) notes.Add("Sem regiões marcadas, a comparação usa a imagem inteira e a confiança é menor. Marque a mesma coisa nas duas tomadas para melhorar.");
        var pairs = whole ? [Compare("imagem inteira", reference, shot)] : used.Select(region => Compare(region.Name, region.Reference, region.Shot)).ToArray();
        GradePixel same = colour => colour;
        var before = pairs.Average(pair => Difference(pair, same));

        // Blood, make-up and the side of the face move the colour of skin more than a camera does. Alone, it may turn everything else green or pink (seen on a white
        // shirt), so it moves the white only a little.
        var onlySkin = !whole && used.All(region => region.Subject == MatchSubject.SamePerson);
        if (onlySkin) notes.Add("Só há pele marcada, então o branco muda pouco e a confiança é menor. Marque também algo branco, cinza ou uma parede que apareça nas duas tomadas.");
        var pull = whole || onlySkin ? 2.5 : .7;
        IReadOnlyList<Knob> knobs = [];
        double[] values = [];
        string? harm = null;
        var given = 0d;
        if (before >= Matched)
        {
            var free = Knobs(pairs, onlySkin);
            (knobs, values) = Fewest(free, null);
            var ends = new Ends(reference, shot);
            if (ends.Past(knobs, values) > 0)
            {
                // Contrast turns around the middle of the scale, so less of it makes black grey. Mid-tones bring the regions closer and leave black where it is.
                var (closest, broken) = (Total(knobs, values), ends.Harm(knobs, values));
                (knobs, values) = Fewest([.. free.Append(Contrast).Append(Gamma).Distinct()], ends);
                given = Total(knobs, values) - closest;
                if (given > LeastGain) harm = broken;
            }
        }

        var pixel = Through(knobs, values);
        var after = Total(knobs, values);
        var results = pairs.Select(pair => new MatchedRegion(pair.Name, Math.Round(Difference(pair, same), 2), Math.Round(Difference(pair, pixel), 2))).ToArray();
        var framing = whole ? Framing(reference, shot, pixel) : 1;
        if (whole && (framing < OtherFraming || Overlap(reference, shot, pixel) < NothingInCommon) || !whole && results.All(region => region.After > NotTheSame))
        {
            notes.Add(whole ? "As duas tomadas não mostram a mesma cena do mesmo jeito, então a imagem inteira não serve para comparar. Marque a mesma coisa nas duas, ou ajuste à mão."
                : "As regiões marcadas não parecem mostrar a mesma coisa. Marque outras, ou ajuste à mão.");
            return new(new([], notes), Math.Round(before, 2), Math.Round(before, 2), [.. results.Select(region => region with { After = region.Before })], false);
        }
        if (knobs.Count == 0) notes.Add(before < Matched ? "As tomadas já combinam. Nada a propor." : "Nenhum ajuste simples aproxima mais as tomadas. Nada a propor.");
        foreach (var region in results.Where(region => region.After > NotTheSame || region.After > region.Before + 1))
            notes.Add($"A região «{region.Name}» continua diferente. Confira se ela mostra a mesma coisa nas duas tomadas.");
        if (Math.Max(reference.Drift, shot.Drift) > .2) notes.Add("A luz muda bastante dentro de uma das tomadas. A proposta vale para a média dela.");

        if (harm is not null)
            notes.Add($"Para aproximar mais {(whole ? "a imagem" : "as marcas")}, {harm}. A proposta parou antes, e a diferença fica em {Tenth(after)}, e não em {Tenth(after - given)}. Confira as sombras e o fundo.");
        var stuck = knobs.Where((knob, i) => values[i] <= knob.Least || values[i] >= knob.Most).Any();
        if (stuck && !onlySkin) notes.Add("A diferença é maior do que esta proposta pode corrigir com cuidado. Ela foi só até o limite.");
        // What is left, and how much of the difference it still is: regions that ask for opposite things leave a good part of it.
        var confidence = (whole ? .1 + .5 * GradeSpaces.Smooth(OtherFraming, SameFraming, framing) : onlySkin ? .5 : pairs.Length > 1 ? .9 : .7)
            * (1 - .6 * GradeSpaces.Smooth(1.5, NotTheSame, after)) * (1 - .5 * GradeSpaces.Smooth(.3, 1, after / Math.Max(before, 1e-9))) * (stuck && !onlySkin ? .5 : 1) * (harm is null ? 1 : .6);
        return new(new([.. knobs.Select((knob, i) => new ProposedControl(knob.Name, values[i], Reason(knob, values[i]), Math.Round(confidence, 2)))], notes),
            Math.Round(before, 2), Math.Round(after, 2), results, true);

        double[] Fit(IReadOnlyList<Knob> which, Ends? ends) => Solve(which, pull, at => ends is null ? Errors(pairs, Through(which, at)) : [.. Errors(pairs, Through(which, at)), .. ends.Errors(which, at)]);
        double Cost(IReadOnlyList<Knob> which, double[] at, Ends? ends) => Total(which, at) + (ends is null ? 0 : 100 * ends.Past(which, at));
        // The fewest controls that do the job are the easiest to read and to change. The one that brings least goes first.
        (IReadOnlyList<Knob> Knobs, double[] Values) Fewest(IReadOnlyList<Knob> which, Ends? ends)
        {
            var at = Fit(which, ends);
            while (which.Count > 0)
            {
                var now = Cost(which, at, ends);
                var (least, without, cost) = which.Select(knob => which.Where(other => other != knob).ToArray()).Select(rest => (rest, Fit(rest, ends)))
                    .Select(option => (option.rest, option.Item2, Cost(option.rest, option.Item2, ends))).MinBy(option => option.Item3);
                if (cost > now + LeastGain) break;
                (which, at) = (least, without);
            }
            return (which, at);
        }
        double Total(IReadOnlyList<Knob> which, double[] at) => Through(which, at) is var made ? pairs.Average(pair => Difference(pair, made)) : 0;
    }

    /// <summary>The ends of the whole shot, by its percentiles of light. Marks rarely hold the darkest and the brightest parts, so they cannot say that a proposal made
    /// the blacks grey or cut the whites; a mean over the picture hardly notices either.</summary>
    private sealed class Ends(ShotMeasure reference, ShotMeasure shot)
    {
        private static readonly double[] Percents = [1, 5, 99];
        private const int Darks = 2;
        /// <summary>How far past the reference an end may go, in coded light: about 5 levels of 255 in the darks, where a veil shows, and twice that in the brights.</summary>
        private const double Dark = .02, Bright = .04;
        private readonly double[] own = [.. Percents.Select(shot.Light.At)], theirs = [.. Percents.Select(reference.Light.At)];
        // Framed otherwise, the dark of one picture may not be in the other: then light may move the ends, and only contrast and mid-tones are held.
        private readonly bool alike = Framing(reference, shot, colour => colour) >= OtherFraming;

        /// <summary>For each end, how much the controls take it past both the reference and where the shot already was: above it and, in the darks, below it.</summary>
        private double[] Past(IReadOnlyList<Knob> knobs, double[] values, double part)
        {
            var made = Levels(knobs, values);
            var light = Enumerable.Range(0, knobs.Count).Where(i => knobs[i] == Exposure).ToArray();
            var from = alike ? own : Levels([.. light.Select(i => knobs[i])], [.. light.Select(i => values[i])]);
            return [.. made.Select((level, i) => Math.Max(0, level - Math.Max(theirs[i], from[i]) - part * (i < Darks ? Dark : Bright))),
                .. made.Take(Darks).Select((level, i) => Math.Max(0, Math.Min(theirs[i], from[i]) - part * Dark - level))];
        }

        private double[] Levels(IReadOnlyList<Knob> knobs, double[] values) => Through(knobs, values) is var pixel
            ? [.. own.Select(level => GradeSpaces.Encode(GradeSpaces.Luminance(GradeSpaces.Decode(pixel(new(level, level, level))))))] : [];

        public double Past(IReadOnlyList<Knob> knobs, double[] values) => Past(knobs, values, 1).Max();

        /// <summary>For the search. It pushes back a little before the limit, so that it ends inside it.</summary>
        public IEnumerable<double> Errors(IReadOnlyList<Knob> knobs, double[] values) => Past(knobs, values, .75).Select(over => 300 * over);

        /// <summary>What these controls would do that the reference does not have.</summary>
        public string Harm(IReadOnlyList<Knob> knobs, double[] values)
        {
            var past = Past(knobs, values, 1);
            var worst = Array.IndexOf(past, past.Max());
            return worst < Darks ? "os pretos ficariam mais claros que os da referência" : worst == Darks ? "as luzes estourariam mais que as da referência" : "as sombras ficariam mais fechadas que as da referência";
        }
    }

    private static GradePixel Through(IReadOnlyList<Knob> knobs, double[] values) =>
        Pixel(knobs.Select((knob, i) => (knob.Name, values[i]))) is var pixel ? colour => pixel(colour).Clip() : null!;

    private static string Tenth(double value) => value.ToString("F1", CultureInfo.GetCultureInfo("pt-BR"));

    private static string Reason(Knob knob, double value) => knob.Name switch
    {
        "exposure" => value > 0 ? "A tomada está mais escura que a de referência." : "A tomada está mais clara que a de referência.",
        "temperature" => value > 0 ? "A tomada está mais fria que a de referência." : "A tomada está mais quente que a de referência.",
        "tint" => value > 0 ? "A tomada está mais verde que a de referência." : "A tomada está mais magenta que a de referência.",
        "gamma" => value > 1 ? "Os meios-tons da tomada estão mais escuros que os da referência, sem que os pretos e os brancos precisem mudar." : "Os meios-tons da tomada estão mais claros que os da referência, sem que os pretos e os brancos precisem mudar.",
        "contrast" => value > 1 ? "A tomada tem menos contraste que a de referência." : "A tomada tem mais contraste que a de referência.",
        _ => value > 1 ? "As cores da tomada estão mais fracas que as da referência." : "As cores da tomada estão mais fortes que as da referência."
    };

    /// <summary>Only what the regions can tell: a flat wall says nothing of contrast, and one colour alone cannot tell a stronger colour from a tinted light.</summary>
    private static IReadOnlyList<Knob> Knobs(Pair[] pairs, bool onlySkin)
    {
        var bands = pairs.SelectMany(pair => pair.Reference).ToArray();
        if (onlySkin) return [Exposure, Temperature with { Least = -25, Most = 25 }, Tint with { Least = -10, Most = 10 }];
        var knobs = new List<Knob> { Exposure, Temperature, Tint };
        if (bands.Max(band => band.L) - bands.Min(band => band.L) > .25) knobs.Add(Contrast);
        if (Math.Max(bands.Max(band => band.A) - bands.Min(band => band.A), bands.Max(band => band.B) - bands.Min(band => band.B)) > .05) knobs.Add(Saturation);
        return knobs;
    }

    private static Pair Compare(string name, ShotMeasure reference, ShotMeasure shot)
    {
        var (theirs, mine) = (Split(reference), Split(shot));
        // A cut channel does not say what colour was there.
        double[] trust = [.. theirs.Zip(mine, (a, b) => .1 + .9 * Kept(a) * Kept(b))];
        return new(name, [.. theirs.Select((band, i) => Mean(band, colour => colour, trust[i]))], mine, trust);

        static double Kept((Rgb Colour, double Share)[] band) => band.Where(part => Math.Max(part.Colour.R, Math.Max(part.Colour.G, part.Colour.B)) < .985
            && Math.Max(part.Colour.R, Math.Max(part.Colour.G, part.Colour.B)) > .02).Sum(part => part.Share);
    }

    /// <summary>The colours in fifths of the area, from dark to bright, a colour on a border taking part in both.</summary>
    private static (Rgb Colour, double Share)[][] Split(ShotMeasure measure)
    {
        var bands = Enumerable.Range(0, Bands).Select(_ => new List<(Rgb Colour, double Share)>()).ToArray();
        var total = measure.Colours.Sum(colour => colour.Share);
        var seen = 0d;
        foreach (var (colour, share) in measure.Colours.Select(colour => (Colour: new Rgb(colour.R, colour.G, colour.B), Share: colour.Share / total))
            .OrderBy(colour => GradeSpaces.Luminance(GradeSpaces.Decode(colour.Colour))))
        {
            for (var band = 0; band < Bands; band++)
                if (Math.Min(seen + share, (band + 1d) / Bands) - Math.Max(seen, (double)band / Bands) is > 1e-9 and var part) bands[band].Add((colour, part * Bands));
            seen += share;
        }
        return [.. bands.Select(band => band.ToArray())];
    }

    private static Band Mean((Rgb Colour, double Share)[] band, GradePixel pixel, double trust = 1)
    {
        var (l, a, b, whole) = (0d, 0d, 0d, 0d);
        foreach (var (colour, share) in band)
        {
            var lab = Lab(pixel(colour));
            (l, a, b, whole) = (l + share * lab.L, a + share * lab.A, b + share * lab.B, whole + share);
        }
        return new(l / whole, a / whole, b / whole, trust);
    }

    private static double[] Errors(Pair[] pairs, GradePixel pixel)
    {
        var errors = new double[3 * Bands * pairs.Length];
        var at = 0;
        foreach (var pair in pairs)
            for (var band = 0; band < Bands; band++)
            {
                var (wanted, made) = (pair.Reference[band], Mean(pair.Shot[band], pixel));
                var (l, a, b) = (100 * (made.L - wanted.L), 100 * (made.A - wanted.A), 100 * (made.B - wanted.B));
                var size = Math.Sqrt(l * l + a * a + b * b);
                var weight = Math.Sqrt(wanted.Trust / Bands / pairs.Length) * (size <= Outlier ? 1 : Math.Sqrt(2 * Outlier * size - Outlier * Outlier) / size);
                // A wrong tint is seen before a wrong brightness of the same size.
                (errors[at++], errors[at++], errors[at++]) = (weight * l, 2 * weight * a, 2 * weight * b);
            }
        return errors;
    }

    private static double Difference(Pair pair, GradePixel pixel) => pair.Shot.Select((band, i) =>
    {
        var (wanted, made) = (pair.Reference[i], Mean(band, pixel));
        return 100 * Math.Sqrt((made.L - wanted.L) * (made.L - wanted.L) + (made.A - wanted.A) * (made.A - wanted.A) + (made.B - wanted.B) * (made.B - wanted.B));
    }).Average();

    /// <summary>The same difference between two pictures, as they are.</summary>
    internal static double Difference(ShotMeasure one, ShotMeasure other) => Difference(Compare("", one, other), colour => colour);

    /// <summary>How well the grids of the two shots follow each other, whatever the brightness of the whole.</summary>
    internal static double Framing(ShotMeasure reference, ShotMeasure shot, GradePixel pixel)
    {
        var squares = reference.Layout.Zip(shot.Layout).Where(pair => pair.First.Share > 0 && pair.Second.Share > 0)
            .Select(pair => (Theirs: Lab(new(pair.First.R, pair.First.G, pair.First.B)), Mine: Lab(pixel(new(pair.Second.R, pair.Second.G, pair.Second.B))), Weight: Math.Min(pair.First.Share, pair.Second.Share))).ToArray();
        if (squares.Length < 8) return 0;
        var (both, theirs, mine) = (0d, 0d, 0d);
        foreach (var of in new Func<Oklab, double>[] { lab => lab.L, lab => 2 * lab.A, lab => 2 * lab.B })
        {
            var weight = squares.Sum(square => square.Weight);
            var (first, second) = (squares.Sum(square => square.Weight * of(square.Theirs)) / weight, squares.Sum(square => square.Weight * of(square.Mine)) / weight);
            foreach (var square in squares)
            {
                var (one, other) = (of(square.Theirs) - first, of(square.Mine) - second);
                (both, theirs, mine) = (both + square.Weight * one * other, theirs + square.Weight * one * one, mine + square.Weight * other * other);
            }
        }
        return theirs * mine <= 0 ? 0 : both / Math.Sqrt(theirs * mine);
    }

    /// <summary>How alike two sets of colours are, whatever their order: 1 for the same colours in the same amounts, near 0 for a beach and a night.</summary>
    internal static double Overlap(ShotMeasure reference, ShotMeasure shot, GradePixel pixel)
    {
        var (theirs, mine) = (Place(reference, colour => colour), Place(shot, pixel));
        return Meeting(theirs, mine) / Math.Sqrt(Meeting(theirs, theirs) * Meeting(mine, mine));

        // Brightness counts half: it is what framing changes most.
        static (double L, double A, double B, double Share)[] Place(ShotMeasure measure, GradePixel through) =>
            [.. measure.Colours.Select(colour => Lab(through(new(colour.R, colour.G, colour.B))) is var lab ? (lab.L / 2, lab.A, lab.B, colour.Share) : default)];
        static double Meeting((double L, double A, double B, double Share)[] first, (double L, double A, double B, double Share)[] second)
        {
            var sum = 0d;
            foreach (var one in first)
                foreach (var other in second)
                    sum += one.Share * other.Share * Math.Exp(-((one.L - other.L) * (one.L - other.L) + (one.A - other.A) * (one.A - other.A) + (one.B - other.B) * (one.B - other.B)) / (2 * SameColour * SameColour));
            return sum;
        }
    }
}
