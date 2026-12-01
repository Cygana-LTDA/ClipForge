using System.Collections.Concurrent;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Api.Services.VerticalAds;

/// <summary>
/// Records human listening decisions in <c>&lt;work&gt;/review/listen-decisions.json</c>. The file, not SQLite, is the
/// record because the Skill's review.py reads it to resolve the queue. This service is its only writer.
/// </summary>
public sealed class VerticalAdListeningService(VerticalAdWorkspaceStore store, TimeProvider clock)
{
    // One writer per workspace: read-validate-append-replace must not interleave, or a decision could be lost.
    private readonly ConcurrentDictionary<string, SemaphoreSlim> locks = new(StringComparer.OrdinalIgnoreCase);

    public async Task<VerticalAdDecisionDto> DecideAsync(string slug, string itemId, VerticalAdDecisionRequest input, string requestId,
        CancellationToken ct)
    {
        if (!ListeningContracts.IsRequestId(requestId))
            throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_idempotency_key",
                "Informe um único Idempotency-Key válido de até 128 caracteres.");
        if (!ListeningContracts.IsItemId(itemId))
            throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, "invalid_item_id", "Identificador de item de escuta inválido.");
        var workspace = store.Find(slug);
        var gate = locks.GetOrAdd(workspace.WorkFolder, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(ct);
        try
        {
            var listening = await store.LoadListeningAsync(workspace, ct);
            if (!listening.Available)
                throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "listening_queue_not_found",
                    "Este anúncio ainda não tem fila de escuta (rode review.py).");
            if (listening.Queue is null)
                throw new VerticalAdRequestException(StatusCodes.Status422UnprocessableEntity, "invalid_listening_queue", listening.Error!);
            var item = listening.Queue.Items.FirstOrDefault(candidate => candidate.Id == itemId)
                ?? throw new VerticalAdRequestException(StatusCodes.Status404NotFound, "listening_item_not_found",
                    $"O item \"{itemId}\" não está na fila de escuta atual.");

            // Re-read under the lock: never append to a history that someone else damaged, and never "fix" it.
            var (existing, error, errors) = await store.LoadDecisionsAsync(workspace, ct);
            if (error is not null)
                throw new VerticalAdRequestException(StatusCodes.Status409Conflict, "invalid_listening_decisions",
                    error + " Corrija ou restaure o arquivo antes de registrar novas decisões.", errors);

            var result = ListeningContracts.Apply(existing, item,
                new ListeningDecisionCommand(itemId, input.Decision, input.Caption, requestId, clock.GetUtcNow()));
            switch (result.Outcome)
            {
                case ListeningDecisionOutcome.Rejected:
                    throw new VerticalAdRequestException(StatusCodes.Status400BadRequest, result.ErrorCode!, result.Error!);
                case ListeningDecisionOutcome.Conflict:
                    throw new VerticalAdRequestException(StatusCodes.Status409Conflict, result.ErrorCode!, result.Error!);
                case ListeningDecisionOutcome.Appended:
                    await WriteAtomicallyAsync(store.Guard.Resolve(workspace.DecisionsPath), ListeningContracts.Serialize(result.Document!), ct);
                    break;
            }
            var decision = result.Decision!;
            return new(decision.ItemId, decision.Decision, decision.Caption, decision.Expected, decision.Heard, decision.DecidedAt,
                decision.RequestId, result.Outcome == ListeningDecisionOutcome.AlreadyApplied);
        }
        finally
        {
            gate.Release();
        }
    }

    // Backoff of the swap when the target is held open by another program (≈1.5 s in total).
    private static readonly TimeSpan[] SwapRetryDelays =
        [TimeSpan.FromMilliseconds(50), TimeSpan.FromMilliseconds(100), TimeSpan.FromMilliseconds(200),
         TimeSpan.FromMilliseconds(400), TimeSpan.FromMilliseconds(750)];

    /// <summary>
    /// Writes a sibling temporary file, flushes it to disk and swaps it in with File.Replace (or Move for the first
    /// write). Readers see either the previous complete history or the new one, never a partial file.
    /// On Windows the swap fails while another program holds the target open without delete sharing (review.py's
    /// <c>open()</c>, an editor, an antivirus scan). That is usually momentary, so the swap is retried with a short
    /// backoff; if it persists the request fails with 503 <c>decisions_busy</c> and the history is left exactly as it
    /// was (the decision was not recorded and can be sent again with the same Idempotency-Key).
    /// </summary>
    internal static async Task WriteAtomicallyAsync(string target, byte[] content, CancellationToken ct)
    {
        var folder = Path.GetDirectoryName(target)!;
        var temporary = Path.Combine(folder, $".{Path.GetFileName(target)}.{Guid.NewGuid():N}.tmp");
        try
        {
            await using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None, 4096,
                FileOptions.Asynchronous | FileOptions.WriteThrough))
            {
                await stream.WriteAsync(content, ct);
                await stream.FlushAsync(ct);
                stream.Flush(flushToDisk: true);
            }
            // From here on the swap must complete (or give up) even if the request is aborted: no ct below.
            for (var attempt = 0; ; attempt++)
            {
                try
                {
                    if (File.Exists(target)) File.Replace(temporary, target, destinationBackupFileName: null, ignoreMetadataErrors: true);
                    else File.Move(temporary, target, overwrite: false);
                    return;
                }
                catch (Exception error) when (error is IOException or UnauthorizedAccessException)
                {
                    if (attempt == SwapRetryDelays.Length)
                        throw new VerticalAdRequestException(StatusCodes.Status503ServiceUnavailable, "decisions_busy",
                            $"{Path.GetFileName(target)} está em uso por outro programa e não pôde ser atualizado; a decisão não foi gravada. Tente de novo em instantes.");
                    await Task.Delay(SwapRetryDelays[attempt], CancellationToken.None);
                }
            }
        }
        finally
        {
            if (File.Exists(temporary)) File.Delete(temporary);
        }
    }
}
