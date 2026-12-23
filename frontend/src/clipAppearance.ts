/** Look of a simple cut (docs/index.html#aparencia-corte). Without the object the cut keeps the classic look. */
export type ClipAppearance = { background: 'blur' | 'full-screen'; showNumber: boolean; showTitle: boolean; showProgress: boolean }
export const classicAppearance: ClipAppearance = { background: 'blur', showNumber: true, showTitle: true, showProgress: true }

/** The classic look is sent as an absence, so an old cut that was opened and saved keeps its document. */
export function chosenAppearance(value: ClipAppearance): ClipAppearance | undefined {
  return (Object.keys(classicAppearance) as (keyof ClipAppearance)[]).every(key => value[key] === classicAppearance[key]) ? undefined : value
}

type Layout = { scale: number; positionX: number; positionY: number; cropX: number; cropY: number; cropWidth: number; cropHeight: number }
type Box = { left: number; top: number; width: number; height: number }

/**
 * Where the render puts the picture on the 1080 × 1920 canvas and which part of the source shows in it: the same steps as
 * `MediaService` (crop, fit or fill, scale, position). `picture` is in canvas pixels; `video` is the whole source inside it.
 */
export function clipPicture(layout: Layout, background: ClipAppearance['background'], sourceWidth: number, sourceHeight: number): { picture: Box; video: Box } {
  const cropped = { width: sourceWidth * layout.cropWidth, height: sourceHeight * layout.cropHeight }
  const ratios = [1080 / cropped.width, 1920 / cropped.height]
  const fill = background === 'full-screen'
  const enlarge = (fill ? Math.max(...ratios) : Math.min(...ratios)) * layout.scale
  const drawn = { width: cropped.width * enlarge, height: cropped.height * enlarge }
  const width = fill ? 1080 * layout.scale : drawn.width
  const height = fill ? 1920 * layout.scale : drawn.height
  return {
    picture: { left: (1080 - width) / 2 + layout.positionX * 540, top: (1920 - height) / 2 + layout.positionY * 960, width, height },
    video: {
      left: (width - drawn.width) / 2 - layout.cropX * sourceWidth * enlarge, top: (height - drawn.height) / 2 - layout.cropY * sourceHeight * enlarge,
      width: sourceWidth * enlarge, height: sourceHeight * enlarge,
    },
  }
}

/** A box as percentages of the element that contains it. */
export const boxStyle = (box: Box, container: { width: number; height: number }) => ({
  left: `${box.left / container.width * 100}%`, top: `${box.top / container.height * 100}%`,
  width: `${box.width / container.width * 100}%`, height: `${box.height / container.height * 100}%`,
})
