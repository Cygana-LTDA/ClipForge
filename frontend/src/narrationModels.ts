import type { NarrationModel } from './productionNarrationApi'

export const narrationCheckingText = 'Conferindo os arquivos das vozes. Na primeira vez pode levar alguns minutos; a lista se completa sozinha.'

/** Hands over the catalog, then again every few seconds until no model is being verified. Throws only when the first read fails. */
export async function followNarrationModels(
  read: (signal: AbortSignal) => Promise<NarrationModel[]>, signal: AbortSignal, onModels: (models: NarrationModel[]) => void, pauseMilliseconds = 3000,
) {
  let models = await read(signal)
  while (!signal.aborted) {
    onModels(models)
    if (signal.aborted || !models.some(model => model.checking)) return
    await new Promise(resolve => setTimeout(resolve, pauseMilliseconds))
    if (signal.aborted) return
    // A lost answer is asked again; the list on screen still says that the voices are being verified.
    models = await read(signal).catch(() => models)
  }
}
