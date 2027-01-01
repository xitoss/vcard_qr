// Makes the wish card art: renders sprites.html in headless Chrome and saves each picture.
// node make.mjs [name ...]   (no names: all). Then: python to_webp.py
import http from 'http'; import fs from 'fs'; import path from 'path'; import {spawn} from 'child_process'; import os from 'os';
import {fileURLToPath} from 'url'; const here = path.dirname(fileURLToPath(import.meta.url));
const types = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript'};
const srv = http.createServer((q, r) => { const f = path.join(here, decodeURIComponent(q.url.split('?')[0]));
  fs.readFile(f, (e, b) => { if (e) { r.writeHead(404); r.end(); return } r.writeHead(200, {'Content-Type': types[path.extname(f)] || 'application/octet-stream'}); r.end(b) }) });
await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
const chrome = process.env.CHROME || (process.platform == 'win32' ? 'C:/Program Files/Google/Chrome/Application/chrome.exe' : 'google-chrome');
const port = 18600 + Math.floor(Math.random() * 300), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'wishart-'));
const ch = spawn(chrome, ['--headless=new', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--remote-debugging-port=' + port, '--user-data-dir=' + dir, 'about:blank'], {stdio: 'ignore'});
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  let t; for (let i = 0; i < 200 && !t; i++) { try { t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type == 'page') } catch {} if (!t) await sleep(250) }
  const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let n = 0; const p = {}; ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) p[d.id](d.result) };
  const c = (method, params = {}) => new Promise(r => { p[++n] = r; ws.send(JSON.stringify({id: n, method, params})) });
  const only = process.argv.slice(2).join(',');
  await c('Page.navigate', {url: `http://127.0.0.1:${srv.address().port}/sprites.html${only ? '#' + only : ''}`});
  await c('Runtime.enable'); ws.addEventListener('message', m => { const d = JSON.parse(m.data); if (d.method == 'Runtime.exceptionThrown' || d.method == 'Runtime.consoleAPICalled') console.log(JSON.stringify(d.params).slice(0, 400)) });
  let ok = false; for (let i = 0; i < 600 && !ok; i++) { await sleep(500); const r = await c('Runtime.evaluate', {expression: 'window.ready?1:(window.failed||0)', returnByValue: true}); ok = r?.result?.value; if (i % 20 == 0) console.log('wait', i/2, 's', JSON.stringify((await c('Runtime.evaluate', {expression: 'Object.keys(window.S||{}).join()', returnByValue: true})).result?.value)); if (typeof ok == 'string') throw new Error(ok) }
  const S = (await c('Runtime.evaluate', {expression: 'S', returnByValue: true})).result.value;
  fs.mkdirSync(path.join(here, 'out'), {recursive: true});
  for (const [k, v] of Object.entries(S)) { fs.writeFileSync(path.join(here, 'out', k + '.png'), Buffer.from(v.split(',')[1], 'base64')); console.log('made', k) }
} finally { ch.kill(); srv.close() }
