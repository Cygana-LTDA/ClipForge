const TYPED = 'textarea, input:not([type="checkbox"], [type="radio"], [type="range"], [type="color"], [type="file"])'

/** The field takes text, so a key pressed in it is what the person writes, and Ctrl+Z in it is the browser's. */
export const isTyped = (element: Element | null) => !!element?.matches(TYPED)
