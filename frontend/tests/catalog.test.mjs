import test from 'node:test';
import assert from 'node:assert/strict';
import { selection, toggleSelection, slug, pageNumber } from '../src/lib/catalog.mjs';
test('comparison accepts only canonical subject IDs, deduplicates and caps at three', () => {
  assert.deepEqual(selection('machine:1,component:2,machine:1,machine:3,machine:4,https://evil'), ['machine:1','component:2','machine:3']);
});
test('comparison refuses fourth item and removes existing item', () => {
  assert.equal(toggleSelection('machine:1,component:2,machine:3','machine:4'),'machine:1,component:2,machine:3');
  assert.equal(toggleSelection('machine:1,component:2','machine:1'),'component:2');
});
test('route slugs and pagination normalize untrusted query strings', () => {
  assert.equal(slug('ThinkPad / T14 Gen 3'), 'thinkpad-t14-gen-3');
  assert.equal(pageNumber('-2'),1); assert.equal(pageNumber('NaN'),1); assert.equal(pageNumber('3'),3);
});
