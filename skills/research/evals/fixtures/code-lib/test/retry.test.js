'use strict';

const assert = require('assert');
const { retryDelay, BASE_DELAY_MS, MAX_DELAY_MS } = require('../src/retry');

assert.strictEqual(BASE_DELAY_MS, 250);
assert.strictEqual(MAX_DELAY_MS, 30000);
for (const attempt of [0, 1, 2]) {
  const delay = retryDelay(attempt);
  const base = Math.min(MAX_DELAY_MS, BASE_DELAY_MS * 2 ** attempt);
  assert(delay >= base && delay <= base * 1.2, `unexpected delay ${delay} at attempt ${attempt}`);
}
console.log('retry tests passed');
