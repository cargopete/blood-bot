// Node equivalent of `blood-bot run-tools` for the tools used in examples/tools_10.jsonl.
'use strict';
const fs = require('fs');
const { spawnSync } = require('child_process');

const ALLOWED = {
  echo: '/bin/echo',
  pwd: '/bin/pwd',
  uname: '/usr/bin/uname',
  true: '/usr/bin/true',
  false: '/usr/bin/false',
};
const MAX_READ = 1 << 20;

const kindOf = (st) =>
  st.isFile() ? 'file' : st.isDirectory() ? 'dir' : st.isSymbolicLink() ? 'symlink' : 'other';

const TOOLS = {
  read_file({ path }) {
    const st = fs.statSync(path);
    if (!st.isFile()) throw new Error('not a regular file');
    if (st.size > MAX_READ) throw new Error('file larger than 1 MiB');
    const data = fs.readFileSync(path);
    return { bytes: data.length, content: new TextDecoder('utf-8', { fatal: true }).decode(data) };
  },
  list_dir({ path }) {
    const entries = fs.readdirSync(path, { withFileTypes: true });
    entries.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    return { entries: entries.map((e) => ({ name: e.name, kind: kindOf(e) })) };
  },
  stat_file({ path }) {
    const st = fs.lstatSync(path);
    return { kind: kindOf(st), len: st.size };
  },
  echo: (args) => args.value,
  mcp_frame(args) {
    const msg = { jsonrpc: '2.0' };
    if ('id' in args) msg.id = args.id;
    msg.method = args.method;
    if ('params' in args) msg.params = args.params;
    return { frame: JSON.stringify(msg) + '\n' };
  },
  shell({ command, args = [] }) {
    if (!Object.hasOwn(ALLOWED, command)) throw new Error('command not allowlisted: ' + command);
    const out = spawnSync(ALLOWED[command], args, { encoding: 'utf8', timeout: 5000 });
    if (out.error) throw out.error;
    return { exit_code: out.status, stdout: out.stdout, stderr: out.stderr };
  },
};

for (const line of fs.readFileSync(process.argv[2], 'utf8').split('\n')) {
  if (!line.trim()) continue;
  const start = process.hrtime.bigint();
  let id = null;
  let ok = true;
  let result;
  try {
    const call = JSON.parse(line);
    id = call.id ?? null;
    result = TOOLS[call.tool](call.args);
  } catch (error) {
    ok = false;
    result = { error: error.message };
  }
  const elapsed_us = Number((process.hrtime.bigint() - start) / 1000n);
  process.stdout.write(JSON.stringify({ id, ok, elapsed_us, result }) + '\n');
}
