# Qualidade editorial — P3

O P3 separa fatos operacionais, avaliações humanas e métricas derivadas. O
ClipForge nunca converte scores da Skill em avaliações humanas nem preenche
lacunas retroativas.

## Coorte piloto

A interface sugere a coorte `p3-pilot-v1`. Uma avaliação humana usa contrato
1, identifica o avaliador e registra notas de 1 a 5 para:

- completude;
- força do gancho;
- payoff;
- qualidade das bordas.

Redundância é `distinct`, `redundant` ou `uncertain`. Motivos fechados permitem
marcar contexto ausente, gancho fraco, payoff ausente, início/fim cedo ou tarde,
redundância, falta de clareza, baixo valor ou outro. Observações devem conter o
exemplo concreto observado. Cada envio é append-only; o relatório usa a última
avaliação de cada par candidato/avaliador e mantém as anteriores auditáveis.

O conjunto preparado em 13 de novembro de 2026 contém 10 candidatos reais,
todos pendentes de avaliação, distribuídos nestes quatro vídeos:

- `NASA Expands Lunar Delivery Network to Support Moon Base Development`: 2;
- `Apply to Become A NASA Astronaut`: 2;
- `MAX POWER: Highlights from NASA’s First-Ever Tech Expo and Air Show`: 2;
- `Did Anthropic just save its $1 trillion IPO?`: 4.

Todos vieram da Skill 1.1.0 com rubrica 1.0.0 e mantêm palavras, tempos e mídia
locais como fonte de verdade. Preparar a amostra não equivale a avaliá-la: as
notas continuam exclusivamente humanas.

## Feedback operacional

Toda chamada de revisão cria `CandidateReviewEvent` com estado e boundaries
anteriores e novos, em palavras e segundos locais. Eventos anteriores à
migration não são reconstruídos. Aprovação, rejeição, restauração e ajustes de
borda passam a ser mensuráveis sem alterar a transcrição.

## Proveniência e comparação

`clipforge.candidate-import` v2 exige `producer.skillName`, `skillVersion` e
`rubricVersion`. A v1 permanece aceita, mas recebe a proveniência honesta
`unreported-v1`; o sistema não tenta adivinhar qual Skill a produziu.

`GET /api/editorial-quality/cohorts/{cohort}` calcula, por versão:

- tamanho da amostra, vídeos e revisões;
- aprovação, rejeição e cobertura de decisão;
- médias humanas de completude, gancho, payoff e bordas;
- taxa humana de redundância;
- cobertura e deslocamento absoluto médio de início/fim.

A comparação só é marcada como pareada quando ao menos duas versões compartilham
uma revisão de transcrição. Amostras com menos de dez candidatos recebem aviso;
isso é calibração, não aprendizado automático nem inferência estatística.

## Input humano ainda necessário

Para fechar integralmente o P3, um humano deve assistir e avaliar candidatos de
um pequeno conjunto real. A recomendação inicial é usar 3 a 5 vídeos, ao menos
10 candidatos e as mesmas revisões para cada versão comparada. A rubrica só deve
ser alterada depois que motivos e exemplos repetidos aparecerem nessa coorte.
