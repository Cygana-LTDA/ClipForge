# Pré-requisitos do anúncio vertical

O índice da Skill ([SKILL.md](../SKILL.md#pré-requisitos)) lista o essencial; aqui está o detalhe de cada ferramenta.

- **Python:** `.venv` do ClipForge (numpy e faster-whisper `medium`, já em cache).
- **Detector de rosto (opcional):** com `opencv-python-headless` no `.venv`, o `face.py`, as tiras do `takes.py` e do `speakers.py --gaze` e a conferência legenda × rosto usam o Haar frontal que vem no próprio pacote (`cv2.data.haarcascades`, nada é baixado). Sem ele, fica a heurística de cor de pele, que erra com braço, madeira e luz âmbar, e o primeiro uso avisa uma vez. Instale só com o ok do usuário: `& .venv\Scripts\python.exe -m pip install opencv-python-headless`. `CLIPFORGE_FACE_DETECTOR=skin` força a heurística; `=haar` faz a falta do OpenCV virar erro.
- **FFmpeg e ffprobe:** precisam estar no PATH.
- **Navegador:** Chrome ou Edge instalado. Se estiverem em outro caminho, defina `CHROME_PATH`.
- **Renderizador:** uma vez por máquina, rode `npm install --prefix skills/clipforge-vertical-ad/renderer`. Ele instala o `puppeteer-core` fixado e não baixa navegador. Numa worktree do Git, que não tem `node_modules`, o `build.py` (inclusive a gravação da fonte `site`), o `preview.py` e o `safearea.py` usam sozinhos o da checkout principal (pelo `NODE_PATH`), desde que o `package-lock.json` das duas seja idêntico; não crie junção para ele.
- **Recorte (só para `takes[].layers` com `matte` e capa com `cutout`):** o modelo RVM `rvm_mobilenetv3_fp32.onnx` em `artifacts/vertical-ad/_models/rvm/` (ou `CLIPFORGE_RVM_MODEL`). O RVM é GPL-3.0 e o modelo nunca vai para o Git. Se faltar, `scripts/matte.py --download` baixa a release oficial e confere o SHA-256. Recorte de um trecho: `matte.py <bruto> --start S --end E --out <pasta>` (cache compartilhado, aquecimento que para nos cortes de pausa do iPhone); de uma foto, inclusive HEIC: `matte.py --still <foto> --out recorte.png`. Na CPU, ~0,5 s por quadro 1080×1920.
- **Kit de marca:** precisa existir em `brands/<marca>/` (`brand.json`, logos SVG, fonte com licença). Se não existir, crie a partir do manual da marca e confirme as cores com o usuário. Nunca use a paleta da Lotus no lugar da do cliente.

Trabalhe numa pasta em `artifacts/vertical-ad/<slug>/` (ignorada pelo Git). Rode os comandos a partir da raiz do repositório.
