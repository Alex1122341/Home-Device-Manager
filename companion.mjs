import {createHash, randomBytes, randomUUID} from 'node:crypto';
import {mkdirSync} from 'node:fs';
import {createServer} from 'node:http';
import {homedir} from 'node:os';
import {dirname, join} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {pathToFileURL} from 'node:url';

const codeLifetime = 15 * 60 * 1000;
const codePattern = /^[0-9a-f]{20}$/;
const tokenPattern = /^[A-Za-z0-9_-]{43}$/;
const pairingPath = '/v1/pairing';
const maxBodyBytes = 2048;

function hash(value) {
  return createHash('sha256').update(value).digest('hex');
}

export function openPairingStore(path, {now = Date.now} = {}) {
  if (path !== ':memory:') mkdirSync(dirname(path), {recursive: true, mode: 0o700});
  const db = new DatabaseSync(path);
  db.exec(`
    PRAGMA busy_timeout = 5000;
    CREATE TABLE IF NOT EXISTS companion_codes (
      hash TEXT PRIMARY KEY,
      label TEXT NOT NULL,
      expires_at INTEGER NOT NULL
    ) STRICT;
    CREATE TABLE IF NOT EXISTS companion_pairings (
      id TEXT PRIMARY KEY,
      label TEXT NOT NULL,
      paired_at TEXT NOT NULL,
      token_hash TEXT NOT NULL UNIQUE
    ) STRICT;
  `);

  const deleteExpired = db.prepare('DELETE FROM companion_codes WHERE expires_at <= ?');
  const addCode = db.prepare('INSERT INTO companion_codes VALUES (?, ?, ?)');
  const consumeCode = db.prepare(
    'DELETE FROM companion_codes WHERE hash = ? AND expires_at > ? RETURNING label',
  );
  const addPairing = db.prepare('INSERT INTO companion_pairings VALUES (?, ?, ?, ?)');
  const authenticate = db.prepare(
    'SELECT id, label, paired_at AS pairedAt FROM companion_pairings WHERE token_hash = ?',
  );
  const list = db.prepare(
    'SELECT id, label, paired_at AS pairedAt FROM companion_pairings ORDER BY paired_at, id',
  );
  const revokeId = db.prepare('DELETE FROM companion_pairings WHERE id = ?');
  const revokeToken = db.prepare('DELETE FROM companion_pairings WHERE token_hash = ?');

  return {
    issue(label) {
      label = label.trim();
      if (label.length < 1 || label.length > 80 || /[\u0000-\u001f\u007f]/.test(label)) {
        throw new Error('Choose a device label with 1–80 characters.');
      }
      const time = now();
      const expiresAt = time + codeLifetime;
      const code = randomBytes(10).toString('hex');
      deleteExpired.run(time);
      addCode.run(hash(code), label, expiresAt);
      return {code, expiresAt: new Date(expiresAt).toISOString()};
    },
    redeem(input) {
      if (typeof input !== 'string') return null;
      const code = input.trim().toLowerCase();
      if (!codePattern.test(code)) return null;
      const time = now();
      db.exec('BEGIN IMMEDIATE');
      try {
        const invitation = consumeCode.get(hash(code), time);
        if (!invitation) {
          db.exec('ROLLBACK');
          return null;
        }
        const id = randomUUID();
        const pairedAt = new Date(time).toISOString();
        const token = randomBytes(32).toString('base64url');
        addPairing.run(id, invitation.label, pairedAt, hash(token));
        db.exec('COMMIT');
        return {id, label: invitation.label, pairedAt, token};
      } catch (error) {
        db.exec('ROLLBACK');
        throw error;
      }
    },
    authenticate(token) {
      const row = tokenPattern.test(token) ? authenticate.get(hash(token)) : undefined;
      return row ? {...row} : null;
    },
    list: () => list.all().map(row => ({...row})),
    revoke: id => revokeId.run(id).changes === 1,
    revokeToken: token => tokenPattern.test(token) && revokeToken.run(hash(token)).changes === 1,
    close: () => db.close(),
  };
}

