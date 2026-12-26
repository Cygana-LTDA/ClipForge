namespace ClipForge.Core.Color;

/// <summary>What a file says about its own colour, with the words of ffprobe. Everything may be missing.</summary>
/// <param name="Range"><c>tv</c> or <c>pc</c>.</param>
/// <param name="MaxContentLight">The brightest pixel (MaxCLL), in cd/m². Zero in a file means nobody measured it.</param>
/// <param name="MasteringPeak">The peak of the screen on which the picture was approved, in cd/m².</param>
/// <param name="Brand">The <c>major_brand</c> of an MP4 or MOV file.</param>
public sealed record GradeSource(string? Transfer = null, string? Primaries = null, string? Matrix = null, string? Range = null, int? BitDepth = null,
    string? Make = null, string? Model = null, double? MaxContentLight = null, double? MasteringPeak = null,
    string? Brand = null)
{
    public bool IsHlg => Is(Transfer, "arib-std-b67");
    public bool IsPq => Is(Transfer, "smpte2084");
    public bool IsHdr => IsHlg || IsPq;
    /// <summary>True when the file names an ordinary curve. Some cameras write it in Log files too, so it raises a doubt and settles nothing.</summary>
    public bool SaysOrdinary => !IsHdr && Said(Transfer) && !Is(Transfer, "vlog");

    internal static bool Said(string? word) => !string.IsNullOrWhiteSpace(word) && !Is(word, "unknown") && !Is(word, "unspecified") && !Is(word, "reserved");
    internal static bool Is(string? word, string other) => string.Equals(word?.Trim(), other, StringComparison.OrdinalIgnoreCase);
}

/// <param name="Type"><c>hdr</c>, which the file itself declares, or <c>log</c>, which is only a guess: no program may apply it before the person confirms.</param>
/// <param name="Certain">False also for an HDR file with primaries this program does not convert.</param>
/// <param name="Reason">In Portuguese, to show to the person.</param>
/// <param name="Profiles">For Log, the profiles it may be (<see cref="GradeLogProfiles"/>). Empty when nothing points to one.</param>
public sealed record GradeSourceHint(string Type, bool Certain, string Reason, IReadOnlyList<string> Profiles);

/// <summary>How a recording was probably made, from what its file says (docs/index.html#cor-entrada). It never reads the picture and never decides.</summary>
public static class GradeSources
{
    /// <summary>Null when nothing points to HDR or Log, which is not a proof that the recording is ordinary.</summary>
    public static GradeSourceHint? Detect(GradeSource source)
    {
        if (source.IsHdr)
        {
            var curve = source.IsHlg ? "HLG" : "PQ";
            return GradeSource.Said(source.Primaries) && !GradeSource.Is(source.Primaries, "bt2020")
                ? new("hdr", false, $"O arquivo declara HDR ({curve}) com as cores {source.Primaries}, e a conversão daqui conta com BT.2020. Confira o resultado.", [])
                : new("hdr", true, $"O arquivo declara HDR ({curve}).", []);
        }
        if (GradeSource.Is(source.Transfer, "vlog")) return Log("O arquivo declara V-Log.", "v-log");
        // 8 bits with no curve is the usual ordinary video of old programs, and Log in 8 bits is rare.
        if (GradeSource.Said(source.Transfer) || source.BitDepth is not >= 10) return null;

        var (make, model) = (source.Make ?? "", source.Model ?? "");
        bool From(string name) => make.Contains(name, StringComparison.OrdinalIgnoreCase) || model.Contains(name, StringComparison.OrdinalIgnoreCase);
        var wide = GradeSource.Is(source.Primaries, "bt2020");
        const string silent = "O arquivo tem 10 bits ou mais e não diz qual curva usou";
        if (From("Apple") || From("iPhone") || From("iPad"))
            return Log($"{silent}. O iPhone grava Apple Log assim.", wide ? ["apple-log"] : ["apple-log-2", "apple-log"]);
        // An Alpha names no maker in what ffprobe reads, only in the metadata of Sony inside the file. What is left is the brand of Sony's own format.
        if (From("Sony") || GradeSource.Is(source.Brand, "XAVC")) return Log($"{silent}, e a câmera é Sony, que tem o S-Log3.", "s-log3-cine", "s-log3");
        if (From("Panasonic")) return Log($"{silent}, e a câmera é Panasonic, que tem o V-Log.", "v-log");
        if (From("Canon")) return Log($"{silent}, e a câmera é Canon, que tem o Log 2 e o Log 3.", "c-log3", "c-log2");
        if (From("Fuji")) return Log($"{silent}, e a câmera é Fujifilm, que tem o F-Log2.", "f-log2");
        if (From("DJI")) return Log($"{silent}, e a câmera é DJI, que tem o D-Log M e o D-Log.", GradeLogProfiles.NeedsTable, "d-log");
        if (From("ARRI") || From("ALEXA"))
            return From("ALEXA 35") || From("ALEXA 265") ? Log($"{silent}, e esta câmera ARRI grava em LogC4.", "logc4") : Log($"{silent}, e a câmera é ARRI.", "logc3", "logc4");
        if (From("Blackmagic")) return Log($"{silent}, e a câmera é Blackmagic.", "bmd-film-gen5");
        return wide ? Log($"{silent}, mas declara cores largas (BT.2020), o que é comum em Log.") : null;

        static GradeSourceHint Log(string reason, params string[] profiles) => new("log", false, reason, profiles);
    }

    /// <summary>The peak of a PQ file that informs none, in cd/m²: the screen on which most films are approved. Real scenes in PQ go past 1,000 often, and there the sun
    /// becomes a flat white disc. A peak too high costs little: nothing up to diffuse white and 15 levels of 255 at 1,000 cd/m² (docs/index.html#cor-entrada).</summary>
    private const double UnknownPeak = 4000;

    /// <summary>The conversion of a file that declares HDR, with the peak it informs.</summary>
    /// <exception cref="ArgumentException">The file does not declare HDR.</exception>
    public static GradeLayer HdrLayer(string id, GradeSource source)
    {
        if (!source.IsHdr) throw new ArgumentException("O arquivo não declara HDR.", nameof(source));
        var limits = GradeLayerTypes.Default.Single(type => type.Name == "hdr").Parameters["peak"];
        // Only PQ carries an absolute light. A film approved below the lowest peak of the control still fits under it.
        var peak = source.IsPq ? Math.Clamp(Math.Round(new[] { source.MaxContentLight, source.MasteringPeak }.FirstOrDefault(nits => nits > 0) ?? UnknownPeak), limits.Min, limits.Max)
            : limits.Default;
        return new(id, "hdr", Values: peak == limits.Default ? null : new Dictionary<string, double> { ["peak"] = peak },
            Options: new Dictionary<string, string> { ["transfer"] = source.IsHlg ? "hlg" : "pq" });
    }

    /// <summary>The conversion of the profile the person chose, with the levels that the document of the maker and the range of the file point to.</summary>
    public static GradeLayer LogLayer(string id, string profile, GradeSource source)
    {
        var options = new Dictionary<string, string> { ["profile"] = profile };
        if (GradeLogProfiles.Find(profile)?.CodeNumbers == true && !GradeSource.Is(source.Range, "pc")) options["levels"] = "video";
        return new(id, "log", Options: options);
    }
}
