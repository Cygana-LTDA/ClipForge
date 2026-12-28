const maxFrame = Math.floor(Number.MAX_SAFE_INTEGER / 1600)

export function Frame({ label, name, initial, min = 0, max = maxFrame }: {
  label: string; name: string; initial: number; min?: number; max?: number
}) {
  return <label>{label}<input type="number" name={name} min={min} max={max} step={1} defaultValue={initial} required /></label>
}

export function FrameRange({ length, from = 0, to = length }: { length: number; from?: number; to?: number }) {
  return <div className="assembly-pair">
    <Frame label="Quadro inicial no trecho" name="fromFrame" initial={from} max={Math.max(0, length - 1)} />
    <Frame label="Quadro final exclusivo no trecho" name="toFrame" initial={to} min={1} max={length} />
  </div>
}
