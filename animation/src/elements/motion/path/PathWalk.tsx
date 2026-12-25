import { useMemo } from 'react';
import { nodeShare, resolvePath } from '../../../time/path.ts';
import { Travel } from '../../shared/Travel.tsx';
import { useTracks } from '../../shared/tracks.ts';
import { walkOf } from '../../shared/walk.ts';
import type { PathProps } from './manifest.ts';

/** motion.path v1. */
export function PathWalk({ props }: { props: PathProps }) {
  const { read, frame } = useTracks();
  const path = useMemo(() => {
    const { path: found, issues } = resolvePath(props.path);
    if (!found) throw new Error(`runtime.render_failed: ${issues.map((issue) => issue.message).join(' ')}`);
    return found;
  }, [props.path]);
  return <Travel walk={walkOf(path, read(props.progress, 'progress', (id) => nodeShare(path, id)))} props={props} frame={frame} />;
}

PathWalk.hosts = (props: PathProps) => props.layers.map((layer) => layer.content);
