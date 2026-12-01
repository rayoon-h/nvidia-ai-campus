// 도형 인식 파이프라인 — shape_detection.py와 같은 순서를 순수 자바스크립트로 구현
// 회색조 → 5x5 가우시안 블러 → Canny 엣지 → 바깥 윤곽선 → 면적 필터 → 도형 판별
// (OpenCV의 GaussianBlur·Canny·findContours·approxPolyDP 알고리즘을 따름)

export const MIN_AREA = 1000;
export const CANNY_LOW = 80, CANNY_HIGH = 160;
export const CIRCULARITY_MIN = 0.85;

/** RGBA → 회색조 (OpenCV와 같은 가중치, 반올림) */
export function toGray({ data, width, height }) {
  const g = new Uint8Array(width * height);
  for (let i = 0, j = 0; j < g.length; i += 4, j++) g[j] = Math.round(0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]);
  return g;
}

/** 5x5 가우시안 (sigma=0이면 OpenCV는 [1,4,6,4,1]/16 커널), 테두리 BORDER_REFLECT_101 */
export function gaussian5(src, w, h) {
  const k = [1 / 16, 4 / 16, 6 / 16, 4 / 16, 1 / 16];
  const refl = (i, n) => (i < 0 ? -i : i >= n ? 2 * n - 2 - i : i);
  const tmp = new Float32Array(w * h), out = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let s = 0;
    for (let t = -2; t <= 2; t++) s += k[t + 2] * src[y * w + refl(x + t, w)];
    tmp[y * w + x] = s;
  }
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let s = 0;
    for (let t = -2; t <= 2; t++) s += k[t + 2] * tmp[refl(y + t, h) * w + x];
    out[y * w + x] = Math.min(255, Math.round(s));
  }
  return out;
}

/** Canny (3x3 Sobel, L1 크기, 비최대 억제, 이력 임계값) → 0/255 엣지 */
export function canny(src, w, h, low = CANNY_LOW, high = CANNY_HIGH) {
  const at = (x, y) => src[Math.min(h - 1, Math.max(0, y)) * w + Math.min(w - 1, Math.max(0, x))];
  const mag = new Int32Array(w * h), dxs = new Int32Array(w * h), dys = new Int32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const dx = at(x + 1, y - 1) + 2 * at(x + 1, y) + at(x + 1, y + 1) - at(x - 1, y - 1) - 2 * at(x - 1, y) - at(x - 1, y + 1);
    const dy = at(x - 1, y + 1) + 2 * at(x, y + 1) + at(x + 1, y + 1) - at(x - 1, y - 1) - 2 * at(x, y - 1) - at(x + 1, y - 1);
    const i = y * w + x;
    dxs[i] = dx; dys[i] = dy; mag[i] = Math.abs(dx) + Math.abs(dy);
  }
  const TAN22 = 0.4142135623730950;
  const state = new Uint8Array(w * h); // 0 없음, 1 약함, 2 강함
  const stack = [];
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x, m = mag[i];
    if (m <= low) continue;
    const ax = Math.abs(dxs[i]), ay = Math.abs(dys[i]);
    let a, b;
    if (ay < ax * TAN22) { a = mag[i - 1]; b = mag[i + 1]; }                  // 가로 방향 기울기
    else if (ay > ax / TAN22) { a = mag[i - w]; b = mag[i + w]; }             // 세로 방향
    else if ((dxs[i] ^ dys[i]) < 0) { a = mag[i - w + 1]; b = mag[i + w - 1]; } // 대각선 /
    else { a = mag[i - w - 1]; b = mag[i + w + 1]; }                          // 대각선 \
    if (m > a && m >= b) {
      if (m > high) { state[i] = 2; stack.push(i); } else state[i] = 1;
    }
  }
  while (stack.length) {
    const i = stack.pop();
    for (const d of [-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1]) {
      const j = i + d;
      if (state[j] === 1) { state[j] = 2; stack.push(j); }
    }
  }
  const edges = new Uint8Array(w * h);
  for (let i = 0; i < edges.length; i++) if (state[i] === 2) edges[i] = 255;
  return edges;
}

// 시계 방향 8방향 (화면 좌표, y는 아래로)
const DIRS = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];

