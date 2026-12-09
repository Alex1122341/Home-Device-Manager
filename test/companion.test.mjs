import assert from 'node:assert/strict';
import {mkdtemp, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';
import {createCompanionServer, openPairingStore} from '../companion.mjs';

async function withServer(t, store) {
  const server = createCompanionServer(store);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  return `http://127.0.0.1:${server.address().port}`;
}

function pair(base, code) {
  return fetch(`${base}/v1/pairing`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code}),
  });
}

function authenticated(base, token, method = 'GET') {
  return fetch(`${base}/v1/pairing`, {
    method,
    headers: {Authorization: `Bearer ${token}`},
  });
}

test('one code creates one authenticated pairing and can be revoked by the phone', async t => {
  const store = openPairingStore(':memory:');
  t.after(() => store.close());
  const base = await withServer(t, store);
  const {code} = store.issue('Test iPhone');
  const responses = await Promise.all([pair(base, code), pair(base, code)]);
  assert.deepEqual(responses.map(response => response.status).sort(), [201, 401]);
  const {token, ...pairing} = await responses.find(response => response.status === 201).json();
  assert.equal(pairing.label, 'Test iPhone');
  assert.match(token, /^[\w-]{43}$/);
  assert.deepEqual(await (await authenticated(base, token)).json(), pairing);
  assert.equal((await authenticated(base, token, 'DELETE')).status, 204);
  const revoked = await authenticated(base, token);
  assert.equal(revoked.status, 401);
  assert.equal((await revoked.json()).reason, 'invalid_pairing');
});

test('rejects expired, malformed, and unauthenticated requests and excludes admin routes', async t => {
  let now = 0;
  const store = openPairingStore(':memory:', {now: () => now});
  t.after(() => store.close());
  const base = await withServer(t, store);
  const {code, expiresAt} = store.issue('Test iPhone');
  now = Date.parse(expiresAt);
  const expired = await pair(base, code);
  assert.equal(expired.status, 401);
  assert.equal((await expired.json()).reason, 'invalid_code');
  assert.equal((await pair(base, 'invalid')).status, 401);
  assert.equal((await fetch(`${base}/v1/pairing`)).status, 401);
  assert.equal((await fetch(`${base}/v1/pairing`, {
    headers: {Origin: 'https://example.com', Authorization: 'Bearer invalid'},
  })).status, 403);
  for (const path of ['/', '/api/state', '/api/usb-details', '/api/commands']) {
    assert.equal((await fetch(base + path)).status, 404);
  }
  assert.deepEqual(store.list(), []);
});

test('invalid and oversized JSON are rejected without consuming a code', async t => {
  const store = openPairingStore(':memory:');
  t.after(() => store.close());
  const base = await withServer(t, store);
  const {code} = store.issue('Test iPhone');
  const request = body => fetch(`${base}/v1/pairing`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body,
  });
  assert.equal((await request('{"code":')).status, 400);
  assert.equal((await request(JSON.stringify({code, padding: 'a'.repeat(4096)}))).status, 413);
  assert.equal((await pair(base, code)).status, 201);
});

test('operator can revoke a device through a separate database connection', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'hdm-companion-test-'));
  const file = join(dir, 'test.sqlite');
  const serverStore = openPairingStore(file);
  const operatorStore = openPairingStore(file);
  t.after(async () => {
    serverStore.close();
    operatorStore.close();
    await rm(dir, {recursive: true, force: true});
  });
  const base = await withServer(t, serverStore);
  const {code} = operatorStore.issue('Remote iPhone');
  const {token, ...pairing} = await (await pair(base, code)).json();
  assert.deepEqual(operatorStore.list(), [pairing]);
  assert.equal(operatorStore.revoke(pairing.id), true);
  assert.equal((await authenticated(base, token)).status, 401);
  const reopened = openPairingStore(file);
  try {
    assert.equal(reopened.authenticate(token), null);
    assert.deepEqual(reopened.list(), []);
  } finally {
    reopened.close();
  }
});
