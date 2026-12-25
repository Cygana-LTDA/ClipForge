// The grounds, the pictures and the hosts on the lying screen: what a reference frame would not explain when it changed.
// The pixels belong to the suite `horizontal-ground`.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { elementEntries } from '../src/catalog/entries.ts';
import { KEN_BURNS_DEFAULTS, travelState, travelTransform, wholeZoom } from '../src/elements/media/motion.ts';
import { splitAt } from '../src/elements/layout/split-screen/logic.ts';
import { bandFront, fullRadius } from '../src/elements/motion/clip-wipe/logic.ts';
import { CELL, glowCenter, GRID_LEFT, PATH_ROUTES } from '../src/elements/texture/brand-ground/logic.ts';
import { grainCanvasSize } from '../src/elements/texture/grain/noise.ts';
import { frameFormat } from '../src/frame-formats.ts';
import { entryForFormat } from '../src/manifest/entry-formats.ts';
import type { EnumPropSchema, IntegerPropSchema, ListPropSchema, ObjectPropSchema } from '../src/manifest/types.ts';

const SCREEN = frameFormat('horizontal');
const wide = (id: string) => entryForFormat(elementEntries.find((entry) => entry.id === id)!, 'horizontal').props;

describe('fundos na tela deitada', () => {
  test('a grade cai nas margens do texto, e toda célula que o documento aceita fica inteira na tela', () => {
    for (const edge of [SCREEN.textArea!.left, SCREEN.textArea!.right]) assert.equal((edge - GRID_LEFT.horizontal) % CELL, 0);
    const cell = ((wide('texture.brand-ground').cells as ListPropSchema).of as ObjectPropSchema).fields;
    assert.ok(GRID_LEFT.horizontal + ((cell.column as IntegerPropSchema).max + 1) * CELL <= SCREEN.width);
    assert.equal(((cell.row as IntegerPropSchema).max + 1) * CELL, SCREEN.height);
  });

  test('o brilho fica junto do canto pedido e os trajetos entram e saem pela borda', () => {
    assert.deepEqual(glowCenter('bottom-right', 60, 0, 'horizontal'), { x: 1760, y: 1020 });
    for (const route of PATH_ROUTES.horizontal) {
      for (const { x, y } of [route[0], route.at(-1)!]) assert.ok(x < 0 || y < 0 || x > SCREEN.width || y > SCREEN.height);
    }
  });

  test('o grão tem tantos pontos deitado quanto em pé', () => {
    assert.deepEqual(grainCanvasSize(2, SCREEN), { width: 960, height: 540 });
  });
});

describe('foto em pé na tela deitada', () => {
  test('inteira, ela nunca passa da caixa e a encosta no momento mais próximo', () => {
    for (const params of [KEN_BURNS_DEFAULTS, { ...KEN_BURNS_DEFAULTS, zoomFrom: 1.4, zoomTo: 1 }]) {
      assert.equal(Math.max(...Array.from({ length: 60 }, (_, frame) => wholeZoom(frame, 60, params))), 1);
    }
  });

  test('percorrida, vai do topo à base sem passar delas', () => {
    const params = { ...KEN_BURNS_DEFAULTS, fromY: 0, toY: 100 };
    assert.equal(travelTransform(travelState(0, 60, params).y, 1080), 'translateY(calc(0.000px - 0.0000%))');
    assert.equal(travelTransform(travelState(59, 60, params).y, 1080), 'translateY(calc(1080.000px - 100.0000%))');
  });

  test('as duas saídas são só da horizontal: um documento vertical continua com as de sempre', () => {
    for (const id of ['media.image', 'media.ken-burns', 'media.video']) {
      assert.deepEqual((elementEntries.find((entry) => entry.id === id)!.props.fit as EnumPropSchema).values, ['cover', 'contain'], id);
      assert.ok((wide(id).fit as EnumPropSchema).values.includes('whole'), id);
    }
  });
});

describe('camadas dentro de outras na tela deitada', () => {
  test('os dois lados da divisão somam a largura, e a linha tem a altura da tela', () => {
    const { first, second, divider } = splitAt(0, 0, { axis: 'vertical', from: 0.5, to: 0.5, frames: 16, dividerWidth: 6 }, [0.2, 0, 0, 1], SCREEN);
    assert.deepEqual([first.width, second.x, second.width, divider?.height], [960, 960, 960, 1080]);
  });

  test('a revelação chega ao canto mais distante', () => {
    assert.equal(fullRadius(0, 0, SCREEN), Math.hypot(1920, 1080));
    assert.equal(bandFront(1, SCREEN).line[0].x, SCREEN.width + SCREEN.height);
  });
});
