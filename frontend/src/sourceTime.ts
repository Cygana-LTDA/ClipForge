/** Reads «1:02:03,5», «2:30» or plain seconds. Null when the field is empty, NaN when it cannot be read. */
export function readClock(text: string): number | null {
  const value = text.trim().replace(',', '.')
  if (!value) return null
  if (!/^(\d+:){0,2}\d+(\.\d+)?$/.test(value)) return NaN
  const parts = value.split(':').map(Number)
  // «1:75» is a typing mistake, not one minute and seventy-five seconds.
  if (parts.slice(1).some(part => part >= 60)) return NaN
  return parts.reduce((total, part) => total * 60 + part, 0)
}

/** What is wrong with an interval as typed, or an empty string. Both fields empty mean the whole video. */
export function intervalProblem(start: string, end: string) {
  const from = readClock(start)
  const to = readClock(end)
  if (from === null && to === null) return ''
  if (from === null || to === null) return 'Preencha o início e o fim do trecho, ou deixe os dois vazios.'
  if (Number.isNaN(from) || Number.isNaN(to)) return 'Escreva o tempo em segundos ou como 1:02:03.'
  return to - from < 1 ? 'O fim precisa ficar pelo menos 1 segundo depois do início.' : ''
}

export function formatBytes(bytes: number) {
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  const power = Math.min(units.length - 1, Math.max(0, Math.floor(Math.log(Math.max(bytes, 1)) / Math.log(1024))))
  return (bytes / 1024 ** power).toLocaleString('pt-BR', { maximumFractionDigits: power > 1 ? 1 : 0 }) + ' ' + units[power]
}
