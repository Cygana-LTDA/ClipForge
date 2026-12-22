/**
 * <Composition>: draws one frame of a resolved composition.
 *
 * Rules (docs/index.html#animacao-runtime):
 * - only the active scene (startFrame <= frame < endFrame) is mounted, keyed by
 *   scene id so a scene change remounts from scratch (hard cut, no leaked DOM);
 * - a template receives frame - scene.startFrame;
 * - a layer receives the frame relative to its own start and is drawn only in
 *   layer.startFrame <= sceneFrame < layer.endFrame, in ascending z (ties keep
 *   the array order);
 * - templates and elements come from the `components` registry, which is code
 *   compiled into the bundle; the composition only names them.
 *
 * The layout unit is always 1080 × 1920 CSS px; the draft profile scales the
 * whole page with deviceScaleFactor, never the composition.
 */

import type { ComponentType, CSSProperties, ReactNode } from 'react';
import type { ResolvedComposition, ResolvedLayer, ResolvedLayersScene, ResolvedScene, ResolvedTemplateScene } from '../composition/types.ts';
import { DataSeriesProvider } from './data.tsx';
import { EnvironmentProvider, type RenderEnvironment } from './environment.tsx';
import { FrameProvider, SceneProvider } from './frame-context.tsx';
import { NarrationWordsProvider } from './words.tsx';

/** A template or element component: receives its resolved props (defaults applied). */
export type CatalogComponent<P = any> = ComponentType<{ props: P }>;

export interface ComponentRegistry {
  /** Keyed by `${id}@${version}`. */
  templates: Readonly<Record<string, CatalogComponent>>;
  elements: Readonly<Record<string, CatalogComponent>>;
}

export interface CompositionProps {
  composition: ResolvedComposition;
  /** Absolute document frame, 0 <= frame < durationFrames. */
  frame: number;
  environment: RenderEnvironment;
  components: ComponentRegistry;
}

const ROOT_STYLE: CSSProperties = {
  position: 'relative',
  overflow: 'hidden',
  contain: 'strict',
};

const FILL: CSSProperties = { position: 'absolute', inset: 0 };
// Each layer is its own stacking context, so DOM order (sorted by z) decides
// painting regardless of what the element does inside.
const LAYER_STYLE: CSSProperties = { ...FILL, isolation: 'isolate' };

export function findActiveScene(composition: ResolvedComposition, frame: number): ResolvedScene | undefined {
  return composition.scenes.find((scene) => scene.startFrame <= frame && frame < scene.endFrame);
}

/** Layers visible at `sceneFrame`, in paint order (ascending z, stable). */
export function visibleLayers(scene: ResolvedLayersScene, sceneFrame: number): ResolvedLayer[] {
  return scene.layers
    .map((layer, index) => ({ layer, index }))
    .filter(({ layer }) => layer.startFrame <= sceneFrame && sceneFrame < layer.endFrame)
    .sort((a, b) => a.layer.z - b.layer.z || a.index - b.index)
    .map(({ layer }) => layer);
}

/** Missing component: the bundle was not built with this catalog entry. */
function missing(kind: string, id: string, version: number): Error {
  return new Error(`runtime.composition_unsupported: ${kind} ${id}@${version} não existe neste bundle`);
}

function TemplateScene({ scene, frame, fps, components }: { scene: ResolvedTemplateScene; frame: number; fps: number; components: ComponentRegistry }) {
  const Component = components.templates[`${scene.template.id}@${scene.template.version}`];
  if (!Component) throw missing('template', scene.template.id, scene.template.version);
  const sceneFrame = frame - scene.startFrame;
  return (
    <div data-cf-scene={scene.id} data-cf-local-frame={sceneFrame} style={FILL}>
      <FrameProvider frame={sceneFrame} durationInFrames={scene.durationFrames} absoluteFrame={frame} fps={fps}>
        <Component props={scene.props} />
      </FrameProvider>
    </div>
  );
}

function LayersScene({ scene, frame, fps, components }: { scene: ResolvedLayersScene; frame: number; fps: number; components: ComponentRegistry }) {
  const sceneFrame = frame - scene.startFrame;
  return (
    <div data-cf-scene={scene.id} data-cf-local-frame={sceneFrame} style={FILL}>
      {visibleLayers(scene, sceneFrame).map((layer) => {
        const Component = components.elements[`${layer.element.id}@${layer.element.version}`];
        if (!Component) throw missing('elemento', layer.element.id, layer.element.version);
        const layerFrame = sceneFrame - layer.startFrame;
        return (
          <div key={layer.id} data-cf-layer={layer.id} data-cf-local-frame={layerFrame} style={LAYER_STYLE}>
            <FrameProvider frame={layerFrame} durationInFrames={layer.endFrame - layer.startFrame} absoluteFrame={frame} fps={fps}>
              <Component props={layer.props} />
            </FrameProvider>
          </div>
        );
      })}
    </div>
  );
}

/**
 * Scene transitions. v1 only has `cut`: the outgoing scene is unmounted on the
 * first frame of the next one. New kinds (F2+) plug in here and must stay pure
 * functions of the frame.
 */
const transitions: Record<string, (incoming: ReactNode) => ReactNode> = {
  cut: (incoming) => incoming,
};

export function Composition({ composition, frame, environment, components }: CompositionProps) {
  const scene = findActiveScene(composition, frame);
  let content: ReactNode = null;
  if (scene) {
    const body =
      scene.kind === 'template' ? (
        <TemplateScene scene={scene} frame={frame} fps={composition.fps} components={components} />
      ) : (
        <LayersScene scene={scene} frame={frame} fps={composition.fps} components={components} />
      );
    const transition = transitions[scene.transition.kind];
    if (!transition) throw new Error(`runtime.composition_unsupported: transição ${scene.transition.kind}`);
    content = (
      <SceneProvider key={scene.id} scene={scene}>
        {transition(body)}
      </SceneProvider>
    );
  }
  return (
    <EnvironmentProvider value={environment} brand={composition.brand}>
      <div
        data-cf-root=""
        data-cf-frame={frame}
        style={{ ...ROOT_STYLE, width: composition.width, height: composition.height, background: environment.transparent ? 'transparent' : environment.colors.bg }}
      >
        {/* data[] for dataRef props and the transcript words for captions: the renderer and the
            Player get both from here, never from the host. */}
        <DataSeriesProvider series={composition.data}>
          <NarrationWordsProvider words={composition.words}>{content}</NarrationWordsProvider>
        </DataSeriesProvider>
      </div>
    </EnvironmentProvider>
  );
}

/** Throws when the registry or brand cannot draw the composition (used before mounting). */
export function assertSupported(composition: ResolvedComposition, components: ComponentRegistry, colors: Readonly<Record<string, string>> | undefined): void {
  if (!colors) throw new Error(`runtime.composition_unsupported: marca "${composition.brand}" não existe neste bundle`);
  for (const scene of composition.scenes) {
    if (scene.kind === 'template') {
      if (!components.templates[`${scene.template.id}@${scene.template.version}`]) {
        throw missing('template', scene.template.id, scene.template.version);
      }
    } else {
      for (const layer of scene.layers) {
        if (!components.elements[`${layer.element.id}@${layer.element.version}`]) {
          throw missing('elemento', layer.element.id, layer.element.version);
        }
      }
    }
    if (!transitions[scene.transition.kind]) {
      throw new Error(`runtime.composition_unsupported: transição ${scene.transition.kind}`);
    }
  }
}
