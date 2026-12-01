// 도형 인식 웹 버전 — 웹캠 / 사진 올리기 / 예시 사진
import { detect, MIN_AREA } from './shape.js';

const MAX_W = 960; // 이보다 큰 이미지는 줄여서 처리 (MIN_AREA가 픽셀 기준이라)
const COLORS = { Triangle: '#ff9f1c', Quadrilateral: '#2ec4b6', Circle: '#3a86ff', Heart: '#ff4d6d', Star: '#ffd60a', Pentagon: '#8338ec', Unknown: '#9aa5b1' };
const KO = { Triangle: '삼각형', Quadrilateral: '사각형', Circle: '원', Heart: '하트', Star: '별', Pentagon: '오각형', Unknown: '알 수 없음' };

const view = document.getElementById('view');
const vctx = view.getContext('2d', { willReadFrequently: true });
const list = document.getElementById('shapes');
const statusEl = document.getElementById('status');
const edgesToggle = document.getElementById('edges');
const camBtn = document.getElementById('camera-btn');
const video = document.createElement('video');
video.playsInline = true; video.muted = true;
let stream = null, source = null, busy = false, lastRun = 0;

function fit(w, h) { const s = Math.min(1, MAX_W / w); return [Math.round(w * s), Math.round(h * s)]; }

function render(src, sw, sh) {
  const [w, h] = fit(sw, sh);
  if (view.width !== w || view.height !== h) { view.width = w; view.height = h; }
  vctx.drawImage(src, 0, 0, w, h);
  const image = vctx.getImageData(0, 0, w, h);
  const t0 = performance.now();
  const { shapes, edges } = detect(image);
  const ms = performance.now() - t0;
  if (edgesToggle.checked) {
    const out = vctx.createImageData(w, h);
    for (let i = 0; i < edges.length; i++) { const v = edges[i]; out.data.set([v, v, v, 255], i * 4); }
    vctx.putImageData(out, 0, 0);
  }
  // 원래 코드처럼 초록 윤곽선 + 파란 글자
  const scale = Math.max(1, w / 640);
  for (const s of shapes) {
    vctx.beginPath();
    s.contour.forEach(([x, y], i) => (i ? vctx.lineTo(x + 0.5, y + 0.5) : vctx.moveTo(x + 0.5, y + 0.5)));
    vctx.closePath(); vctx.lineWidth = 2 * scale; vctx.strokeStyle = '#00ff00'; vctx.stroke();
    vctx.font = `700 ${Math.round(17 * scale)}px system-ui, sans-serif`;
    vctx.textBaseline = 'alphabetic';
    const ty = Math.max(20 * scale, s.y - 10 * scale);
    vctx.lineWidth = 4 * scale; vctx.strokeStyle = 'rgba(255,255,255,.85)'; vctx.strokeText(s.label, s.x, ty);
    vctx.fillStyle = '#0000ff'; vctx.fillText(s.label, s.x, ty);
  }
  list.replaceChildren(...(shapes.length ? shapes.sort((a, b) => a.x - b.x).map((s) => {
    const li = document.createElement('li');
    li.innerHTML = `<span class="dot" style="background:${COLORS[s.label]}"></span><b></b><span class="meta"></span>`;
    li.querySelector('b').textContent = `${KO[s.label]} (${s.label})`;
    li.querySelector('.meta').textContent = `꼭짓점 ${s.vertices} · 원형도 ${s.circularity.toFixed(2)}`;
    return li;
  }) : [Object.assign(document.createElement('li'), { className: 'empty', textContent: `찾은 도형이 없어요. 면적 ${MIN_AREA}픽셀 이상인 도형을 또렷하게 보여 주세요.` })]));
  statusEl.textContent = `${w}×${h} · 처리 ${ms.toFixed(0)}ms · 도형 ${shapes.length}개`;
}

function showImage(img) {
  stopCamera();
  source = img;
  render(img, img.naturalWidth, img.naturalHeight);
}

function loadImage(url) {
  const img = new Image();
  img.onload = () => showImage(img);
  img.onerror = () => { statusEl.textContent = '이미지를 열 수 없어요.'; };
  img.src = url;
}

async function startCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 640 }, height: { ideal: 480 } }, audio: false });
  } catch (err) {
    statusEl.textContent = err.name === 'NotAllowedError' ? '카메라 권한이 거부됐어요. 사진 올리기를 써 보세요.' : '카메라를 찾지 못했어요. 사진 올리기를 써 보세요.';
    stream = null; return;
  }
  video.srcObject = stream; await video.play();
  source = video; camBtn.textContent = '카메라 끄기'; camBtn.setAttribute('aria-pressed', 'true');
  requestAnimationFrame(loop);
}

function stopCamera() {
  stream?.getTracks().forEach((t) => t.stop());
  stream = null; video.srcObject = null;
  camBtn.textContent = '카메라 켜기'; camBtn.setAttribute('aria-pressed', 'false');
}

function loop(now) {
  if (!stream) return;
  // 웹캠은 초당 약 10번 처리 (처리 시간이 길면 자동으로 늦춤)
  if (!busy && now - lastRun > 100 && video.readyState >= 2) {
    busy = true; lastRun = now;
    render(video, video.videoWidth, video.videoHeight);
    busy = false;
  }
  requestAnimationFrame(loop);
}

camBtn.addEventListener('click', () => (stream ? stopCamera() : startCamera()));
document.getElementById('sample-btn').addEventListener('click', () => loadImage('../examples/shape.jpg'));
document.getElementById('file').addEventListener('change', (e) => {
  const f = e.target.files?.[0];
  if (f) loadImage(URL.createObjectURL(f));
});
edgesToggle.addEventListener('change', () => { if (source && !stream) render(source, source.naturalWidth, source.naturalHeight); });
const drop = document.getElementById('drop');
drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', (e) => {
  e.preventDefault(); drop.classList.remove('over');
  const f = e.dataTransfer.files?.[0];
  if (f && f.type.startsWith('image/')) loadImage(URL.createObjectURL(f));
});

loadImage('../examples/shape.jpg'); // 처음엔 예시 사진으로 결과를 보여 줌
