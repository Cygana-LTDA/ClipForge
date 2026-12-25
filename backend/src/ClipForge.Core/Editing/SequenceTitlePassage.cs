namespace ClipForge.Core.Editing;

/// <summary>
/// A title may come from outside the screen, or leave for there (docs/index.html#titulo-tempo-proprio). It is the rule and the
/// numbers of the animation lint (animation/src/lint/passage.ts), with the cases of animation/fixtures/lint/passages.json: the
/// text crosses the margin only while it moves, and stops in the safe area. Here every frame is known, so none is sampled.
/// </summary>
public static class SequenceTitlePassage
{
    /// <summary>0.8 s: a wide title that comes from outside in one second at constant speed is outside for 22 frames.</summary>
    public const int MaxFrames = 24;
    public const int RestFrames = 9;
    private const double RestPixels = .5;
    private const double VisibleOpacity = .1;
    private const double Tolerance = 1;

    private enum Place { Gone, Inside, Outside }

    /// <summary>What the title does wrong, or null. Only a title whose keys move its place is judged.</summary>
    /// <param name="width">Of the text on the screen, with its outline.</param>
    /// <param name="geometry">The screen of the sequence; null is the vertical.</param>
    public static string? Problem(TimedTitle title, double width, double height, SequenceGeometry? geometry = null)
    {
        geometry ??= SequenceGeometry.Vertical;
        var safe = geometry.TitleArea;
        if (new[] { "x", "y" }.All(name => title.Keys?.GetValueOrDefault(name) is not { } keys || keys.All(key => key.Value == keys[0].Value))) return null;
        var length = (int)(title.EndFrame - title.StartFrame);
        var places = Enumerable.Range(0, length).Select(frame => title.PlaceAt(title.StartFrame + frame)).ToArray();
        var where = Enumerable.Range(0, length).Select(Where).ToArray();
        if (where.All(place => place == Place.Gone)) return "O título nunca aparece na tela. Confira os valores de x, y e opacity.";
        for (var first = 0; first < length; first++)
        {
            if (where[first] != Place.Outside) continue;
            var last = first;
            while (At(last + 1) == Place.Outside) last++;
            for (var frame = first; frame <= last; frame++)
                if (Rests(frame))
                    return $"O título para fora da área segura no quadro {frame} dele ({Excess(frame)}). Ele só pode passar da margem enquanto se move: leve o ponto de parada para dentro, ou comece e termine com o texto todo fora da tela.";
            var (before, after) = (At(first - 1) == Place.Inside, At(last + 1) == Place.Inside);
            if (!before && !after) return $"O título cruza a tela sem entrar na área segura ({Excess(first)}). Leve-o para dentro da margem e deixe-o parar ali.";
            if (last - first + 1 > MaxFrames)
                return $"O título leva {last - first + 1} quadros para passar pela margem ({Excess(after ? first : last)}), e o limite é {MaxFrames} (0,8 s). Use uma passagem mais rápida.";
            if (before && after) return $"O título sai da área segura no quadro {first} dele e volta ({Excess((first + last) / 2)}). Mantenha-o dentro da margem, ou deixe-o sair de vez.";
            if (!Stops(after ? last + 1 : first - 1, after ? 1 : -1))
                return $"O título cruza a margem mas não para dentro da área segura. Deixe-o parado ali por pelo menos {RestFrames} quadros (0,3 s).";
            first = last;
        }
        return null;

        Place At(int frame) => frame < 0 || frame >= length ? Place.Gone : where[frame];

        Place Where(int frame)
        {
            if (title.OpacityAt(title.StartFrame + frame) < VisibleOpacity) return Place.Gone;
            var (left, top) = Corner(frame);
            if (left >= geometry.Width || top >= geometry.Height || left + width <= 0 || top + height <= 0) return Place.Gone;
            return Math.Max(Math.Max(safe.Left - left, left + width - safe.Right), Math.Max(safe.Top - top, top + height - safe.Bottom)) > Tolerance ? Place.Outside : Place.Inside;
        }

        (double Left, double Top) Corner(int frame) => (places[frame].X - width * (title.Style.Align switch { "left" => 0, "right" => 1, _ => .5 }),
            places[frame].Y - height / 2);

        string Excess(int frame)
        {
            var (left, top) = Corner(frame);
            var (over, side) = new[] { (safe.Left - left, "da esquerda"), (left + width - safe.Right, "da direita"), (safe.Top - top, "de cima"), (top + height - safe.Bottom, "de baixo") }.Max();
            return FormattableString.Invariant($"passa {over:0} px da margem {side}");
        }

        double Step(int from, int to) => to < 0 || to >= length ? 0 :
            Math.Max(Math.Abs(places[to].X - places[from].X), Math.Abs(places[to].Y - places[from].Y));

        bool Rests(int frame) => Step(frame, frame - 1) < RestPixels && Step(frame, frame + 1) < RestPixels;

        bool Stops(int frame, int way)
        {
            for (var still = 0; At(frame) == Place.Inside; frame += way)
            {
                still = Rests(frame) ? still + 1 : 0;
                if (still == RestFrames) return true;
            }
            return false;
        }
    }
}
