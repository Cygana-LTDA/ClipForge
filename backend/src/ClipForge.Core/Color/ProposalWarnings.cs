using static ClipForge.Core.Color.ProposalSolver;

namespace ClipForge.Core.Color;

/// <summary>What a proposal cannot put right, or may do besides what it is for (docs/index.html#cor-automatico). Each of these only says so: no control changes because of
/// them, and the person decides. The limits were chosen on 83 real shots, whole and spoiled on purpose, and the section has what each one catches and misses.</summary>
public static class ProposalWarnings
{
    /// <summary>Part of the picture that has to be at each end for the contrast to be called excessive. One end alone is a night, a silhouette or a white background.</summary>
    private const double ClosedDarks = .15, CutBrights = .02;
    /// <summary>Part of the picture that a proposal may cut in one channel beyond what was already cut.</summary>
    private const double NewlyCut = .02;
    /// <summary>OKLab difference times 100 between two instants of the same mark. Under it a match rarely got worse; from here on, one in three or more did.</summary>
    private const double Moves = 3;

    /// <summary>Both ends of the picture lost to the contrast; null when they were not.</summary>
    internal static string? Harsh(ShotMeasure shot)
    {
        var (dark, bright) = (shot.Clipping.AllLow, shot.Clipping.MostHigh);
        return dark > ClosedDarks && bright > CutBrights
            ? $"A imagem parece ter contraste demais: {Percent(dark)} dela está em preto fechado e {Percent(bright)}, estourada. O automático não corrige isso. Se não for de propósito, diminua o contraste e confira as sombras: o que a gravação perdeu ali não volta."
            : null;
    }

    /// <summary>A channel that the proposal takes to the end of the range in more of the picture than the reference, and than the shot before it.</summary>
    /// <param name="before">The shot as it reached the proposal.</param>
    /// <param name="after">The same frames with the proposal: measured, because the few colours a measure keeps miss small parts of a strong colour.</param>
    /// <param name="reference">The shot that is being matched, if there is one.</param>
    public static string? Cut(ShotMeasure before, ShotMeasure after, ShotMeasure? reference = null)
    {
        double[] Highs(ShotMeasure? measure) => measure?.Clipping is { } cut ? [cut.RedHigh, cut.GreenHigh, cut.BlueHigh] : [0, 0, 0];
        var (was, made, wanted) = (Highs(before), Highs(after), Highs(reference));
        double Past(int channel) => made[channel] - Math.Max(was[channel], wanted[channel]);
        var worst = Enumerable.Range(0, 3).MaxBy(Past);
        if (Past(worst) <= NewlyCut) return null;
        var than = reference is null ? $"antes eram {Percent(was[worst])}" : $"antes eram {Percent(was[worst])}, e na referência são {Percent(wanted[worst])}";
        return $"Com a proposta, o {(worst == 0 ? "vermelho" : worst == 1 ? "verde" : "azul")} estoura em {Percent(made[worst])} da imagem; {than}. O detalhe das cores fortes some ali. Se incomodar, diminua a exposição, o contraste ou a saturação.";
    }

    /// <summary>How much what is inside a mark changes during the shot: the largest difference between two of its frames. Zero when the mark is too small to be measured in them.</summary>
    /// <param name="frames">Frames spread over the shot.</param>
    /// <param name="mark">The mark in the frame where it was drawn, if it is not one of them.</param>
    public static double Change(IReadOnlyList<ShotFrame> frames, ShotRectangle area, ShotMeasure? mark = null, CancellationToken ct = default)
    {
        ShotMeasure[] seen = [.. frames.Select(frame => ShotMeasure.OrNull([frame.Within(area)], ct: ct)).Append(mark).OfType<ShotMeasure>()];
        var most = 0d;
        for (var i = 0; i < seen.Length; i++)
            for (var j = i + 1; j < seen.Length; j++) most = Math.Max(most, ColorMatch.Difference(seen[i], seen[j]));
        return most;
    }

    /// <param name="name">What the person calls the mark.</param>
    /// <param name="inReference">What <see cref="Change"/> says of it in the reference.</param>
    /// <param name="inShot">The same in the shot to be changed.</param>
    public static string? Moving(string name, double inReference, double inShot)
    {
        if (Math.Max(inReference, inShot) < Moves) return null;
        var where = inReference < Moves ? "nesta tomada" : inShot < Moves ? "na referência" : "nas duas tomadas";
        return $"O que está dentro da marca «{name}» muda bastante {where}: alguém passa por ali, a câmera se mexe ou a luz muda. A comparação pode não servir para o resto da tomada. Para acertar melhor, marque algo que fique parado.";
    }
}