async function readCode(request) {
  const contentType = request.headers['content-type']?.split(';')[0]?.trim().toLowerCase();
  if (contentType !== 'application/json') return {status: 415, error: 'JSON required'};
  const chunks = [];
  let size = 0;
  for await (const chunk of request.iterator({destroyOnReturn: false})) {
    size += chunk.length;
    if (size > maxBodyBytes) return {status: 413, error: 'Request too large'};
    chunks.push(chunk);
  }
  try {
    const body = JSON.parse(Buffer.concat(chunks).toString('utf8'));
    return {code: body?.code};
  } catch {
    return {status: 400, error: 'Invalid JSON'};
  }
}

export function createCompanionServer(store) {
  return createServer({requestTimeout: 10_000, headersTimeout: 10_000, connectionsCheckingInterval: 1000}, async (request, response) => {
    const json = (status, data) => {
      request.resume();
      response.writeHead(status, {
        'Content-Type': 'application/json',
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
      });
      response.end(JSON.stringify(data));
    };
    if (request.url !== pairingPath) return json(404, {error: 'Not found'});
    if (request.headers.origin !== undefined) return json(403, {error: 'Browser requests are not supported'});
    try {
      if (request.method === 'POST') {
        const {code, status, error} = await readCode(request);
        if (status) return json(status, {error});
        const pairing = store.redeem(code);
        return pairing ? json(201, pairing) : json(401, {
          reason: 'invalid_code',
          error: 'Invalid or expired pairing code',
        });
      }

      if (request.method !== 'GET' && request.method !== 'DELETE') {
        response.setHeader('Allow', 'POST, GET, DELETE');
        return json(405, {error: 'Method not allowed'});
      }
      const token = request.headers.authorization?.match(/^Bearer ([A-Za-z0-9_-]{43})$/i)?.[1] ?? '';
      if (request.method === 'GET') {
        const pairing = store.authenticate(token);
        if (pairing) return json(200, pairing);
      } else if (store.revokeToken(token)) {
        request.resume();
        return response.writeHead(204, {'Cache-Control': 'no-store'}).end();
      }
      return json(401, {reason: 'invalid_pairing', error: 'Pairing authorization required'});
    } catch {
      if (!response.destroyed) json(503, {error: 'Pairing service unavailable'});
    }
  });
}

async function main(command, argument, ...unexpected) {
  if (
    !['serve', 'code', 'list', 'revoke'].includes(command) ||
    unexpected.length !== 0 ||
    (['code', 'revoke'].includes(command) ? !argument : argument !== undefined)
  ) {
    throw new Error('Usage: node companion.mjs serve | code "Device label" | list | revoke DEVICE_ID');
  }
  const storePath = process.env.HDM_COMPANION_DB ||
    join(process.env.LOCALAPPDATA || homedir(), '.hdm', 'companion.sqlite');
  const store = openPairingStore(storePath);
  if (command === 'serve') {
    const server = createCompanionServer(store);
    server.once('close', () => store.close());
    server.once('error', error => {
      store.close();
      console.error(error.message);
      process.exitCode = 1;
    });
    server.listen(8787, '127.0.0.1', () => console.log('HDM Companion API listening on 127.0.0.1:8787'));
    return;
  }
  try {
    if (command === 'code') {
      const {code, expiresAt} = store.issue(argument);
      console.log(`Pairing code: ${code}\nExpires: ${new Date(expiresAt).toLocaleString()}`);
    } else if (command === 'list') {
      console.table(store.list());
    } else if (!store.revoke(argument)) {
      throw new Error('Pairing not found.');
    } else {
      console.log('Pairing revoked.');
    }
  } finally {
    store.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main(...process.argv.slice(2)).catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
