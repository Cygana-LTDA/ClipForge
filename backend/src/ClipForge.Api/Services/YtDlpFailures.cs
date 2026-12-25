using System.ComponentModel;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;

namespace ClipForge.Api.Services;

public enum YtDlpFailureKind
{
    /// <summary>YouTube asked for a verification or limited this address. It is not a defect and usually passes.</summary>
    Refused,
    /// <summary>The challenge solver broke or only images were listed: YouTube changed and this yt-dlp is too old.</summary>
    Outdated,
    Offline,
    Other
}

/// <summary>A yt-dlp failure with a message for the user. The raw error is the inner exception, for the local log only.</summary>
public sealed class YtDlpException(YtDlpFailureKind kind, string message, Exception inner) : InvalidOperationException(message, inner)
{
    public YtDlpFailureKind Kind { get; } = kind;
}

/// <summary>
/// Turns the output of yt-dlp into a kind and a message. The raw text never reaches the user: it carries local paths and
/// suggests cookies, which ClipForge does not use. The real errors in worker/tests/fixtures/ytdlp-errors.json test it.
/// </summary>
public static partial class YtDlpFailures
{
    public const string RefusedMessage = "O YouTube recusou este pedido agora. Nada foi baixado. Tente mais tarde ou importe um arquivo deste computador.";
    public const string OutdatedMessage = "O YouTube mudou e o programa que baixa os vídeos (yt-dlp) ficou desatualizado. Nada foi baixado. " +
        "Atualize o yt-dlp ou importe um arquivo deste computador.";
    public const string OfflineMessage = "Não houve resposta da internet. Nada foi baixado. Confira a conexão e tente de novo.";
    public const string NotStartedMessage = "O programa que baixa os vídeos (yt-dlp) não abriu. Nada foi baixado. Rode scripts/setup.ps1 e tente de novo.";
    private const string OtherMessage = "Não foi possível ler este link. Nada foi baixado.";

    // The output arrives in the console code page, where the curly apostrophe of "you’re" becomes one to three other
    // characters: the text around it decides.
    [GeneratedRegex(@"Sign in to confirm you.{1,3}re not a bot|requiring a captcha|rate-limited by YouTube|HTTP Error 429",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex Refusal();

    [GeneratedRegex(@"getaddrinfo failed|Failed to resolve|Name or service not known|Could not resolve host|Network is unreachable|Failed to establish a new connection|timed out",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex NoAnswer();

    // A DRM video also lists only images, in the middle of another sentence: no version downloads it.
    [GeneratedRegex(@"challenge solving failed|Signature solving failed|(?<!and )only images are available|No video formats found",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex BrokenSolver();

    [GeneratedRegex(@"^ERROR:\s*(?:\[[^\]]+\]\s*(?:[\w-]+:\s+)?)?(?<reason>.+)$", RegexOptions.CultureInvariant)]
    private static partial Regex ErrorLine();

    // What yt-dlp appends to a reason: options, links and the request for a bug report.
    [GeneratedRegex(@"\s*(?:Use --|See\s+http|Also see|https?://|; please report|\(caused by).*$", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex Advice();

    [GeneratedRegex(@"[\\]|\w:/|/\w+/|cookie|python|--\w", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant)]
    private static partial Regex Internal();

    [GeneratedRegex(@"(?<=[A-Za-z])[^\x00-\x7F]{1,3}(?=(?:s|t|re|ve|ll|d|m)\b)", RegexOptions.CultureInvariant)]
    private static partial Regex Apostrophe();

    /// <summary>The failures of the program itself: it ended with an error or could not be started.</summary>
    public static bool IsProgramFailure(Exception error) => error is ProcessFailedException or Win32Exception;

    public static YtDlpFailureKind Classify(string output, string provider)
    {
        // A warning may tell of a request that worked when repeated: the errors decide, when there is one.
        var cause = Errors(output) is { Length: > 0 } errors ? string.Join('\n', errors) : output;
        var youtube = provider == MediaProviders.Youtube;
        if (youtube && Refusal().IsMatch(cause)) return YtDlpFailureKind.Refused;
        if (NoAnswer().IsMatch(cause)) return YtDlpFailureKind.Offline;
        // The solver tells its failure in a warning; the error that follows only says that no format is left.
        return youtube && HasBrokenSolver(output) ? YtDlpFailureKind.Outdated : YtDlpFailureKind.Other;
    }

    /// <summary>Also true for a YouTube download that worked with the formats that were left.</summary>
    public static bool HasBrokenSolver(string output) => BrokenSolver().IsMatch(output);

    public static YtDlpException From(Exception error, string provider)
    {
        if (error is not ProcessFailedException failure) return new(YtDlpFailureKind.Other, NotStartedMessage, error);
        var output = failure.Result.StandardError;
        var kind = Classify(output, provider);
        return new(kind, kind switch
        {
            YtDlpFailureKind.Refused => RefusedMessage,
            YtDlpFailureKind.Outdated => OutdatedMessage,
            YtDlpFailureKind.Offline => OfflineMessage,
            _ => Reason(output) is { } reason ? $"{OtherMessage} Resposta recebida: “{reason}”" : OtherMessage
        }, error);
    }

    private static string? Reason(string output)
    {
        if (Errors(output) is not [.., var last] || ErrorLine().Match(last) is not { Success: true } match) return null;
        var reason = Apostrophe().Replace(Advice().Replace(match.Groups["reason"].Value, ""), "'").Trim();
        return reason.Length is 0 or > 240 || Internal().IsMatch(reason) ? null : reason;
    }

    private static string[] Errors(string output) =>
        output.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Where(line => line.StartsWith("ERROR:", StringComparison.Ordinal)).ToArray();
}
