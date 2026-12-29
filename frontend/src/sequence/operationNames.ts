import type { Operation } from './base/sequenceAssembly'

export const operationNames: Record<Operation['op'], string> = {
  split: 'Dividir trecho', trim: 'Aparar trecho', move: 'Mover trecho', insert: 'Inserir trecho',
  delete: 'Apagar trecho', 'add-track': 'Adicionar faixa', route: 'Associar ou silenciar faixa', fade: 'Ajustar fades',
  captions: 'Ativar ou ocultar legendas', 'put-caption': 'Adicionar ou editar legenda', 'delete-caption': 'Apagar legenda',
  'layout-caption': 'Ajustar quebra ou posição da legenda', undo: 'Desfazer última montagem',
  'finish-video': 'Compor e tratar imagem', 'finish-audio': 'Tratar a voz e o áudio do trecho',
  'finish-text': 'Estilizar título e legendas', 'mix-track': 'Tratar a voz e mixar faixa de áudio',
  'fast-fade': 'Transparência exata ou rápida', zoom: 'Aplicar preset de zoom', 'word-captions': 'Legendar por palavra',
  'put-broll': 'Inserir ou editar B-roll', 'delete-broll': 'Remover inserção de B-roll',
  'put-graphics': 'Inserir ou editar gráfico', 'delete-graphics': 'Remover gráfico',
  'put-title': 'Título com tempo próprio', 'delete-title': 'Remover título com tempo próprio',
  'put-music': 'Pôr música sob a fala', 'delete-music': 'Tirar a música', 'grade-sequence': 'Cor da sequência inteira',
}
