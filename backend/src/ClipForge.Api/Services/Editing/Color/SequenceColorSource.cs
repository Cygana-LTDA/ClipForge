using System.Globalization;
using System.Text.Json;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Services.Editing;

/// <summary>How the recording says it was made, and what that suggests (docs/index.html#cor-entrada). It is read from the file when somebody asks, and not
/// kept: it takes a tenth of a second, and so the recordings of old projects have it too.</summary>
/// <param name="Hint">Null when nothing points to HDR or Log, which is not a proof that the recording is ordinary.</param>
/// <param name="Layers">Ready to go into a grade, one for each conversion the hint names. Nothing enters a video until somebody saves it.</param>
/// <param name="LogLayers">The same for every Log profile with a formula, whatever the hint says: the person may know the camera when the file does not tell.</param>
public sealed record SequenceColorSource(GradeSource Source, GradeSourceHint? Hint, IReadOnlyList<GradeLayer> Layers, IReadOnlyList<GradeLayer> LogLayers);

/// <param name="Conversions">What is probably wrong with the conversion of this recording.</param>
/// <param name="Export">What a <c>.cube</c> of the grade leaves out.</param>
/// <param name="Video">What the grade costs in the finished video.</param>
public sealed record SequenceColorNotices(IReadOnlyList<GradeNotice> Conversions, IReadOnlyList<GradeNotice> Export, IReadOnlyList<GradeNotice> Video);
