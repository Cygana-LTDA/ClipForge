# Shiva Labs: Como funciona um HD?

**Gênero:** explicação curta, em loop. **Duração:** 28,0 s em 12 planos que parecem um só. **Falas:** nenhuma.

**A história em uma linha.** Mergulhar num HD ligado, entender uma peça por vez enquanto a velocidade dobra, e sair sabendo por que ele morre quando cai.

**O que faz continuar vendo.** Uma pergunta por peça, a velocidade que dobra dez vezes e a remontagem em 18 a 20 s.

**Quem conta.** Ninguém fala: imagem, texto curto e som.

**Como abre.** HD aberto, girando, com a pergunta e o número já no quadro 0.

**Como passa de um plano ao outro.** Sem corte seco: cada plano começa na pose de câmera em que o anterior acabou.

**Como termina.** Placa «O QUE A GENTE ABRE AGORA?», e a câmera volta à pose do quadro 0.

## Decisões do vídeo

- **Abertura:** a resposta é «BORDA A 129 KM/H».
- **Placa final:** a câmera sai em 25,50 e volta de 27,50 a 28,00, na velocidade do quadro 0. Cerca de 1,5 s parada.
- **2X:** nos dez passos, pequeno, no canto de baixo do palco. Junto, um anel branco grande nasce no centro do palco e sai da tela em 3 ou 4 desenhos.
- **Encaixe:** o clarão é forte só na junta, com um anel de até 20 px. Em 18,00 aparece só o 2X; os encaixes começam em 18,25.
- **Encaixes em série:** a peça seguinte pode sair enquanto a anterior assenta.
- **Três tons:** preto, branco e vermelho, com os cinzas do metal.
- **Motor:** ímã em anel, girando em volta de 9 bobinas paradas; 12 polos vermelhos e brancos. Três bobinas acendem por vez. Os números estão em `acervo/objetos/hd_aberto.py`. Passo de 80° (40° de 4 a 5 s). O cubo vira contorno em 4,00 e fecha em 7,75.
- **Câmera:** abertura a 4,7 m; `y` e `z` andam juntos. Em 18 s o HD usa as linhas 68 a 264.
- **Tampa:** montada em 20,00, só contorno em 20,50. O disco só gira depois de encaixar.
- **Volta da placa:** a placa sai em três desenhos, de 27,50 a 27,75, e só então entra o título. A câmera volta de 27,50 a 28,00.
- **Etiqueta «DISCO»:** entra em 13,25, está inteira em 13,42 e sai em 14,25, quando o fio chega. Em 13,50 já entram a resposta e as setas do vão.
- **Som:** `trilha.py`. `vento_camera` em 3,50, 25,75 e 27,65, no meio do movimento de cada trecho. A freada (`pio_freio`) acaba em 3,75.
- **Giro:** a altura fica em lá 2. O que sobe e desce com a velocidade é o ritmo das pulsações, o brilho e o volume.
- **Motor, ordem de cada passo:** as bobinas acendem claras em 4,25, 5,00, 6,00, 6,50, 7,00 e 7,50; o anel só anda dois ou mais desenhos depois, acelera e para em frente a elas.
- **Queda:** a frase é «PODE RISCAR O DISCO». Faíscas e risco começam juntos em 23,00; o risco se completa em 23,50.
- **Fio de cabelo:** imagem e som em 14,25; o fio leva três desenhos para crescer, e a etiqueta começa em 14,50. **Resposta do P06:** 17,00.
- **Som contra imagem:** o som sai 12 ms antes da grade. Seis riscos na imagem, oito no som. O encaixe é o seco.
- **Letra:** título sem negrito; resposta nas linhas 91 a 105 quando o título tem duas linhas.

## Por que combina com o canal

- A Shiva Labs cuida de equipamento, e o vídeo mostra o cuidado sem vender.
- Tom transparente: diz o risco como risco.

## Elenco

Nenhum.

## Lugares

- **Fundo preto com grade de pontos.** Luz de cima à esquerda.

## Objetos que importam

- **HD aberto**, em grupos com nome: a lista está no alto de `acervo/objetos/hd_aberto.py`.
- **Painel** de velocidade, barra de 11 degraus e RPM: `acervo/efeitos/explica.py`.

