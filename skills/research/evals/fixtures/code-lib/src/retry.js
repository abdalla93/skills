'use strict';

const BASE_DELAY_MS = 250;
const MAX_DELAY_MS = 30000;
const JITTER_FRACTION = 0.2;

/**
 * Compute the delay before retry number `attempt` (attempt starts at 0).
 * Exponential backoff: 250ms, 500ms, 1000ms, ... capped at 30s,
 * plus additive jitter of up to 20% of the capped delay.
 */
function retryDelay(attempt) {
  if (!Number.isInteger(attempt) || attempt < 0) {
    throw new RangeError('attempt must be a non-negative integer');
  }
  const exponential = Math.min(MAX_DELAY_MS, BASE_DELAY_MS * 2 ** attempt);
  const jitter = Math.floor(Math.random() * exponential * JITTER_FRACTION);
  return exponential + jitter;
}

module.exports = { retryDelay, BASE_DELAY_MS, MAX_DELAY_MS, JITTER_FRACTION };
