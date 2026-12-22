/** A prop that names another layer of the same scene (src/runtime/hosted-layers.tsx). */
export function layerRefField(label: string, required = true) {
  return {
    type: 'layerRef',
    required,
    label,
    description: 'Id de outra camada da mesma cena. Enquanto este elemento está na tela, ela é desenhada dentro dele, com o tempo dela.',
  } as const;
}
