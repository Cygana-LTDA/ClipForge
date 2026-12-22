/** Schema of a prop that names another layer of the same scene (src/runtime/hosted-layers.tsx). */
export function layerRefField(label: string, required = true) {
  return {
    type: 'text',
    required,
    minChars: 36,
    maxChars: 36,
    maxLines: 1,
    label,
    description: 'Id de outra camada da mesma cena. Enquanto este elemento está na tela, ela é desenhada dentro dele, com o tempo dela.',
  } as const;
}
