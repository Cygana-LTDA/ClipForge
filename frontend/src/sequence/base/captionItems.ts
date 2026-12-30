/** The item of a caption on the timeline is known by its piece and by its caption: `{piece}:caption:{caption}`, as the server writes it (SequenceAssembly.cs). */
const mark = ':caption:'
/** `piece`: the id of the piece, as the server writes it in an item. */
export const captionItemId = (piece: string, cue: string) => `${piece}${mark}${cue}`
export const isCaptionItem = (item: string) => item.includes(mark)
/** The caption of an item that is one. */
export const cueOfItem = (item: string) => item.slice(item.indexOf(mark) + mark.length)
