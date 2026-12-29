/**
 * Takes the recording to a moment, as its own bar does: an expression for `page.evaluate`. The stage opens on the edited video, which follows the
 * timeline and not the element, so «Original» is pressed first.
 */
export const recordingAt = (seconds: number) => `(async () => {
  const original = [...document.querySelectorAll('.stage-views button')].find(button => button.textContent === 'Original')
  if (original?.getAttribute('aria-pressed') === 'false') { original.click(); await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))) }
  const video = document.querySelector('.stage-source video'); video.currentTime = ${seconds}; video.dispatchEvent(new Event('seeked'))
})()`
