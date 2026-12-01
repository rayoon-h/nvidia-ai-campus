// 웹캠 + MediaPipe Pose Landmarker (Python 버전의 YOLO11 Pose를 대신합니다)
// 영상은 브라우저 안에서만 처리되고 어디에도 전송·저장되지 않습니다.
const VERSION = '0.10.14';
const CDN = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${VERSION}`;
const MODEL = 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task';

// COCO(YOLO) 관절 번호 → MediaPipe 관절 번호. 게임 코드는 원래 번호를 그대로 씁니다.
export const COCO_TO_MP = { 5: 11, 6: 12, 7: 13, 8: 14, 9: 15, 10: 16 };

export class PoseCamera {
  constructor({ onStatus = () => {} } = {}) {
    this.onStatus = onStatus;
    this.video = document.createElement('video');
    this.video.playsInline = true;
    this.video.muted = true;
    this.stream = null;
    this.landmarker = null;
    this.lastVideoTime = -1;
  }

  get running() { return !!this.stream; }

  async start() {
    if (!navigator.mediaDevices?.getUserMedia) {
      this.onStatus('This browser has no camera API - keyboard works');
      return false;
    }
    try {
      this.onStatus('Starting camera...');
      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 360 }, facingMode: 'user' }, audio: false,
      });
      this.video.srcObject = this.stream;
      await this.video.play();
    } catch (err) {
      this.stream = null;
      this.onStatus(err.name === 'NotAllowedError' ? 'Camera blocked - keyboard works' : 'No webcam - keyboard works');
      return false;
    }
    if (!this.landmarker) {
      this.onStatus('Loading pose model...');
      try {
        const { FilesetResolver, PoseLandmarker } = await import(`${CDN}/vision_bundle.mjs`);
        const fileset = await FilesetResolver.forVisionTasks(`${CDN}/wasm`);
        const make = (delegate) => PoseLandmarker.createFromOptions(fileset, {
          baseOptions: { modelAssetPath: MODEL, delegate },
          runningMode: 'VIDEO', numPoses: 2,
        });
        try { this.landmarker = await make('GPU'); } catch { this.landmarker = await make('CPU'); }
      } catch (err) {
        this.onStatus('Pose model failed to load - keyboard works');
        this.stop();
        return false;
      }
    }
    this.onStatus('Show both shoulders + wrists');
    return true;
  }

  stop() {
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.video.srcObject = null;
  }

  /** 새 프레임이 있으면 가장 크게 보이는 사람의 관절을 돌려줍니다.
   *  반환: null(새 프레임 없음) | { joints: {coco번호: {x, y, v}} | null, w, h }
   *  x, y는 원본(반전 전) 영상 기준 0..1 좌표, v는 visibility. */
  detect() {
    if (!this.landmarker || !this.stream || this.video.readyState < 2) return null;
    if (this.video.currentTime === this.lastVideoTime) return null;
    this.lastVideoTime = this.video.currentTime;
    const res = this.landmarker.detectForVideo(this.video, performance.now());
    const w = this.video.videoWidth || 640, h = this.video.videoHeight || 360;
    const people = res?.landmarks || [];
    if (!people.length) return { joints: null, w, h };
    // 여러 명이면 화면에서 가장 큰 사람 (YOLO 버전의 '가장 큰 박스'와 같은 규칙)
    let best = people[0], bestArea = -1;
    for (const p of people) {
      const xs = p.map((q) => q.x), ys = p.map((q) => q.y);
      const area = (Math.max(...xs) - Math.min(...xs)) * (Math.max(...ys) - Math.min(...ys));
      if (area > bestArea) { bestArea = area; best = p; }
    }
    const joints = {};
    for (const [coco, mp] of Object.entries(COCO_TO_MP)) {
      const q = best[mp];
      if (q) joints[coco] = { x: q.x, y: q.y, v: q.visibility ?? 1 };
    }
    return { joints, w, h };
  }

  /** 화면 비율(aspect = w/h)로 가운데를 잘라 보여줄 때 보이는 비율 */
  cropFraction(aspect) {
    const vw = this.video.videoWidth || 640, vh = this.video.videoHeight || 360;
    const va = vw / vh;
    return va > aspect ? { fx: aspect / va, fy: 1 } : { fx: 1, fy: va / aspect };
  }

  /** 원본 관절 좌표 → 거울 반전·가운데 자르기 한 화면 안의 0..1 좌표 */
  toView(j, aspect) {
    const { fx, fy } = this.cropFraction(aspect);
    return { x: ((1 - j.x) - (1 - fx) / 2) / fx, y: (j.y - (1 - fy) / 2) / fy };
  }

  /** 거울처럼 좌우 반전하고, 비율이 다르면 가운데를 잘라서 그립니다. */
  drawMirrored(ctx, x, y, w, h) {
    if (!this.stream || this.video.readyState < 2) return false;
    const vw = this.video.videoWidth, vh = this.video.videoHeight;
    const { fx, fy } = this.cropFraction(w / h);
    const sw = vw * fx, sh = vh * fy;
    ctx.save();
    ctx.translate(x + w, y);
    ctx.scale(-1, 1);
    ctx.drawImage(this.video, (vw - sw) / 2, (vh - sh) / 2, sw, sh, 0, 0, w, h);
    ctx.restore();
    return true;
  }
}
