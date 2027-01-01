# Como achar uma rota da API

A própria API diz para que serve cada rota, o que ela recebe e o que responde. As Skills não repetem isso: elas dizem a ordem do
trabalho, quando escolher um caminho ou outro, o que precisa de aprovação e as armadilhas. Procure a rota aqui, na hora, e leia só ela.

Base: `http://127.0.0.1:5187`. Com mais de um ClipForge aberto, confira a porta antes de gravar.

## Com a API desligada, ou para procurar

O registro das rotas está no repositório e tem uns 45 mil tokens: nunca o leia inteiro. Na raiz, no PowerShell:

```powershell
$rotas = "backend/tests/ClipForge.Api.Tests/Fixtures/api-routes.txt"
# as rotas de uma área, com uma frase cada
Select-String $rotas -Pattern '^/api/motion' -Context 0,1 | ForEach-Object { $_.Line; $_.Context.PostContext }
# pela palavra, quando não sabe a área
Select-String $rotas -Pattern 'para que serve:.*trilha' -Context 1,0 | ForEach-Object { $_.Context.PreContext; $_.Line }
# uma rota inteira
Select-String $rotas -Pattern '^/api/projects/{id:guid}/clips POST$' -Context 0,12 | ForEach-Object { $_.Line; $_.Context.PostContext }
# os campos dos tipos que ela cita
Select-String $rotas -Pattern '^(CreateClipRequest|ClipAppearance) ' | ForEach-Object Line
```

Noutro terminal é o mesmo com `grep -A1 '^/api/motion'` no arquivo.

| No registro | Quer dizer |
|---|---|
| `corpo`, `lê` | o JSON que a rota recebe |
| `consulta` | o que vai depois do `?` do endereço |
| `usa` | respostas que várias rotas dividem; estão em «ajudantes», no mesmo arquivo |
| `string?` | pode ser nulo |
| `obrigatório` | sem o campo, o pedido é recusado |
| `às vezes` | o campo só aparece quando tem valor |
| `e mais nada` | um campo a mais é recusado |

**O que ele não diz:** cabeçalho pedido, como `Idempotency-Key`; nome do campo num formulário de envio de arquivo; valores aceitos, limites
e padrões; e o corpo de uma rota sem `corpo` nem `lê`. Isso está na Skill do assunto ou na frase do erro, que diz o que faltou.

## Com a API ligada

`GET /openapi/v1.json` traz a mesma frase. Sobre o corpo e a resposta, o registro diz mais. Peça uma rota só:

```powershell
$api = Invoke-RestMethod http://127.0.0.1:5187/openapi/v1.json
$api.paths.'/api/clips/{id}/render'.post | ConvertTo-Json -Depth 6
```

Ela vale para o programa que está aberto; o registro, para este código. Se os dois discordarem, o ClipForge aberto é de outra versão:
siga o que ele responde e conte ao usuário.

## Quando a resposta é um erro

Todo erro traz `code`, fixo, e `error`, uma frase em português; `hint` diz o que fazer, e `issues` lista os problemas. Corrija por eles e
mostre a frase ao usuário. O formato, e o que vale para todas as rotas: `docs/index.html#api-erros`.

Uma frase como «Agente não deve chamar» é ordem: quem decide é a pessoa.
