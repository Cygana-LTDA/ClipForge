---
name: clipforge-vertical-pilot
description: Executa, verifica ou retoma o piloto de edição vertical do Marco 0C pela API ASP.NET isolada e compara dois renders FFmpeg com um corte de referência sintético.
metadata:
  version: "1.0.0"
---

# Piloto vertical do ClipForge

Use esta Skill para reproduzir o Marco 0C. As ferramentas prototipadas, o resultado aceito e o gate de saída estão em [references/pilot-gate.md](references/pilot-gate.md). O host usa `127.0.0.1` e trabalha com fixtures próprias geradas localmente em `artifacts/milestone-0c/`. Use somente essa sandbox. Projetos reais, integração com fornecedores de stock e publicação pertencem a outros fluxos.

## Executar ou retomar no Windows

Use .NET 10, Python 3.12, FFmpeg com `libx264` e `drawtext`, ffprobe e uma voz local inglesa do Windows SAPI. Na raiz do repo:

```powershell
dotnet build skills/clipforge-vertical-pilot/pilot/ClipForge.VerticalPilot.csproj -c Release
python skills/clipforge-vertical-pilot/scripts/review.py
```

O segundo comando inicia e encerra o host, cria os insumos quando necessário, edita, renderiza e valida as saídas. Se a porta `5297` estiver ocupada, use `--port` com uma porta de loopback disponível. Para só materializar a fixture, execute `python skills/clipforge-vertical-pilot/scripts/fixture.py`. Para inspecionar resultados existentes, leia `review.json` e os manifestos sob `outputs/<revisionId>/` antes de repetir o experimento.

## Operações do host do piloto

Todas as rotas têm prefixo `/api/vertical-pilot`. `GET /fixture` retorna a revisão SHA-256 da transcrição e a proveniência dos insumos. `POST /revisions` recebe dois trechos, os índices de palavra inclusivos de cada trecho e keyframes em frames relativos, com escala e posição normalizada. O B-roll e o gráfico usam intervalos de frames no corte. A música usa ganho de `0.05` a `0.8`. O pedido de exemplo é gerado em `artifacts/milestone-0c/edit-request.json` pelo teste.

`GET /revisions/{id}` verifica o hash e retorna a revisão. `PUT /revisions/{id}/shots/{shotId}` recebe apenas a edição do trecho indicado e cria uma revisão derivada. `POST /revisions/{id}/outputs` materializa preview, final e folha de contato para a revisão exata. `GET /revisions/{id}/outputs/{file}` serve os artefatos listados no manifesto. Repetir um comando idêntico reutiliza a revisão por SHA-256. A renderização publica a pasta completa ao terminar. Caso o host seja interrompido antes, reinicie e solicite novamente as saídas da mesma revisão.

## Validação e revisão

- Confira recusa de revisão de transcrição incompatível, timestamps externos, keyframes repetidos, ID de trecho desconhecido e arquivos fora da lista de saídas.
- Valide a revisão original e a derivada, readback após reinício, identidade dos arquivos e reuso após reenvio. O teste compara a revisão derivada com a original e confere que apenas o enquadramento solicitado mudou.
- Abra `reference.mp4`, `final.mp4` e `contact-sheet.png` para conferir ordem, B-roll, enquadramento, grafismo, legenda e áudio. A comparação automatizada usa uma composição independente e mede sincronismo, mudança de enquadramento, ganho musical e desvio visual. Os timings de API e FFmpeg são tempos de máquina. Registre separadamente o tempo de edição ativa, intervenções e observações de quem revisar o corte.
- Ao encerrar, informe o ID das revisões, os artefatos e o resultado de cada verificação. Preserve saídas válidas se uma etapa falhar. Pexels e Pixabay requerem credenciais para pesquisa autenticada. O piloto usa B-roll desenhado localmente com origem, licença, autorização e hash no manifesto.
