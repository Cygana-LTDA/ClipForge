import { useEnvironment } from '../../runtime/environment.tsx';

const HEX = /^#[0-9a-fA-F]{6}$/;

/**
 * Resolver for color props whose count varies (a list of highlights, the
 * steps of a template): `useColor` is a hook and cannot run once per list
 * item, so this reads the environment once and resolves any number of values.
 * Same rule as `useColor`: #RRGGBB or a brand token; an unknown token throws,
 * since the document was not validated.
 */
export function useColorResolver(): (value: string) => string {
  const { colors } = useEnvironment();
  return (value) => {
    if (HEX.test(value)) return value;
    const color = colors[value];
    if (color === undefined) throw new Error(`runtime.render_failed: token de cor "${value}" fora da marca`);
    return color;
  };
}
