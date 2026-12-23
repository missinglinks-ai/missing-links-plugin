// Finds sensitive values in a batch of texts with the detection engine (installed separately).
// Usage: node detect_spans.mjs <engine dir>   stdin: {"texts":[...]}   stdout: {"spans":[[{type,start,end},...],...]}
// Offsets are counted in Unicode characters (code points), as Python counts them.
// Exit 3: Node older than 20. Exit 4: the engine's answer is malformed or out of range; nothing is printed then.
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

if (Number(process.versions.node.split('.')[0]) < 20) process.exit(3);

const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const { texts } = JSON.parse(Buffer.concat(chunks).toString('utf8'));
const engine = await import(pathToFileURL(join(process.argv[2], 'src', 'index.js')).href);
const points = (text, unit) => Array.from(text.slice(0, unit)).length;

// An offset between the two halves of a surrogate pair is not a character boundary.
const inPair = (text, i) => i > 0 && i < text.length && (text.charCodeAt(i - 1) & 0xFC00) === 0xD800 && (text.charCodeAt(i) & 0xFC00) === 0xDC00;

const spans = texts.map((text) => {
  const found = engine.detect(text, { profile: 'prompt' });
  if (!Array.isArray(found)) process.exit(4);
  return found.map((s) => {
    if (!s || typeof s.type !== 'string' || s.type === '' || !Number.isInteger(s.start) || !Number.isInteger(s.end) || !(s.start >= 0 && s.start < s.end && s.end <= text.length)) process.exit(4);
    if (inPair(text, s.start) || inPair(text, s.end)) process.exit(4);
    return { type: s.type, start: points(text, s.start), end: points(text, s.end) };
  });
});
process.stdout.write(JSON.stringify({ spans }));
