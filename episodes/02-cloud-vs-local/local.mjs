// Launch with run-local.sh after it has verified the weights and blocked sockets.
import { getLlama } from 'node-llama-cpp';
import { readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { Socket } from 'node:net';
import os from 'node:os';
import { performance } from 'node:perf_hooks';

const [inputPath, outputPath] = process.argv.slice(2);
if (!inputPath || !outputPath) throw Error('Use bash run-local.sh [input] [output]');
const input = readFileSync(inputPath);
const cases = JSON.parse(input);
const nowMs = () => performance.now();
const elapsedMs = start => Number((nowMs() - start).toFixed(3));
const threads = 5;
const maxTokens = 5;

// Verify isolation inside the runtime too. Loopback connection must be denied.
await new Promise((resolve, reject) => {
  const socket = new Socket();
  socket.once('error', err => err.code === 'EPERM' ? resolve() : reject(err));
  socket.connect(1, '127.0.0.1', () => {
    socket.destroy();
    reject(new Error('Offline execution is required'));
  });
});

const loadStart = nowMs();
const llama = await getLlama({ gpu: false, build: 'never' });
const model = await llama.loadModel({ modelPath: process.env.MODEL });
const context = await model.createContext({ contextSize: 1024, batchSize: 512, threads });
const seq = context.getSequence();
const metadata = {
  model: process.env.MODEL_ID,
  quantization: 'Q4_K_M',
  sha256: process.env.MODEL_SHA256,
  promptFileSha256: createHash('sha256').update(input).digest('hex'),
  runtime: 'node-llama-cpp 3.12.0',
  node: process.version,
  host: [os.platform(), os.arch(), os.cpus()[0]?.model].join(' / '),
  isolation: 'Linux seccomp denies socket and connect during inference',
  threads, gpu: false, contextSize: context.contextSize,
  maxTokens, temperature: 0, seed: 42,
  loadMs: elapsedMs(loadStart)
};

const rows = [];
const warmup = {
  id: 'warmup',
  prompt: 'Answer with one letter only. What color is grass? A Green | B Blue | C Orange | D Pink | E Unknown'
};
for (const item of [warmup, ...cases]) {
  const { id, prompt } = item;
  if (typeof prompt !== 'string' || prompt.includes('<|im_')) throw Error('Invalid prompt');
  // Discard KV state to prevent carryover across decisions.
  await seq.clearHistory();
  const start = nowMs();
  const formatted = '<|im_start|>user\n' + prompt + '<|im_end|>\n<|im_start|>assistant\n';
  const tokens = model.tokenize(formatted, true);
  if (tokens.length + maxTokens >= context.contextSize) throw Error('Context too small');
  const output = [];
  let stop = 'limit';
  for await (const token of seq.evaluate(tokens, { temperature: 0, seed: 42, yieldEogToken: true })) {
    if (model.isEogToken(token)) {
      stop = 'eos';
      break;
    }
    output.push(token);
    if (output.length === maxTokens) break;
  }
  const raw = model.detokenize(output, true);
  const ms = elapsedMs(start);
  const row = { id, raw, ms, inputTokens: tokens.length, outputTokens: output.length, stop };
  if (item === warmup) metadata.warmup = row;
  else rows.push(row);
  console.log(rows.length, id, JSON.stringify(raw), ms);
}
metadata.peakRssMiB = Number((process.resourceUsage().maxRSS / 1024).toFixed(2));
writeFileSync(outputPath, JSON.stringify({ metadata, rows }, null, 2) + '\n');
await context.dispose();
await model.dispose();
await llama.dispose();
