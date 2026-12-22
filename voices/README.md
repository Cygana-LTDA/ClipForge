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

## Base de referência (gravação)

A gravação que alimenta a escolha da referência fica ao lado, também só nesta
máquina. O roteiro (o que ler e o nome de cada arquivo) é gerado por
`python -m worker.narration.voicebase roteiro`; o fluxo está em
`skills/clipforge-narration-producer/references/voice-base.md`.

```
voices/
  pt-BR/
    roteiro/         roteiro.md, roteiro.json, pronuncia.csv, avaliacao-documento.json, textos/
    ruido-de-sala/   sessao-<n>.wav: 30 s de silêncio no começo de cada sessão
    ancoras/         sessao-<n>.wav: a mesma frase em todas as sessões
    referencias/     <estilo>-v1.wav: os textos contínuos de 15 a 20 s
    amostras/        <estilo>/<nn>.wav e <nn>-forte.wav
    teste/           <estilo>-<nn>.wav (e -2.wav): reservadas, nunca viram referência
    respiracoes/     <nn>.wav
    manifesto.json   SHA-256, níveis, avisos, cópias e revisão do texto (voicebase prepare e review)
    preparado/       <variante>/...: cópias 24 kHz cortadas por regra
    avaliacao/       <data>-<candidata>/: relatórios da medição; cegas/: painéis de audição e chaves
```

Os originais são WAV de 48 kHz, 24 bits, mono, sem processamento, e não são
alterados por nenhum comando: o que se corta ou converte vira cópia nova.

## Pesos e venv

Os pesos dos modelos e o venv da narração (~20 GB) não ficam aqui: ficam em
`%USERPROFILE%\.cache\clipforge\`, fora do repositório, porque o repositório
está dentro do OneDrive. Veja "Configuração da narração nesta máquina" no
`README.md` da raiz.
