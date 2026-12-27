// The video formats every module shares (docs/index.html#contratos, `clipforge.frame-format`). One table for all the
// TypeScript, in the animation package. By relative path and not by `@clipforge/animation`: that entry brings the whole
// engine to the page, and the tests of this folder run on Node, which does not know the alias.
export * from '../../../animation/src/frame-formats.ts'
