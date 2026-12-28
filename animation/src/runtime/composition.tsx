/**
 * <Composition>: draws one frame of a resolved composition.
 *
 * Rules (docs/index.html#animacao-runtime):
 * - only the active scene (startFrame <= frame < endFrame) is mounted, keyed by
 *   scene id so a scene change remounts from scratch (hard cut, no leaked DOM);
 *   while it enters with a transition, the previous scene is mounted with it, on
 *   its last frame (transitions.ts);
 * - a template receives frame - scene.startFrame;
 * - a layer receives the frame relative to its own start and is drawn only in
 *   layer.startFrame <= sceneFrame < layer.endFrame, in ascending z (ties keep
 *   the array order); a layer named by a host on screen is drawn inside the host
 *   instead (hosted-layers.tsx);
 * - templates and elements come from the `components` registry, which is code
 *   compiled into the bundle; the composition only names them.
 *
 * The layout unit is a CSS px of the document's format, 1080 × 1920 or 1920 × 1080 (screen.tsx); the draft profile
 * scales the whole page with deviceScaleFactor, never the composition.
 */

import type { ComponentType, CSSProperties, ReactNode } from 'react';
import { isLayered, type LayeredScene, type ResolvedComposition, type ResolvedLayer, type ResolvedScene, type ResolvedTemplateScene } from '../composition/types.ts';
import { DataSeriesProvider } from './data.tsx';
import { EnvironmentProvider, SurfaceProvider, type RenderEnvironment } from './environment.tsx';
import { FrameProvider, HeldProvider, LayerProvider, SceneProvider } from './frame-context.tsx';
import type { SurfaceName } from '../brand/types.ts';
import { HostingProvider, type HostsLayers, type LayerClock } from './hosted-layers.tsx';
import { ScreenProvider } from './screen.tsx';
import { isAnimated, supportsTransition, transitionSides } from './transitions.ts';
import { NarrationWordsProvider } from './words.tsx';

/** A template or element component: receives its resolved props (defaults applied). */
export type CatalogComponent<P = any> = ComponentType<{ props: P }> & {
  hosts?: HostsLayers<P>;
  /** Declared by a ground: the surface the other layers of the scene are drawn on (brand/surfaces.ts). */
  surface?: (props: P) => SurfaceName;
};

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
export function visibleLayers(scene: LayeredScene, sceneFrame: number): ResolvedLayer[] {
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
      {isLayered(scene) && <Layers scene={scene} frame={frame} fps={fps} components={components} />}
    </div>
  );
}

function LayersScene({ scene, ...shared }: LayersProps) {
  return (
    <div data-cf-scene={scene.id} data-cf-local-frame={shared.frame - scene.startFrame} style={FILL}>
      <Layers scene={scene} {...shared} />
    </div>
  );
}

interface LayersProps {
  scene: LayeredScene;
  frame: number;
  fps: number;
  components: ComponentRegistry;
}

/** Over a template, `z` orders the layers among themselves: the template is always under them. */
function Layers({ scene, frame, fps, components }: LayersProps) {
  const sceneFrame = frame - scene.startFrame;
  const visible = visibleLayers(scene, sceneFrame);
  const hosted = new Set(visible.flatMap((layer) => hostedIds(layer, components)));
  refuseHostCycles(visible, components);
  // The topmost ground decides, and only while it is on screen.
  const surface = visible.filter((layer) => !hosted.has(layer.id.toLowerCase())).reduce<SurfaceName>((name, layer) => surfaceOf(layer, components) ?? name, 'dark');
  const layerProps = { scene, sceneFrame, absoluteFrame: frame, fps, components, surface };
  return visible.filter((layer) => !hosted.has(layer.id.toLowerCase())).map((layer) => <LayerView key={layer.id} layer={layer} {...layerProps} />);
}

/** Ids (lowercase) of the layers a layer draws inside itself. */
function hostedIds(layer: ResolvedLayer, components: ComponentRegistry): string[] {
  const hosts = components.elements[`${layer.element.id}@${layer.element.version}`]?.hosts;
  return hosts ? hosts(layer.props).flatMap((id) => (id === undefined ? [] : [id.toLowerCase()])) : [];
}

function surfaceOf(layer: ResolvedLayer, components: ComponentRegistry): SurfaceName | undefined {
  return components.elements[`${layer.element.id}@${layer.element.version}`]?.surface?.(layer.props);
}

/** Two hosts that name each other would both vanish from the frame, with no error: refuse them by name. */
function refuseHostCycles(visible: readonly ResolvedLayer[], components: ComponentRegistry): void {
  const byId = new Map(visible.map((layer) => [layer.id.toLowerCase(), layer]));
  const walk = (id: string, chain: readonly string[]): void => {
    if (chain.includes(id)) throw new Error(`runtime.render_failed: a camada ${id} hospeda a si mesma`);
    const layer = byId.get(id);
    if (layer) for (const inner of hostedIds(layer, components)) walk(inner, [...chain, id]);
  };
  for (const id of byId.keys()) walk(id, []);
}

interface LayerViewProps {
  layer: ResolvedLayer;
  scene: LayeredScene;
  sceneFrame: number;
  absoluteFrame: number;
  fps: number;
  components: ComponentRegistry;
  surface: SurfaceName;
}