/** 엣지 덩어리마다 바깥 테두리를 따라갑니다 (findContours RETR_EXTERNAL + CHAIN_APPROX_SIMPLE). */
export function findExternalContours(edges, w, h) {
  const label = new Int32Array(w * h);
  const on = (x, y) => x > 0 && y > 0 && x < w - 1 && y < h - 1 && edges[y * w + x] !== 0; // OpenCV처럼 테두리 1px는 0으로 봄
  const contours = [];
  let next = 1;
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    if (!on(x, y) || label[y * w + x]) continue;
    const id = next++;
    // 덩어리 표시 (8-연결)
    const q = [y * w + x]; label[y * w + x] = id;
    while (q.length) {
      const i = q.pop(), px = i % w, py = (i - px) / w;
      for (const [dx, dy] of DIRS) {
        const nx = px + dx, ny = py + dy;
        if (on(nx, ny) && !label[ny * w + nx]) { label[ny * w + nx] = id; q.push(ny * w + nx); }
      }
    }
    const t = traceBorder(on, x, y);
    contours.push([t[0], ...t.slice(1).reverse()]); // OpenCV처럼 반시계 방향
  }
  // 다른 윤곽선 안에 들어 있는 것은 제외 (바깥 윤곽선만)
  const areas = contours.map(contourArea);
  return contours.filter((c, i) => !contours.some((o, j) => j !== i && areas[j] > areas[i] && o.length > 2 && pointInPolygon(c[0], o)))
    .map(simplifyChain);
}

/** 무어 이웃 추적. 래스터 순서로 처음 만난 점에서 시작하므로 항상 바깥 테두리입니다. */
function traceBorder(on, sx, sy) {
  const pts = [[sx, sy]];
  // 시작점의 서쪽은 비어 있으므로, 서쪽 방향부터 시계 방향으로 찾음
  let dir = 4;
  let found = -1;
  for (let k = 0; k < 8; k++) { const d = (dir + 1 + k) % 8; if (on(sx + DIRS[d][0], sy + DIRS[d][1])) { found = d; break; } }
  if (found < 0) return pts; // 한 점짜리
  let [cx, cy] = [sx + DIRS[found][0], sy + DIRS[found][1]];
  const firstDir = found;
  dir = found;
  for (let guard = 0; guard < 1e6; guard++) {
    // 들어온 방향의 반대쪽 다음부터 시계 방향으로 탐색
    const back = (dir + 4) % 8;
    let nd = -1;
    for (let k = 1; k <= 8; k++) { const d = (back + k) % 8; if (on(cx + DIRS[d][0], cy + DIRS[d][1])) { nd = d; break; } }
    if (cx === sx && cy === sy && nd === firstDir) break;
    pts.push([cx, cy]);
    cx += DIRS[nd][0]; cy += DIRS[nd][1]; dir = nd;
  }
  return pts;
}

/** 같은 방향으로 이어지는 점은 끝점만 남김 (CHAIN_APPROX_SIMPLE) */
function simplifyChain(pts) {
  if (pts.length < 3) return pts;
  const n = pts.length, out = [];
  for (let i = 0; i < n; i++) {
    const p = pts[(i - 1 + n) % n], c = pts[i], q = pts[(i + 1) % n];
    if (c[0] - p[0] !== q[0] - c[0] || c[1] - p[1] !== q[1] - c[1]) out.push(c);
  }
  return out.length ? out : [pts[0]];
}

