using ClipForge.Core.Editing;

namespace ClipForge.Core.Color;

/// <summary>
/// A round mesh over the colours of OKLab: 12 columns around, one each 30° of hue from 0°, and 5 rings, one each .06 of chroma. <c>hue</c> says how many
/// degrees each point turns and <c>saturation</c> how many times its chroma is multiplied (docs/index.html#cor-estilos). Grey stays grey, and near it a
/// colour follows only what the whole first ring has in common: one point alone does not tint the greys, and all of them together turn everything.
/// Between the points goes a Catmull-Rom surface: a colour under a point lands exactly where the point was taken, only the two nearest points on each
/// side take part, and there is no seam at 0°.
/// </summary>
internal sealed class ColorWarperLayer : GradeLayerType
{
    internal const int Rings = 5, Columns = 12;
    internal const double RingChroma = .06, ColumnDegrees = 360d / Columns;
    /// <summary>How much of its room a neighbourhood of colours must keep. At 0 two colours meet, and below it they change places.</summary>
    internal const double LeastRoom = .1;

    public override string Name => "color-warper";

    public override IReadOnlyDictionary<string, GradeGridSpec> Grids { get; } = new Dictionary<string, GradeGridSpec>
    {
        ["hue"] = new(Rings, Columns, 0, -60, 60, "deg"), ["saturation"] = new(Rings, Columns, 1, .25, 2, "factor")
    }.AsReadOnly();

    public override void Validate(GradeLayer layer)
    {
        if (Read(layer) is not { } mesh || mesh.Tightest() is not { Room: < LeastRoom } fold) return;
        var (ring, column) = mesh.Blame(fold.Hue, fold.Chroma);
        throw EditRefusal.Of(EditRefusal.MeshFolds, EditRefusal.Say(
            $"a malha dobra perto do matiz {fold.Hue:0}° e do croma {fold.Chroma:0.00}: uma cor passaria por cima da outra. Recue o ponto da linha {ring + 1}, coluna {column + 1} (matiz {column * ColumnDegrees:0}°, croma {(ring + 1) * RingChroma:0.00}), ou leve os vizinhos junto."),
            ("row", ring), ("column", column));
    }

    public override GradePixel? Compile(GradeLayer layer, GradeContext context)
    {
        if (Read(layer) is not { } mesh) return null;
        return colour =>
        {
            var light = GradeSpaces.Decode(colour);
            var from = GradeSpaces.ToOklab(light);
            var (hue, chroma) = (Math.Atan2(from.B, from.A), GradeStyling.Chroma(from));
            var place = mesh.At(hue / GradeStyling.Degree, chroma);
            if (place.Turn == 0 && place.Scale == 1) return colour;
            // More saturation goes towards the limit of the screen, as in the correction.
            var scale = place.Scale > 1 ? GradeGamut.Push(place.Scale, chroma, GradeGamut.Limit(from.L, hue)) : place.Scale;
            scale *= GradeStyling.Room(from.L, chroma, hue, hue + place.Turn * GradeStyling.Degree);
            var (sin, cos) = Math.SinCos(place.Turn * GradeStyling.Degree);
            (sin, cos) = (sin * scale, cos * scale);
            return GradeSpaces.Encode(GradeStyling.Fit(light, new(from.L, from.A * cos - from.B * sin, from.A * sin + from.B * cos)));
        };
    }

    private static Mesh? Read(GradeLayer layer)
    {
        var (hue, saturation) = (layer.Grids?.GetValueOrDefault("hue"), layer.Grids?.GetValueOrDefault("saturation"));
        var moved = hue?.Any(ring => ring.Any(value => value != 0)) == true || saturation?.Any(ring => ring.Any(value => value != 1)) == true;
        return moved ? new((ring, column) => hue?[ring][column] ?? 0, (ring, column) => saturation?[ring][column] ?? 1) : null;
    }

    /// <summary>Where the colours of one hue and chroma go.</summary>
    /// <param name="Room">The area a small patch of colours has left, against the one it had in hue and chroma. Negative when the mesh folded.</param>
    internal readonly record struct Place(double Turn, double Scale, double Room);

    internal sealed class Mesh
    {
        // Two rows more than the rings and the centre: the ones beyond each end mirror their neighbour, so that the surface is flat at both.
        private const int Rows = Rings + 3;
        private readonly double[] turns = new double[Rows * Columns], scales = new double[Rows * Columns];

