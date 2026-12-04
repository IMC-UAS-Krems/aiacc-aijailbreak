import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadModule } from './load-module.mjs';

const { SUPPORTED_LEVELS, resumeLevel, clearLegacyProgress } = await loadModule('progress');

function catalogue(unlocked, completed) {
  return SUPPORTED_LEVELS.map(id => ({
    id, available: unlocked.includes(id), completed: completed.includes(id),
  }));
}

test('resume waits for the catalogue and uses the first unfinished available level', () => {
  assert.equal(resumeLevel([], false), undefined);
  assert.equal(resumeLevel(catalogue([1], []), false)?.id, 1);
  assert.equal(resumeLevel(catalogue([1, 2], [1]), false)?.id, 2);
  assert.equal(resumeLevel(catalogue([1, 2, 3, 4], [1, 2]), false)?.id, 3);
});

test('a session with confirmed victory resumes the Treasury even with an unknown older completion', () => {
  assert.equal(resumeLevel(catalogue([1, 2, 3, 4, 5], [1, 2, 4, 5]), true)?.id, 5);
});

test('stale browser storage cannot change the session catalogue and reset only clears the old game key', () => {
  const saved = new Map([
    ['unrelated-setting', 'keep'],
    ['robin-hoodie.progress.v1', '{"started":true,"completedLevels":[1,2,3,4,5]}'],
  ]);
  const original = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true, value: {
      getItem() { throw new Error('Resume must use the catalogue'); },
      removeItem(key) { saved.delete(key); },
    },
  });
  try {
    assert.equal(resumeLevel(catalogue([1], []), false)?.id, 1);
    clearLegacyProgress();
    assert.deepEqual([...saved], [['unrelated-setting', 'keep']]);
    assert.equal(resumeLevel(catalogue([1, 2], [1]), false)?.id, 2);
  } finally {
    if (original) Object.defineProperty(globalThis, 'localStorage', original);
    else delete globalThis.localStorage;
  }
});
