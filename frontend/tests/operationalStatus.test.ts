import assert from 'node:assert/strict';
import test from 'node:test';

import { ageText, fetchOperationalStatus, sizeText } from '../src/operationalStatus.ts';

const payload = {
  state: 'FAILED',
  simulation: {
    state: 'FAILED', task_alive: false, simulation_running: false,
    tick_age_seconds: 37, save_age_seconds: 42,
    last_tick_at: '2026-09-06T12:00:00Z', last_save_at: '2026-09-06T11:59:55Z',
    last_save_duration_seconds: 0.2,
    last_exception: { type: 'RuntimeError', message: 'failure', timestamp: '2026-09-06T12:00:37Z' },
    reasons: ['TASK_ENDED'],
  },
  storage: {
    state: 'WARNING', policy: 'WARN_ONLY', raw_bytes: 100, raw_max_bytes: 1_000,
    shorts_bytes: 200, shorts_max_bytes: 2_000, quarantine_bytes: 3,
    raw_count: 1, shorts_count: 2, sqlite_bytes: 4, sqlite_growth_bytes: 1,
    free_disk_bytes: 5_000, warnings: ['RAW_WARNING'], measured_at_unix_seconds: 1,
  },
} as const;

test('readiness 503 remains a visible operational diagnosis', async () => {
  const request = async () => new Response(JSON.stringify(payload), { status: 503 });
  const result = await fetchOperationalStatus(
    'http://127.0.0.1:8000/', new AbortController().signal, request,
  );
  assert.equal(result.state, 'FAILED');
  assert.equal(result.simulation.task_alive, false);
  assert.equal(result.simulation.last_exception?.message, 'failure');
});

test('operational status rejects transport errors and malformed payloads', async () => {
  await assert.rejects(fetchOperationalStatus(
    'http://127.0.0.1:8000', new AbortController().signal,
    async () => new Response('{}', { status: 500 }),
  ));
  await assert.rejects(fetchOperationalStatus(
    'http://127.0.0.1:8000', new AbortController().signal,
    async () => new Response('{}', { status: 200 }),
  ));
});

test('compact debug formatting covers ages and byte sizes', () => {
  assert.equal(ageText(null), 'ainda não registrado');
  assert.equal(ageText(0.44), '0.4 s');
  assert.equal(sizeText(null), 'indisponível');
  assert.equal(sizeText(2 * 1024 ** 3), '2.00 GiB');
  assert.equal(sizeText(3 * 1024 ** 2), '3.00 MiB');
});
