# voices/

Referências de voz do usuário para a narração clonada. **Esta pasta é ignorada
pelo Git** (`.gitignore`: `/voices/*`, só este README é versionado): a voz do
usuário nunca é commitada nem enviada ao GitHub.

Estrutura lida pela API quando `Narration:Gpu:CloneReferenceWav` e
`Narration:Gpu:CloneReferenceText` não estão configurados (a configuração,
quando existe, sempre vence):

```
voices/
  pt-BR/
    clone-reference.24k.wav   WAV 24 kHz mono da referência
    clone-reference.txt       transcrição exata da referência, UTF-8
```

A transcrição faz parte da identidade da voz: espaços e quebras de linha nas
pontas são ignorados, mas qualquer outra mudança cria outra voz. Trocar o WAV
ou o texto exige um perfil de voz novo.

Os pesos dos modelos e o venv da narração (~20 GB) não ficam aqui: ficam em
`%USERPROFILE%\.cache\clipforge\`, fora do repositório, porque o repositório
está dentro do OneDrive. Veja "Configuração da narração nesta máquina" no
`README.md` da raiz.
