namespace ClipForge.Api.Services.Base;

/// <summary>
/// What the services say when something does not exist. <see cref="ApiError"/> tells the code of the answer by the sentence, so each one is written
/// only here: BaseBoundaryTests refuses a copy, which would lose the code when one of the two changes.
/// </summary>
internal static class NotFoundSentences
{
    internal const string NoProject = "Projeto não encontrado.";
    internal const string NoClip = "Corte não encontrado.";
    internal const string NoCandidate = "Candidato não encontrado.";
    internal const string NoComposition = "Composição não encontrada.";
    internal const string NoSequenceRevision = "Versão da sequência não encontrada neste projeto.";
    internal const string NoSequenceReview = "Pedido de revisão de mídia não encontrado.";
}
