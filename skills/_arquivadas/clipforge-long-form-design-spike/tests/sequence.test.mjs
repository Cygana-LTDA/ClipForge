import assert from 'node:assert/strict';
import test from 'node:test';
import { assets, durations, proxyTime, sceneAt, sequence, visibleItems } from '../prototype/src/sequence.mjs';

for (const duration of durations) {
  test(`fixture ${duration} min has complete ordered scenes and four tracks`, () => {
    const fixture = sequence(duration);
    assert.equal(fixture.scenes.length, duration * 12);
    assert.equal(fixture.scenes.at(-1).end, fixture.duration);
    assert.equal(fixture.tracks.length, 4);
    const captions = fixture.tracks.find(track => track.id === 'captions');
    assert.equal(visibleItems(captions, 0, fixture.duration, fixture.duration).length, duration * 120);
    assert.equal(sceneAt(fixture, 5).id, 2);
    assert.equal(sceneAt(fixture, fixture.duration).id, fixture.scenes.length);
  });
}

test('virtualized tracks include overlapping items and exclude items touching only a boundary', () => {
  const track = { step: 5, length: 4 };
  assert.deepEqual(visibleItems(track, 3, 10, 600).map(clip => clip.index), [0, 1]);
  assert.deepEqual(visibleItems(track, 4, 12, 600).map(clip => clip.index), [1, 2]);
  assert.deepEqual(visibleItems(track, 597, 600, 600).map(clip => clip.index), [119]);
});

test('proxy maps cuts and final frame to a reproducible source time', () => {
  const fixture = sequence(30);
  assert.equal(proxyTime(fixture.scenes[3], assets[2], 16.04), 11);
  assert.equal(proxyTime(fixture.scenes.at(-1), assets[2], fixture.duration), 15 - 1 / 24);
});