## Planos

| Nº | Início | Dur. | Lugar | Enquadramento e câmera | Ação | Fala | Expressão | Texto na tela | Som (depois) | Saída |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0,0 | 1,25 | fundo | HD inteiro, já se aproximando | disco borrado, braço varre | · | · | COMO FUNCIONA UM HD? / BORDA A 129 KM/H | música e motor já tocando | contínua |
| 2 | 1,25 | 2,75 | fundo | desce até o eixo | borrão vira arco e marca; braço 3,00, anel 3,25 e disco 3,50 saem | · | · | RÁPIDO DEMAIS PRA VER | a freada (`pio_freio`), `vento_camera`, encaixes ao contrário | contínua |
| 3 | 4,0 | 4,0 | fundo | parada até 7,50, recua | três bobinas acendem e puxam o anel de ímãs | · | · | 1. QUEM GIRA? / BOBINAS PUXAM UM ÍMÃ | uma nota por passo; `dobra_2x` 5 e 6 | contínua |
| 4 | 8,0 | 4,0 | fundo | aproxima de 10,00 a 11,50 | disco 8,00, anel 9,00, parafusos 9,50, 9,75 e 10,00; trilhas e pontinhos | · | · | 2. ONDE FICA O ARQUIVO? / EM PONTINHOS MAGNÉTICOS | encaixes, `parafuso_aperta`; `dobra_2x` 8 e 10 | contínua |
| 5 | 12,0 | 4,0 | fundo | desce até rente ao disco | braço chega 12,75; etiqueta «DISCO» 13,25 a 14,25; vão e fio de cabelo; pausa 13,50 a 14,25 | · | · | 3. QUEM LÊ? / VOA A 5 NANÔMETROS | encaixe leve, `ar_fino`, toque agudo 14,25; `dobra_2x` 12 | contínua |
| 6 | 16,0 | 2,0 | fundo | canto do ímã; recua de 17,50 | braço pula cinco vezes; as peças se afastam | · | · | 4. QUEM MOVE O BRAÇO? / UM ÍMÃ E UMA BOBINA | `braco_pula`; `dobra_2x` 16 | contínua |
| 7 | 18,0 | 2,0 | fundo | explodida inteira, parada | sete encaixes, de 18,25 a 19,75 | · | · | TUDO JUNTO | sete encaixes em escada; `dobra_2x` 18 | contínua |
| 8 | 20,0 | 2,0 | fundo | meio aberta | tampa vira contorno 20,50; braço sai 20,75 e trava na rampa 21,25 | · | · | 5. ONDE ELE DESCANSA? / FORA DO DISCO | `trava_rampa`; `dobra_2x` 20 | contínua |
| 9 | 22,0 | 2,0 | fundo | meio aberta | cai 22,75, bate 23,00, risca; pausa 23,50 a 24,00 | · | · | E SE CAIR LIGADO? / PODE RISCAR O DISCO | 60 ms de silêncio, baque, `raspa_metal` | contínua |
| 10 | 24,0 | 1,0 | fundo | meio aberta | tudo anda para trás | · | · | · | `rebobina`, `acorde_chega`; `dobra_2x` 24 | contínua |
| 11 | 25,0 | 1,0 | fundo | recua à posição do P01 | disco vira espelho borrado | · | · | 120 VOLTAS POR SEGUNDO | música cheia; `dobra_2x` 25 | contínua |
| 12 | 26,0 | 2,0 | fundo | desliza de lado desde 25,50 e volta de 27,50 a 28,00 | placa com o HD girando ao fundo | · | · | O QUE A GENTE ABRE AGORA? / COMENTA AQUI | `vento_camera` 25,75 e 27,65 | loop |

## Falas em ordem

Nenhuma: `shiva-hd-por-dentro.falas.json` é uma lista vazia, e cada plano usa `dur=`.

## Cuidados

- O vão entre cabeça e disco está fora de escala; o fio sai do quadro para dizer «muito maior», sem número.
- Queda ligada é risco de riscar o disco, não certeza.
- A parte técnica (bobinas, ímã do eixo, medidas do eixo e do braço, rampa) espera a conferência num HD aberto.

**Se ficar longo.** A duração é fixa: 28,0 s.
