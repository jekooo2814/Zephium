// Exercise the fixture's inline script without opening a picker or sending files.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

const source = readFileSync(new URL('./file_workflows.py', import.meta.url), 'utf8');
const script = source.match(/<script>([\s\S]*?)<\/script>/)[1];

function fixture() {
  const nodes = { '#upload': { addEventListener() {}, reset: {} }, '#result': {} };
  const document = { title: 'Fixture', querySelector: key => nodes[key] ??= {} };
  class HTMLFormElement { reset() { assert.equal(this, nodes['#upload']); } }
  const send = runInNewContext(script + '\nsend', { document, HTMLFormElement, fetch: (_, options) => options.body });
  return { document, send, reset: nodes['#reset'].onclick, result: nodes['#result'] };
}

const success = { json: async () => ({ ok: true }) };

test('reset clears the verdict and ignores late completion', async () => {
  const { document, send, reset, result } = fixture();
  await send(success);
  assert.match(document.title, /^PASS/);
  reset();
  assert.equal(document.title, 'Fixture');
  const pending = send(success);
  reset();
  await pending;
  assert.equal(document.title, 'Fixture');
  assert.equal(result.textContent, 'No upload yet');
});

test('an older upload cannot overwrite the latest failure', async () => {
  const { document, send, result } = fixture();
  await send(success);
  const earlier = Promise.withResolvers();
  const pending = send(earlier.promise);
  assert.doesNotMatch(document.title, /^PASS/);
  await send(Promise.reject(new Error('offline')));
  earlier.resolve(success);
  await pending;
  assert.match(document.title, /^FAIL/);
  assert.match(result.textContent, /offline/);
});