function pointInPolygon([x, y], poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function contourArea(pts) {
  let s = 0;
  for (let i = 0, n = pts.length; i < n; i++) { const [x1, y1] = pts[i], [x2, y2] = pts[(i + 1) % n]; s += x1 * y2 - x2 * y1; }
  return Math.abs(s) / 2;
}

export function arcLength(pts) {
  let s = 0;
  for (let i = 0, n = pts.length; i < n; i++) { const [x1, y1] = pts[i], [x2, y2] = pts[(i + 1) % n]; s += Math.hypot(x2 - x1, y2 - y1); }
  return s;
}

/** 닫힌 곡선 Douglas-Peucker (OpenCV approxPolyDP의 순서를 따름) */
export function approxPolyDP(src, eps) {
  const n = src.length;
  if (n <= 2) return src.slice();
  // 1) 시작점에서 가장 먼 점을 세 번 갱신해 두 기준점을 정함
  let a = 0, b = 0, maxD = 0;
  for (let it = 0; it < 3; it++) {
    maxD = 0;
    const [sx, sy] = src[a];
    let far = a;
    for (let j = 1; j < n; j++) {
      const k = (a + j) % n, dx = src[k][0] - sx, dy = src[k][1] - sy, d = dx * dx + dy * dy;
      if (d > maxD) { maxD = d; far = k; }
    }
    b = a; a = far;
  }
  if (maxD <= eps * eps) return [src[b]];
  // OpenCV: slice = [b → a], right_slice = [a → b]
  const out = [];
  const stack = [[a, b], [b, a]];
  while (stack.length) {
    const [s, e] = stack.pop();
    const len = (e - s + n) % n;
    if (len <= 1) { out.push(src[s]); continue; }
    const [sx, sy] = src[s], dx = src[e][0] - sx, dy = src[e][1] - sy;
    let far = -1, best = 0;
    for (let j = 1; j < len; j++) {
      const k = (s + j) % n, d = Math.abs((src[k][1] - sy) * dx - (src[k][0] - sx) * dy);
      if (d > best) { best = d; far = k; }
    }
    if (best * best <= eps * eps * (dx * dx + dy * dy)) out.push(src[s]);
    else { stack.push([far, e]); stack.push([s, far]); }
  }
  // 2) 거의 일직선 위에 있는 점 정리 (OpenCV의 마지막 정리 단계)
  let pts = out;
  let changed = true;
  while (changed && pts.length > 2) {
    changed = false;
    for (let i = 0; i < pts.length && pts.length > 2; i++) {
      const m = pts.length, p = pts[(i - 1 + m) % m], c = pts[i], q = pts[(i + 1) % m];
      const dx = q[0] - p[0], dy = q[1] - p[1];
      const dist = Math.abs((c[0] - p[0]) * dy - (c[1] - p[1]) * dx);
      const inner = (c[0] - p[0]) * (q[0] - c[0]) + (c[1] - p[1]) * (q[1] - c[1]);
      if (dist * dist <= 0.5 * eps * eps * (dx * dx + dy * dy) && dx !== 0 && dy !== 0 && inner >= 0) {
        pts = pts.slice(0, i).concat(pts.slice(i + 1)); changed = true; i--;
      }
    }
  }
  return pts;
}

/** 꼭짓점 개수와 원형도로 도형 이름을 정합니다 (shape_detection.py classify_shape와 동일). */
export function classifyShape(contour) {
  const area = contourArea(contour), perimeter = arcLength(contour);
  if (area <= 0 || perimeter === 0) return { label: 'Unknown', vertices: 0, circularity: 0 };
  const vertices = approxPolyDP(contour, 0.02 * perimeter).length;
  const circularity = 4 * Math.PI * area / (perimeter * perimeter);
  let label = 'Unknown';
  if (vertices === 3) label = 'Triangle';
  else if (vertices === 4) label = 'Quadrilateral';
  else if (vertices >= 8 && circularity >= CIRCULARITY_MIN) label = 'Circle';
  else if (vertices >= 6 && vertices <= 9 && circularity >= 0.65 && circularity < CIRCULARITY_MIN) label = 'Heart';
  else if (vertices === 10 && circularity >= 0.2 && circularity <= 0.5) label = 'Star';
  else if (vertices === 5 && circularity >= 0.7 && circularity <= 0.87) label = 'Pentagon';
  return { label, vertices, circularity };
}

/** 이미지 한 장을 처리해 도형 목록과 엣지 이미지를 돌려줍니다. */
export function detect(image) {
  const { width: w, height: h } = image;
  const edges = canny(gaussian5(toGray(image), w, h), w, h);
  const shapes = [];
  for (const contour of findExternalContours(edges, w, h)) {
    if (contourArea(contour) < MIN_AREA) continue;
    const xs = contour.map((p) => p[0]), ys = contour.map((p) => p[1]);
    shapes.push({ contour, x: Math.min(...xs), y: Math.min(...ys), ...classifyShape(contour) });
  }
  return { shapes, edges };
}
