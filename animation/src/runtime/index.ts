// Frame runtime: what templates/elements use (useFrame, Sequence, hooks) and
// what hosts use (Composition for the Player, installBrowserRuntime for the
// renderer bundle).
export * from './contract.ts';
export { FrameProvider, SceneProvider, Sequence, useFrame, useFrameInfo, useScene } from './frame-context.tsx';
export { transitionSides } from './transitions.ts';
export type { FrameInfo, FrameProviderProps, SequenceProps } from './frame-context.tsx';
export { EnvironmentProvider, useAssetUrl, useBrand, useBrandMotion, useColor, useEnvironment, useFontFamily, useSurface } from './environment.tsx';
export type { RenderEnvironment } from './environment.tsx';
export { DataSeriesProvider, useDataSeries, useOptionalDataSeries } from './data.tsx';
export { HostedLayer } from './hosted-layers.tsx';
export type { HostsLayers } from './hosted-layers.tsx';
export { ScreenProvider, useScreen } from './screen.tsx';
export type { Screen } from './screen.tsx';
export { NarrationWordsProvider, useNarrationWords } from './words.tsx';
export { Composition, assertSupported, findActiveScene, visibleLayers } from './composition.tsx';
export type { CatalogComponent, ComponentRegistry, CompositionProps } from './composition.tsx';
export { createSeekController } from './seek.ts';
export type { SeekableAdapter, SeekController, SeekControllerOptions } from './seek.ts';
export { createLottieAdapter, createWaapiAdapter, LOCAL_FRAME_ATTRIBUTE } from './adapters.ts';
export { createRuntime, readBoot } from './lifecycle.ts';
export type { RuntimeHost } from './lifecycle.ts';
export { environmentFromBoot, installBrowserRuntime } from './browser.tsx';
export type { BrowserRuntimeOptions } from './browser.tsx';
export { OBJECT_MARK_ATTRIBUTES, objectMark } from './object-marks.ts';
export type { ObjectMark } from './object-marks.ts';
export { TEXT_MARK_ATTRIBUTES, TEXT_ROLES, joinPointer, pointerSegment, textMark } from './text-marks.ts';
export type { TextMark, TextMarkAttributes, TextRole } from './text-marks.ts';