function LayerView({ layer, ...shared }: LayerViewProps) {
  const { scene, sceneFrame, absoluteFrame, fps, components, surface } = shared;
  const Component = components.elements[`${layer.element.id}@${layer.element.version}`];
  if (!Component) throw missing('elemento', layer.element.id, layer.element.version);
  const layerFrame = sceneFrame - layer.startFrame;
  let body: ReactNode = <Component props={layer.props} />;
  if (Component.hosts) {
    const draw = (id: string, on?: SurfaceName, clock?: LayerClock) => {
      const inner = scene.layers.find((candidate) => candidate.id.toLowerCase() === id.toLowerCase());
      if (!inner) throw new Error(`runtime.render_failed: a camada ${layer.id} aponta para ${id}, que não está na cena`);
      const own = clock ? clock(sceneFrame - inner.startFrame) : sceneFrame - inner.startFrame;
      if (own === null) return null;
      // Both frames move together: what is counted from the start of a layer (a word, a cue) stays where it is.
      const at = inner.startFrame + own;
      const time = { sceneFrame: at, absoluteFrame: absoluteFrame - sceneFrame + at };
      return inner.startFrame <= at && at < inner.endFrame ? <LayerView key={inner.id} layer={inner} {...shared} {...time} surface={on ?? surface} /> : null;
    };
    body = <HostingProvider draw={draw}>{body}</HostingProvider>;
  }
  return (
    <div data-cf-layer={layer.id} data-cf-local-frame={layerFrame} style={LAYER_STYLE}>
      <FrameProvider frame={layerFrame} durationInFrames={layer.endFrame - layer.startFrame} absoluteFrame={absoluteFrame} fps={fps}>
        <LayerProvider layer={layer}>
          <SurfaceProvider name={surfaceOf(layer, components) ?? surface}>{body}</SurfaceProvider>
        </LayerProvider>
      </FrameProvider>
    </div>
  );
}

interface SceneViewProps {
  scene: ResolvedScene;
  frame: number;
  fps: number;
  videoFrames: number;
  components: ComponentRegistry;
}

function SceneView({ scene, frame, fps, videoFrames, components }: SceneViewProps) {
  return (
    <SceneProvider scene={scene} videoFrames={videoFrames}>
      {scene.kind === 'template' ? (
        <TemplateScene scene={scene} frame={frame} fps={fps} components={components} />
      ) : (
        <LayersScene scene={scene} frame={frame} fps={fps} components={components} />
      )}
    </SceneProvider>
  );
}

/**
 * Scenes of a composition that has some transition. Every scene gets the same wrapper, keyed by its id, inside and
 * outside the transitions: the outgoing scene stays mounted when the next one comes in (its images are not decoded
 * again) and the incoming one stays when the transition ends. A composition with cuts only never comes through here,
 * so its DOM is the one it had before transitions existed.
 */
function CrossingScenes({ composition, scene, frame, components }: { composition: ResolvedComposition; scene: ResolvedScene; frame: number; components: ComponentRegistry }) {
  const { fps, width, height, durationFrames } = composition;
  const sides = transitionSides(scene.transition, frame - scene.startFrame, width, height);
  const previous = sides ? composition.scenes[composition.scenes.indexOf(scene) - 1] : undefined;
  if (sides && !previous) throw new Error('runtime.composition_unsupported: a primeira cena não tem de onde vir');
  const side = (which: ResolvedScene, at: number, held: boolean, style: CSSProperties | undefined) => (
    <div key={which.id} style={{ ...FILL, ...style }}>
      <HeldProvider held={held}>
        <SceneView scene={which} frame={at} fps={fps} videoFrames={durationFrames} components={components} />
      </HeldProvider>
    </div>
  );
  return (
    <div data-cf-transition={sides ? scene.transition.kind : undefined} style={{ ...FILL, ...sides?.stage }}>
      {previous && side(previous, previous.endFrame - 1, true, sides?.outgoing)}
      {side(scene, frame, false, sides?.incoming)}
    </div>
  );
}

export function Composition({ composition, frame, environment, components }: CompositionProps) {
  const scene = findActiveScene(composition, frame);
  let content: ReactNode = null;
  if (scene) {
    content = composition.scenes.some((item) => isAnimated(item.transition)) ? (
      <CrossingScenes composition={composition} scene={scene} frame={frame} components={components} />
    ) : (
      <SceneView key={scene.id} scene={scene} frame={frame} fps={composition.fps} videoFrames={composition.durationFrames} components={components} />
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
          <NarrationWordsProvider words={composition.words}>
            <ScreenProvider width={composition.width} height={composition.height}>
              {content}
            </ScreenProvider>
          </NarrationWordsProvider>
        </DataSeriesProvider>
      </div>
    </EnvironmentProvider>
  );
}

/** Throws when the registry or brand cannot draw the composition (used before mounting). */
export function assertSupported(composition: ResolvedComposition, components: ComponentRegistry, colors: Readonly<Record<string, string>> | undefined): void {
  if (!colors) throw new Error(`runtime.composition_unsupported: marca "${composition.brand}" não existe neste bundle`);
  for (const scene of composition.scenes) {
    if (scene.kind === 'template' && !components.templates[`${scene.template.id}@${scene.template.version}`]) {
      throw missing('template', scene.template.id, scene.template.version);
    }
    for (const layer of scene.layers ?? []) {
      if (!components.elements[`${layer.element.id}@${layer.element.version}`]) {
        throw missing('elemento', layer.element.id, layer.element.version);
      }
    }
    if (!supportsTransition(scene.transition.kind)) {
      throw new Error(`runtime.composition_unsupported: transição ${scene.transition.kind}`);
    }
  }
}
