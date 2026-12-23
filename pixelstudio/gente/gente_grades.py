"""Cabeças desenhadas à mão, pixel a pixel (cerca de 20 px). A vista de frente dos aprovados é a da folha aprovada, sem mudar nada.

Letras: H y h cabelo (meio, claro, escuro) · S s d D pele (da luz à sombra) · r avermelhado · B b barba · k traço preto · w i olho (branco, íris)
· g G o óculos · c couro raspado · f brinco/metal · . vazio. O perfil e o 3/4 de costas olham para a ESQUERDA.
Todas as vistas de uma pessoa têm os olhos na mesma linha: assim a cabeça não pula quando ela vira.
"""
G={}; META={}      # gradinhas e medidas da cabeça de cada um; cada arquivo de acervo/personagens põe os seus (gente_elenco.registra)
# Frente dos seis aprovados: cópia exata da folha aprovada.
def linhas(t): return t.strip('\n').split('\n')
