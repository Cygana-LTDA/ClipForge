/**
 * A picture with its see-through parts filled, as the render shows it: the render leaves the transparency out and keeps the colour that the file has under it. The page
 * can only draw such a picture mixed with what is behind, so its numbers go through the card, which gives them back as they are in the file. The same
 * picture when nothing of it is see-through, and null when this browser cannot say.
 */
export function opaquePicture(image: HTMLImageElement): CanvasImageSource | null {
  const [width, height] = [image.naturalWidth, image.naturalHeight]
  const gl = new OffscreenCanvas(1, 1).getContext('webgl2')
  try {
    if (!gl || Math.max(width, height) > (gl.getParameter(gl.MAX_TEXTURE_SIZE) as number)) return null
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false)
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE)
    const texture = gl.createTexture()
    gl.bindTexture(gl.TEXTURE_2D, texture)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, image)
    gl.bindFramebuffer(gl.FRAMEBUFFER, gl.createFramebuffer())
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0)
    const pixels = new ImageData(width, height)
    gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(pixels.data.buffer))
    if (gl.getError() !== gl.NO_ERROR) return null
    let clear = false
    for (let at = 3; at < pixels.data.length; at += 4) if (pixels.data[at] < 255) { clear = true; pixels.data[at] = 255 }
    if (!clear) return image
    const canvas = new OffscreenCanvas(width, height)
    canvas.getContext('2d')!.putImageData(pixels, 0, 0)
    return canvas
  } catch { return null } finally { gl?.getExtension('WEBGL_lose_context')?.loseContext() }
}
