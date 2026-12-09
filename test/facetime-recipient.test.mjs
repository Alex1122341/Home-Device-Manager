import {execFile} from 'node:child_process';
import {mkdtemp, rm, rmdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';
import {fileURLToPath} from 'node:url';
import {promisify} from 'node:util';

const run = promisify(execFile);

test('FaceTime dialing preserves the selected recipient and rejects ambiguous URLs', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'hdm-facetime-test-'));
  const binary = join(directory, process.platform === 'win32' ? 'test.exe' : 'test');
  const source = fileURLToPath(new URL('../ios/Sources/FaceTimeRecipient.swift', import.meta.url));
  const tests = fileURLToPath(new URL('../ios/Tests/FaceTimeRecipientTests.swift', import.meta.url));
  try {
    try {
      await run('swiftc', [source, tests, '-o', binary], {timeout: 60_000});
    } catch (error) {
      if (error.code === 'ENOENT' && process.env.GITHUB_ACTIONS !== 'true') {
        t.skip('Swift compiler is not installed on this workstation');
        return;
      }
      throw error;
    }
    await run(binary, [], {timeout: 10_000});
  } finally {
    await rm(binary, {force: true});
    await rmdir(directory);
  }
});
