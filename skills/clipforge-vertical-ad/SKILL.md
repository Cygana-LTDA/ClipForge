---
name: clipforge-vertical-ad
description: Edita anúncios verticais 9:16 de clientes da Lotus no padrão aprovado do IRISAC 003 (só a fala do apresentador, legenda de 1 a 3 palavras com palavra-chave em pílula, elementos de interface animados, glitch de marca, trilha licenciada com abaixamento e tela final). Use quando o usuário pedir para editar, refazer ou montar um vídeo/anúncio vertical a partir de um bruto gravado com apresentador e roteiro; não use para cortes automáticos de candidatos do ClipForge, para publicar ou para escolher música sem licença confirmada.
metadata:
  version: "1.0.0"
  contract: "clipforge.vertical-ad-edit/v1"
---

# Anúncio vertical no padrão Lotus

O fluxo foi validado no anúncio IRISAC "Quem responde no sábado?" (`examples/irisac-003/`). O usuário aprovou o resultado em 30/11/2026 e pediu que os próximos vídeos sigam o mesmo esquema. O vídeo inteiro é descrito por um `edit.json` e por um `timeline.js`. Os scripts geram base, áudio, legenda, UI e composição a partir deles, sem passar pelo banco do ClipForge.

Antes de começar, leia [references/style.md](references/style.md) (o padrão visual e sonoro) e [references/pitfalls.md](references/pitfalls.md) (erros que já custaram uma refação). Use [references/edit-json.md](references/edit-json.md) ao escrever o `edit.json` e [references/plan-template.md](references/plan-template.md) para o plano.

## Pré-requisitos

- **Python:** `.venv` do ClipForge (numpy e faster-whisper `medium`, já em cache).
- **FFmpeg e ffprobe:** precisam estar no PATH.
- **Navegador:** Chrome ou Edge instalado. Se estiverem em outro caminho, defina `CHROME_PATH`.
- **Renderizador:** uma vez por máquina, rode `npm install --prefix skills/clipforge-vertical-ad/renderer`. Ele instala o `puppeteer-core` fixado e não baixa navegador.
- **Kit de marca:** precisa existir em `brands/<marca>/` (`brand.json`, logos SVG, fonte com licença). Se não existir, crie a partir do manual da marca e confirme as cores com o usuário. Nunca use a paleta da Lotus no lugar da do cliente.

Trabalhe numa pasta em `artifacts/vertical-ad/<slug>/` (ignorada pelo Git). Rode os comandos a partir da raiz do repositório.

## Fluxo

1. **Material.** Localize o bruto, o roteiro e a referência visual. Se houver um projeto no ClipForge, use a transcrição dele só como pista: ela usa VAD e pode ter perdido a fala do apresentador.
2. **Quem fala.** Rode o mapa de vozes. O apresentador usa lapela e fica perto de −20 dB; quem dita fora de quadro fica perto de −32 dB. Só o apresentador entra no vídeo.
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/speakers.py "<bruto>" --work artifacts/vertical-ad/<slug> --hotwords "<marca> <termos>"
   ```
3. **Escolha dos trechos.** Para cada frase do roteiro, escolha uma fala do apresentador completa, olhando para a câmera e que termine em fim de frase. Confira palavras, bordas, margens e olhar:
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/takes.py "<bruto>" --work artifacts/vertical-ad/<slug> 59.5:64.5 82.3:86.2
   ```
   Abra as tiras em `gaze/`. Se o apresentador não gravou uma frase do roteiro, use a versão que ele falou e avise o usuário; nunca use o ditado. A legenda segue a fala real.
4. **Plano para aprovação.** Monte a tabela de [references/plan-template.md](references/plan-template.md) com tempo, fala, legenda, elemento visual, efeito sonoro e cor. Diga o que falta (trilha, fonte, dados) e **espere a aprovação do usuário antes de renderizar**.
5. **Trilha.** Ofereça até três faixas populares do Pixabay sem o selo "Content ID Registered" e deixe o usuário escolher. Pergunte antes de baixar. Guarde a faixa e uma nota de licença em `Clips\_trilhas\`. Sem licença confirmada, não há trilha. Se o usuário preferir pôr a música depois, no app de publicação, omita `music` no `edit.json`: o vídeo sai só com voz e efeitos.
6. **`edit.json` e `timeline.js`.** Copie `examples/irisac-003/` e ajuste:
   - **trechos:** com o texto verificado, `|` para quebrar a legenda e `*` para marcar a palavra-chave;
   - **zoom por trecho**, **virada da trilha** e **efeitos sonoros** ancorados em palavras;
   - **`CONTENT`:** os textos fictícios da interface;
   - **coreografia:** os momentos, ancorados com `word('R1','recado')`.
7. **Build.**
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/build.py <edit.json> --work artifacts/vertical-ad/<slug>
   ```
   Etapas: `words`, `overlay`, `base`, `audio`, `frames` (~4 min, 4 processos) e `compose`. Para refazer só uma parte, use `--stages words,overlay,frames,compose`, por exemplo depois de editar o `timeline.js`. A saída nunca é sobrescrita sem `--overwrite`.
8. **Revisão como espectador.**
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/review.py <edit.json> --work artifacts/vertical-ad/<slug> --reference "<referência.mp4>" --compare 2.5:7.0,16.0:12.0
   ```
   Abra `review/sheet.png` (áreas do Reels em vermelho), `review/cuts.png` (viradas de cabeça e saltos nos cortes) e `review/compare.png`. A retranscrição da voz final precisa bater com os textos aprovados. Itere até a revisão passar. Para quadros isolados, renderize com `renderer/frames.js --from N --to N`.
9. **Entrega.** Gere um MP4 com número novo em `Clips\<Projeto>\` (`NNN - Título.mp4`) e a capa, sem sobrescrever nada. Escreva uma nota curta com o que funcionou e o que deveria virar recurso do ClipForge. Relate os testes feitos e o que não foi verificado (por exemplo: áudio medido, não ouvido).

## Limites

- Não publique, não envie e não impulsione nada. A aprovação do vídeo não autoriza publicação.
- Não apague, mova ou sobrescreva arquivos em `data/`, `Clips/`, `videos/` ou `pacotes/`. As entregas usam nomes novos.
- Não faça commit sem pedido explícito.
- Dados da interface são sempre fictícios e identificados ("Simulação · dados fictícios").
- Use só o logo, as cores e a fonte do manual do cliente. Use só música com licença confirmada pelo usuário. Os efeitos sonoros são sintetizados por `sfx.py`.
- O fluxo roda fora do ClipForge. Ele não grava no SQLite nem altera transcrições ou revisões do app.
