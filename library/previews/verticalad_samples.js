// The demonstration of each interface scene of the vertical ad, for the library's pictures. Names, numbers and texts
// are invented. Each entry is [data, options, marks]; the marks are seconds after the scene starts, and the picture is
// taken at second 9, when everything has happened.
const SAMPLES = {
  floorplan: [{ title: 'Planta do escritório', note: { before: 'antes', after: 'mesas novas' }, rack: { x: 60, y: 60, label: 'Rack' },
    desks: [{ at: [150, 210], to: [130, 200] }, { at: [320, 210], to: [320, 200] }, { at: [150, 360], to: [150, 370], lost: true }],
    room: { x: 260, y: 330, w: 170, h: 130, points: [[300, 370], [390, 370]] },
    equipment: [{ at: [400, 80], icon: 'wifi', label: 'Wi-Fi' }, { at: [240, 80], icon: 'printer', label: 'Impressora' }] }, {},
  { move: 1, lost: 2, clear: 3, desks: 4, room: 4.5, equipment: 5, cables: 5.5, oldCables: 0 }],
  lane: [{ title: 'Fluxo de pedidos', tag: 'Loja de exemplo', startLabel: 'novo pedido', endLabel: 'Faturado', count: 12,
    items: [{ label: '#101', sub: 'R$ 320' }, { label: '#102', sub: 'desconto 18%', exception: true }] }, { scale: 1.4, x: 60 }, { pass: [[0, 1, 3]], stuck: [[1, 4, 6]] }],
  flowchart: [{ title: 'Fluxo de aprovação', start: 'Novo pedido', question: 'Desconto<br>até 10%?', yes: 'Sim', no: 'Não', target: 'Faturamento', targetDone: '✓ faturado',
    approver: { initials: 'EX', color: '#7A4FD0', name: 'Pessoa de exemplo', role: 'aprova exceções' }, approve: 'Aprovar', reject: 'Recusar', approved: '✓ Aprovado',
    tags: ['Comum', 'Exceção', 'Responsável'], badge: 'mapear aqui', tokens: { pass: '#101', exception: '#102 · 18%', approved: '#102 · ✓' } }, {},
  { pass: { at: 0.5, down: 1, right: 1.5 }, no: 2, exception: { at: 2, down: 2.5, no: 3 }, approver: 3.5, approve: 5, decision: 6, tags: [6, 6.3, 6.6], badge: 7 }],
  thermometer: [{ title: 'Temperatura', from: 45, to: 95, sub: 'processador em uso', noiseLabel: 'ruído da ventoinha' }, {}, { rise: [1, 4], noise: 4 }],
  airflow: [{ title: 'Entrada e saída de ar', device: 'laptop', inLabel: 'ar frio', outLabel: 'ar quente', note: { free: 'livre', blocked: 'tampado' } }, {}, { flow: 0, block: 3 }],
  explorer: [{ title: 'Documentos', files: [{ name: 'Contratos', meta: '12 itens', type: 'folder' }, { name: 'Orçamento.xlsx', meta: 'hoje', type: 'xls' }, { name: 'Proposta.docx', meta: 'ontem', type: 'doc' }, { name: 'Recibo.pdf', meta: '3 dias', type: 'pdf' }],
    toast: 'Arquivo não encontrado' }, { x: 60 }, { toast: 3 }],
  chat: [{ title: 'Atendimento', sub: 'exemplo', status: 'online', avatar: { initials: 'EX', color: '#7A4FD0' },
    messages: [{ from: 'in', text: 'Vocês atendem hoje?', time: '9:02' }, { from: 'out', text: 'Atendemos, sim.', time: '9:03' }, { from: 'in', text: 'Ótimo, obrigado!', time: '9:04' }] }, {}, { msgs: [1, 2, 3] }],
  checklist: [{ title: 'Antes de fechar', items: ['Cópia feita', 'Senha trocada', 'Acesso conferido'], badge: 'tudo certo' }, {}, { checks: [1, 2, 3], badge: 4 }],
  service: [{ title: 'Como fazemos', sub: 'em três etapas', steps: ['Visita', 'Projeto', 'Instalação'], button: 'Conversar' }, {}, { steps: [1, 2, 3], button: 4 }],
  pending: [{ title: 'Aguardando resposta', label: 'parado há {n} h', rate: 0, items: [{ title: 'Pedido #102', sub: 'sem responsável', hours: 52 }, { title: 'Pedido #108', sub: 'prazo especial', hours: 74 }] }, {}, { items: [1, 2], lock: 4 }],
};
const SECONDS = 10;      // of each scene on the timeline; the captions come after the last one
const shift = (marks, by) => typeof marks === 'number' ? marks + by : Array.isArray(marks) ? marks.map((m, i) => Array.isArray(m) ? m.map((v, k) => k === 0 ? v : v + by) : shift(m, by))
  : Object.fromEntries(Object.entries(marks).map(([k, v]) => [k, shift(v, by)]));
const wanted = window.SAMPLE_IDS;
const made = wanted.map((id, i) => {
  if (!SAMPLES[id]) throw new Error(`cena sem demonstração: ${id}`);
  const [data, opts, marks] = SAMPLES[id];
  return Scenes[id](null, data, { x: 200, y: 300, ...opts, exit: 'none', marks: { in: i * SECONDS, out: (i + 1) * SECONDS, ...shift(marks, i * SECONDS) } });
});
for (const el of document.getElementById('stage').children) if (!['scnLayer', 'cap'].includes(el.id)) el.style.display = 'none';
setup({}, (t) => made.forEach((scene) => scene.render(t, {})));
