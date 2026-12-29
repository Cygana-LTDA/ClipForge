import type { AssemblyResult, Operation } from '../base/sequenceAssembly'

const put = (operations: Operation[], op: 'put-broll' | 'put-graphics') => new Set(operations.flatMap(operation => operation.op === op ? [operation.id] : []))

/** The B-roll and the graphics that these changes put in, as they stay in the version. */
export function placedBy(result: AssemblyResult, operations: Operation[]) {
  const [broll, graphics] = [put(operations, 'put-broll'), put(operations, 'put-graphics')]
  return { broll: result.document.broll?.items.filter(item => broll.has(item.id)) ?? [], graphics: result.document.graphics?.items.filter(item => graphics.has(item.id)) ?? [] }
}

/** Whether there are pictures to make of these changes before saving them. The others are seen on the timeline. */
export function hasPictures(result: AssemblyResult, operations: Operation[]) {
  const { broll, graphics } = placedBy(result, operations)
  return Boolean(result.zoomPreviews || result.captionPreviews || broll.length || graphics.length)
}
