// 방장 PC에서 실행하는 서버. 게임 파일을 나눠주고, 실시간 통신을 맡는다.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { attach } from './ws.js';
import { Room } from './room.js';
import { NET } from '../shared/config.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.json': 'application/json', '.ico': 'image/x-icon' };

function lanAddresses() {
  const out = [];
  for (const list of Object.values(os.networkInterfaces())) for (const i of list || []) if (i.family === 'IPv4' && !i.internal) out.push(i.address);
  return out;
}

const server = http.createServer((req, res) => {
  let url = decodeURIComponent((req.url || '/').split('?')[0]);
  if (url === '/') url = '/client/index.html';
  else if (!url.startsWith('/shared/') && !url.startsWith('/client/')) url = '/client' + url;
  const file = path.normalize(path.join(ROOT, url));
  const okDir = file.startsWith(path.join(ROOT, 'client') + path.sep) || file.startsWith(path.join(ROOT, 'shared') + path.sep);
  if (!okDir) { res.writeHead(403); res.end('forbidden'); return; }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }); res.end('찾을 수 없습니다'); return; }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(data);
  });
});

let port = Number(process.env.PORT) || NET.PORT;
// 인터넷 호스팅(Render 등)에 올렸을 때: 'localhost 로 들어온 사람'이 없으므로 먼저 들어온 사람이 방장이 된다
const PUBLIC = !!process.env.RENDER || process.env.PUBLIC_HOST === '1';
const room = new Room(() => ({ addrs: PUBLIC ? [] : lanAddresses(), port, pub: PUBLIC }));
attach(server, (sock, req) => {
  const ip = req.socket.remoteAddress || '';
  const local = ip === '127.0.0.1' || ip === '::1' || ip === '::ffff:127.0.0.1';
  room.connect(sock, local || PUBLIC);
  // 프록시가 조용한 연결을 끊지 않도록 가끔 신호를 보낸다
  const ping = setInterval(() => { if (sock.open) sock.frame(9, Buffer.alloc(0)); else clearInterval(ping); }, 25000);
});

let tries = 0;
server.on('error', (e) => {
  if (e.code === 'EADDRINUSE' && tries < 10) { tries++; port++; server.listen(port, '0.0.0.0'); }
  else { console.error('서버를 열지 못했습니다:', e.message); process.exit(1); }
});
server.on('listening', () => {
  const addrs = lanAddresses();
  if (PUBLIC) { console.log(`인터넷 호스팅 모드로 시작했습니다. 포트 ${port}. 먼저 들어온 사람이 방장입니다.`); return; }
  console.log('');
  console.log('  폭탄 돌리기: 금요일 5시 59분');
  console.log('  ─────────────────────────────────────────');
  console.log(`  방장(이 PC)   →  http://localhost:${port}`);
  if (addrs.length) for (const a of addrs) console.log(`  참가자        →  http://${a}:${port}`);
  else console.log('  참가자        →  (네트워크에 연결되어 있지 않습니다)');
  console.log('  ─────────────────────────────────────────');
  console.log('  같은 와이파이/랜선에 연결된 기기에서 참가자 주소로 들어오세요.');
  console.log('  접속이 안 되면 이 PC의 방화벽에서 Node.js 를 허용해 주세요.');
  console.log('  끝내려면 이 창에서 Ctrl + C 를 누르세요.');
  console.log('');
});
server.listen(port, '0.0.0.0');
