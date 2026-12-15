/** Appearance orders of a sprite swarm (no geometry import: manifests use it). */
export const SWARM_ORDERS = ['sweep', 'random'] as const;
export type SwarmOrder = (typeof SWARM_ORDERS)[number];
