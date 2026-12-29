/**
 * What the API says about a vertical ad, in the words of the screen (docs/index.html#mensagens-tela). Its answers have a code, so the sentence is made from
 * it, and the message as it came stays beside, for «Detalhes técnicos». tests/plainAdReason.test.ts reads the codes from the code of the server.
 */
const again = 'O ClipForge não entendeu este pedido. Recarregue a página e tente de novo.'
const askedBefore = 'Este pedido já tinha sido feito com outros dados. Recarregue a página e tente de novo.'
const unreadable = 'O plano deste anúncio tem um defeito e não pode ser lido. Peça ao agente para corrigir.'
const queue = 'A lista do que ouvir tem um defeito e não pode ser lida. Peça ao agente para gerar a escuta de novo.'
const tracks = 'A lista de músicas tem um defeito e não pode ser lida. Peça ao agente para refazer a lista.'
const licence = 'Falta a nota de licença desta música, e sem ela a faixa não pode ser usada.'
const caption = 'Escreva a nova legenda numa linha só, com até 120 letras.'
const voices = 'O mapa de vozes tem um defeito e não pode ser lido. Peça ao agente para gerar de novo.'

const sentences: Record<string, string> = {
  workspace_not_found: 'Este anúncio não foi encontrado. A pasta dele pode ter mudado de lugar ou de nome.',
  invalid_slug: 'Este anúncio não foi encontrado. A pasta dele pode ter mudado de lugar ou de nome.',
  path_outside_repository: 'A pasta deste anúncio fica fora do lugar permitido. Peça ao agente para mudar o anúncio de pasta.',
  invalid_edit: unreadable, invalid_timing: unreadable, document_too_large: unreadable, invalid_encoding: unreadable, invalid_root: unreadable, unreadable_file: 'Um arquivo deste anúncio não pôde ser lido. Peça ao agente para conferir a pasta.',
  brand_kit_unavailable: 'As cores e letras da marca deste anúncio não foram encontradas. Peça ao agente para conferir a marca.',
  invalid_json: again, request_too_large: again, invalid_content_type: again, invalid_idempotency_key: again, invalid_item_id: again, listening_item_mismatch: again, invalid_decision: again, caption_not_allowed: again, invalid_track_id: again,
  idempotency_conflict: askedBefore,
  listening_queue_not_found: 'Este anúncio ainda não tem o que ouvir. Peça ao agente para gerar a escuta.',
  invalid_listening_queue: queue,
  listening_item_not_found: 'Este ponto saiu da lista de escuta. Atualize o anúncio e escolha outro.',
  invalid_listening_decisions: 'As decisões gravadas têm um defeito e não podem ser lidas. Nada foi mudado. Peça ao agente para conferir.',
  decisions_busy: 'Outro programa está usando o arquivo das decisões, e esta não foi gravada. Espere um instante e envie de novo.',
  caption_required: 'Escreva a nova legenda.', caption_too_long: caption, invalid_caption: caption,
  music_output_not_found: 'Esta versão com música não foi encontrada na pasta do vídeo.',
  track_not_found: 'Esta música saiu da lista. Atualize e escolha outra.',
  track_unlicensed: licence, license_note_missing: licence,
  track_file_missing: 'O arquivo desta música não está mais no computador.',
  invalid_drop_on: 'Este ponto não existe neste anúncio. Escolha um da lista, ou confira o que foi escrito à mão.',
  invalid_drop_at: 'O segundo da virada precisa ficar dentro da música.',
  invalid_output_name: 'Use um nome como «012 - Título.mp4», sem barras nem os sinais que o Windows não aceita.',
  build_required: 'O vídeo deste anúncio ainda não foi montado. Peça ao agente para montar, e depois escolha a música.',
  build_stale: 'O anúncio mudou depois que o vídeo foi montado. Peça ao agente para montar de novo, e depois escolha a música.',
  track_anchor_unresolved: 'A virada desta música foi feita para outro vídeo. Escolha em que ponto deste anúncio a música vira.',
  drop_before_anchor: 'A música chega na virada antes desse ponto do anúncio. Escolha um ponto mais cedo, ou diga outro segundo para a virada.',
  output_exists: 'Já existe um vídeo com esse nome. Escolha outro.',
  output_in_progress: 'Um vídeo com esse nome já está sendo feito. Espere terminar ou escolha outro nome.',
  invalid_stems: 'As partes do vídeo têm um defeito e não podem ser lidas. Peça ao agente para montar o vídeo de novo.',
  music_inputs_missing: 'Faltam partes do vídeo para trocar a música. Peça ao agente para montar o vídeo de novo.',
  invalid_speaker_map: voices,
  speaker_map_not_found: 'Este anúncio não tem mapa de vozes.',
  invalid_gaze_path: 'As fotos do olhar não estão mais na pasta.', gaze_strip_not_found: 'As fotos do olhar não estão mais na pasta.',
  video_not_found: 'O vídeo deste anúncio ainda não existe.',
  preview_not_found: 'Este anúncio ainda não tem folha de quadros.',
  track_catalog_not_found: 'Ainda não há lista de músicas neste computador.', invalid_track_catalog: tracks,
}
export const plainAdCode = (code: string | undefined) => sentences[code ?? '']

/** What the list says of a document that did not open: it has no code there, only the message. */
export const plainAdDocument = { plan: unreadable, queue }

/** Why a version with music was not made. It is the last line of a program, which only the known ones turn into a sentence of their own. */
export function plainAdFailure(message: string) {
  if (/mudou desde o pedido/.test(message)) return 'O anúncio mudou depois do pedido. Confira e peça de novo.'
  if (/ocupou o nome de saída/.test(message)) return 'Outro vídeo ficou com esse nome antes. Nada foi apagado. Escolha outro nome e peça de novo.'
  if (/excedeu o limite/.test(message)) return 'A música demorou demais para ficar pronta, e o trabalho parou. Peça de novo.'
  return 'A versão com música não ficou pronta. Nada do que já existia mudou. Tente de novo, ou mostre os detalhes técnicos ao agente.'
}
