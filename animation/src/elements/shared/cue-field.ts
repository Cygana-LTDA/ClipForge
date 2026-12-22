/** In its own file, without JSX: the Node build script imports the manifests that use it. */
/** Schema of the `cueWords` prop that goes with `useCues` (gesture.tsx). */
export function cueWordsField(max: number, what: string) {
  return {
    type: 'list',
    required: false,
    min: 0,
    max,
    of: { type: 'integer', min: 0, max: 99999 },
    label: 'Palavras da narração (índices)',
    description: `Índice da palavra da transcrição em que cada ${what} entra, um por ${what}. Sem valor, o ritmo fixo.`,
  } as const;
}