        public Mesh(Func<int, int, double> turn, Func<int, int, double> scale)
        {
            var (centreTurn, centreScale) = (Common(column => turn(0, column)), Common(column => scale(0, column) - 1));
            for (var row = 0; row < Rows; row++)
                for (var column = 0; column < Columns; column++)
                {
                    var ring = row switch { 0 => 0, 1 => -1, Rows - 1 => Rings - 2, _ => row - 2 };
                    (turns[row * Columns + column], scales[row * Columns + column]) = ring < 0 ? (centreTurn, 1 + centreScale) : (turn(ring, column), scale(ring, column));
                }

            // The least movement of the ring when every point goes the same way, and none otherwise.
            double Common(Func<int, double> moved)
            {
                var (least, most) = (Enumerable.Range(0, Columns).Min(moved), Enumerable.Range(0, Columns).Max(moved));
                return least > 0 ? least : Math.Min(most, 0);
            }
        }

        public Place At(double hue, double chroma)
        {
            var across = (hue / ColumnDegrees % Columns + Columns) % Columns;
            var up = Math.Min(chroma / RingChroma, Rings);
            var (column, row) = ((int)across, Math.Min((int)up, Rings - 1));
            Span<double> wide = stackalloc double[4], wideSlope = stackalloc double[4], tall = stackalloc double[4], tallSlope = stackalloc double[4];
            Weights(across - column, wide, wideSlope);
            Weights(up - row, tall, tallSlope);
            var (turn, turnAcross, turnUp, scale, scaleAcross, scaleUp) = (0d, 0d, 0d, 1d, 0d, 0d);
            for (var i = 0; i < 4; i++)
                for (var j = 0; j < 4; j++)
                {
                    var at = (row + i) * Columns + (column + j + Columns - 1) % Columns;
                    var (turned, scaled) = (turns[at], scales[at] - 1);
                    turn += tall[i] * wide[j] * turned;
                    turnAcross += tall[i] * wideSlope[j] * turned;
                    turnUp += tallSlope[i] * wide[j] * turned;
                    scale += tall[i] * wide[j] * scaled;
                    scaleAcross += tall[i] * wideSlope[j] * scaled;
                    scaleUp += tallSlope[i] * wide[j] * scaled;
                }
            // The determinant of (hue, chroma) → (hue + turn, chroma · scale). The units of the columns cancel out.
            return new(turn, scale, (1 + turnAcross / ColumnDegrees) * (scale + up * scaleUp) - turnUp / ColumnDegrees * up * scaleAcross);
        }

        /// <summary>The place with the least room among the colours BT.709 has.</summary>
        public (double Hue, double Chroma, double Room) Tightest()
        {
            var worst = (Hue: 0d, Chroma: 0d, Room: double.MaxValue);
            for (var i = 0; i < reach.Length; i++)
                for (var chroma = RingChroma / 12; chroma <= reach[i]; chroma += RingChroma / 12)
                {
                    var hue = i * HueStep;
                    var room = At(hue, chroma) is { Scale: > 0 } place ? place.Room : -1;
                    if (room < worst.Room) worst = (hue, chroma, room);
                }
            return worst;
        }

        /// <summary>The point that gives most room to this place when it goes back to where it started.</summary>
        public (int Ring, int Column) Blame(double hue, double chroma)
        {
            var best = (Ring: 0, Column: 0, Room: double.MinValue);
            for (var ring = 0; ring < Rings; ring++)
                for (var column = 0; column < Columns; column++)
                {
                    var at = (ring + 2) * Columns + column;
                    if (turns[at] == 0 && scales[at] == 1) continue;
                    var (still, stillColumn) = (ring, column);
                    var room = new Mesh((r, c) => r == still && c == stillColumn ? 0 : turns[(r + 2) * Columns + c], (r, c) => r == still && c == stillColumn ? 1 : scales[(r + 2) * Columns + c])
                        .At(hue, chroma).Room;
                    if (room > best.Room) best = (ring, column, room);
                }
            return (best.Ring, best.Column);
        }

        private const double HueStep = 1.5;
        /// <summary>The greatest chroma of BT.709 at each hue of the search: a fold past it would refuse a mesh for colours that do not exist.</summary>
        private static readonly double[] reach = [.. Enumerable.Range(0, (int)(360 / HueStep)).Select(i =>
            Enumerable.Range(1, 63).Max(light => GradeGamut.Limit(light / 64d, i * HueStep * GradeStyling.Degree)))];

        private static void Weights(double t, Span<double> value, Span<double> slope)
        {
            value[0] = ((2 - t) * t - 1) * t / 2;
            value[1] = ((3 * t - 5) * t * t + 2) / 2;
            value[2] = ((4 - 3 * t) * t + 1) * t / 2;
            value[3] = (t - 1) * t * t / 2;
            slope[0] = ((4 - 3 * t) * t - 1) / 2;
            slope[1] = (9 * t - 10) * t / 2;
            slope[2] = ((8 - 9 * t) * t + 1) / 2;
            slope[3] = (3 * t - 2) * t / 2;
        }
    }
}
