export interface ClipSanitizeConfig {
  readonly fps: number;
  readonly spikeDeg: number;
  readonly maxCluster: number;
  readonly maxDegPerSec: number;
  readonly maxPosMetersPerSec: number;
  readonly maxPasses: number;
  readonly meshyHeadMaxDeg: number;
}

export interface SanitizedTrack {
  readonly times: Float32Array<ArrayBuffer>;
  readonly values: Float32Array<ArrayBuffer>;
  readonly modified: boolean;
}

const RAD_TO_DEG = 180 / Math.PI;
const DEG_TO_RAD = Math.PI / 180;

function quatDot(
  a: ArrayLike<number>,
  ai: number,
  b: ArrayLike<number>,
  bi: number,
): number {
  return (
    a[ai] * b[bi] +
    a[ai + 1] * b[bi + 1] +
    a[ai + 2] * b[bi + 2] +
    a[ai + 3] * b[bi + 3]
  );
}

function quatAngleDeg(
  a: ArrayLike<number>,
  ai: number,
  b: ArrayLike<number>,
  bi: number,
): number {
  const d = Math.min(1, Math.abs(quatDot(a, ai, b, bi)));
  return 2 * Math.acos(d) * RAD_TO_DEG;
}

function quatSlerpInto(
  a: ArrayLike<number>,
  ai: number,
  b: ArrayLike<number>,
  bi: number,
  t: number,
  out: Float32Array,
  oi: number,
): void {
  let bx = b[bi];
  let by = b[bi + 1];
  let bz = b[bi + 2];
  let bw = b[bi + 3];
  let dot = a[ai] * bx + a[ai + 1] * by + a[ai + 2] * bz + a[ai + 3] * bw;
  if (dot < 0) {
    dot = -dot;
    bx = -bx;
    by = -by;
    bz = -bz;
    bw = -bw;
  }
  let s0: number;
  let s1: number;
  if (dot > 0.9995) {
    s0 = 1 - t;
    s1 = t;
  } else {
    const theta = Math.acos(Math.min(1, dot));
    const sinTheta = Math.sin(theta);
    s0 = Math.sin((1 - t) * theta) / sinTheta;
    s1 = Math.sin(t * theta) / sinTheta;
  }
  const rx = s0 * a[ai] + s1 * bx;
  const ry = s0 * a[ai + 1] + s1 * by;
  const rz = s0 * a[ai + 2] + s1 * bz;
  const rw = s0 * a[ai + 3] + s1 * bw;
  const len = Math.hypot(rx, ry, rz, rw) || 1;
  out[oi] = rx / len;
  out[oi + 1] = ry / len;
  out[oi + 2] = rz / len;
  out[oi + 3] = rw / len;
}

export function alignQuaternionHemisphere(values: ArrayLike<number>): {
  values: Float32Array<ArrayBuffer>;
  flipped: boolean;
} {
  const count = Math.floor(values.length / 4);
  const out = new Float32Array(count * 4);
  let flipped = false;
  for (let i = 0; i < count; i++) {
    const o = i * 4;
    let x = values[o];
    let y = values[o + 1];
    let z = values[o + 2];
    let w = values[o + 3];
    const len = Math.hypot(x, y, z, w) || 1;
    x /= len;
    y /= len;
    z /= len;
    w /= len;
    if (i > 0) {
      const p = (i - 1) * 4;
      if (out[p] * x + out[p + 1] * y + out[p + 2] * z + out[p + 3] * w < 0) {
        x = -x;
        y = -y;
        z = -z;
        w = -w;
        flipped = true;
      }
    }
    out[o] = x;
    out[o + 1] = y;
    out[o + 2] = z;
    out[o + 3] = w;
  }
  return { values: out, flipped };
}

function resampleQuaternions(
  times: ArrayLike<number>,
  values: ArrayLike<number>,
  fps: number,
): { times: Float32Array<ArrayBuffer>; values: Float32Array<ArrayBuffer> } {
  const n = times.length;
  const t0 = times[0];
  const tEnd = times[n - 1];
  const duration = tEnd - t0;
  const steps = Math.max(2, Math.round(duration * fps));
  const outTimes = new Float32Array(steps + 1);
  const outValues = new Float32Array((steps + 1) * 4);
  let seg = 0;
  for (let i = 0; i <= steps; i++) {
    const t = i === steps ? tEnd : t0 + (duration * i) / steps;
    outTimes[i] = t;
    while (seg < n - 2 && times[seg + 1] < t) seg++;
    const dt = times[seg + 1] - times[seg];
    const alpha = dt > 0 ? Math.min(1, Math.max(0, (t - times[seg]) / dt)) : 0;
    quatSlerpInto(
      values,
      seg * 4,
      values,
      (seg + 1) * 4,
      alpha,
      outValues,
      i * 4,
    );
  }
  return { times: outTimes, values: outValues };
}

function resamplePositions(
  times: ArrayLike<number>,
  values: ArrayLike<number>,
  fps: number,
): { times: Float32Array<ArrayBuffer>; values: Float32Array<ArrayBuffer> } {
  const n = times.length;
  const t0 = times[0];
  const tEnd = times[n - 1];
  const duration = tEnd - t0;
  const steps = Math.max(2, Math.round(duration * fps));
  const outTimes = new Float32Array(steps + 1);
  const outValues = new Float32Array((steps + 1) * 3);
  let seg = 0;
  for (let i = 0; i <= steps; i++) {
    const t = i === steps ? tEnd : t0 + (duration * i) / steps;
    outTimes[i] = t;
    while (seg < n - 2 && times[seg + 1] < t) seg++;
    const dt = times[seg + 1] - times[seg];
    const alpha = dt > 0 ? Math.min(1, Math.max(0, (t - times[seg]) / dt)) : 0;
    const a = seg * 3;
    const b = (seg + 1) * 3;
    const o = i * 3;
    outValues[o] = values[a] + (values[b] - values[a]) * alpha;
    outValues[o + 1] = values[a + 1] + (values[b + 1] - values[a + 1]) * alpha;
    outValues[o + 2] = values[a + 2] + (values[b + 2] - values[a + 2]) * alpha;
  }
  return { times: outTimes, values: outValues };
}

export function sanitizeQuaternionTrack(
  rawTimes: ArrayLike<number>,
  rawValues: ArrayLike<number>,
  config: ClipSanitizeConfig,
): SanitizedTrack {
  const count = rawTimes.length;
  if (count < 2) {
    return {
      times: Float32Array.from(rawTimes),
      values: Float32Array.from(rawValues),
      modified: false,
    };
  }

  const aligned = alignQuaternionHemisphere(rawValues);
  let modified = aligned.flipped;
  let keptTimes = Array.from(rawTimes);
  let keptValues: number[] = Array.from(aligned.values);

  // Pass 1: drop oscillating IK-flip outlier clusters while keeping exact endpoints.
  for (let round = 0; round < 3; round++) {
    const n = keptTimes.length;
    if (n <= 2) break;
    const nextTimes: number[] = [keptTimes[0]];
    const nextValues: number[] = [
      keptValues[0],
      keptValues[1],
      keptValues[2],
      keptValues[3],
    ];
    let dropped = false;
    let i = 1;
    while (i < n - 1) {
      const prevIdx = nextTimes.length - 1;
      const entryDeg = quatAngleDeg(nextValues, prevIdx * 4, keptValues, i * 4);
      const entryDt = keptTimes[i] - nextTimes[prevIdx];
      let skipTo = -1;
      if (
        entryDeg > config.spikeDeg &&
        entryDt > 0 &&
        entryDeg / entryDt > config.maxDegPerSec
      ) {
        const limit = Math.min(n - 1, i + config.maxCluster);
        for (let j = i + 1; j <= limit; j++) {
          const bridgeDeg = quatAngleDeg(
            nextValues,
            prevIdx * 4,
            keptValues,
            j * 4,
          );
          const bridgeDt = keptTimes[j] - nextTimes[prevIdx];
          if (
            bridgeDeg < entryDeg * 0.7 ||
            (bridgeDt > 0 && bridgeDeg / bridgeDt <= config.maxDegPerSec)
          ) {
            skipTo = j;
            break;
          }
        }
      }
      if (skipTo !== -1) {
        dropped = true;
        modified = true;
        i = skipTo;
        continue;
      }
      nextTimes.push(keptTimes[i]);
      nextValues.push(
        keptValues[i * 4],
        keptValues[i * 4 + 1],
        keptValues[i * 4 + 2],
        keptValues[i * 4 + 3],
      );
      i++;
    }
    const last = (n - 1) * 4;
    nextTimes.push(keptTimes[n - 1]);
    nextValues.push(
      keptValues[last],
      keptValues[last + 1],
      keptValues[last + 2],
      keptValues[last + 3],
    );
    keptTimes = nextTimes;
    keptValues = nextValues;
    if (!dropped) break;
  }

  // Check whether any remaining segment still exceeds maxDegPerSec.
  let hasFastStep = false;
  for (let i = 0; i < keptTimes.length - 1; i++) {
    const dt = keptTimes[i + 1] - keptTimes[i];
    if (dt <= 0) continue;
    if (
      quatAngleDeg(keptValues, i * 4, keptValues, (i + 1) * 4) / dt >
      config.maxDegPerSec
    ) {
      hasFastStep = true;
      break;
    }
  }

  if (!hasFastStep) {
    const finalAligned = alignQuaternionHemisphere(keptValues);
    const out = finalAligned.values;
    const rawLast = (count - 1) * 4;
    const outLast = out.length - 4;
    out[0] = rawValues[0];
    out[1] = rawValues[1];
    out[2] = rawValues[2];
    out[3] = rawValues[3];
    if (quatDot(out, outLast, rawValues, rawLast) >= 0) {
      out[outLast] = rawValues[rawLast];
      out[outLast + 1] = rawValues[rawLast + 1];
      out[outLast + 2] = rawValues[rawLast + 2];
      out[outLast + 3] = rawValues[rawLast + 3];
    }
    return {
      times: Float32Array.from(keptTimes),
      values: out,
      modified: modified || finalAligned.flipped,
    };
  }

  // Pass 2: resample uniformly and apply local geodesic smoothing ONLY around fast spikes.
  const uniform = resampleQuaternions(keptTimes, keptValues, config.fps);
  const n = uniform.times.length;
  let cur: Float32Array<ArrayBuffer> = uniform.values;
  let buf: Float32Array<ArrayBuffer> = new Float32Array(cur.length);
  const mid = new Float32Array(4);
  const active = new Uint8Array(n);

  for (let pass = 0; pass < config.maxPasses; pass++) {
    active.fill(0);
    let anySpike = false;
    for (let i = 0; i < n - 1; i++) {
      const dt = uniform.times[i + 1] - uniform.times[i];
      if (dt <= 0) continue;
      const stepDeg = quatAngleDeg(cur, i * 4, cur, (i + 1) * 4);
      if (stepDeg / dt > config.maxDegPerSec) {
        anySpike = true;
        const radius = stepDeg > 45 ? 3 : 2;
        for (
          let k = Math.max(1, i - radius + 1);
          k <= Math.min(n - 2, i + radius);
          k++
        ) {
          active[k] = 1;
        }
      }
    }
    if (!anySpike) break;
    buf.set(cur);
    for (let i = 1; i < n - 1; i++) {
      if (!active[i]) continue;
      quatSlerpInto(cur, (i - 1) * 4, cur, (i + 1) * 4, 0.5, mid, 0);
      const jump = Math.max(
        quatAngleDeg(cur, (i - 1) * 4, cur, i * 4),
        quatAngleDeg(cur, i * 4, cur, (i + 1) * 4),
      );
      quatSlerpInto(cur, i * 4, mid, 0, jump > 60 ? 0.85 : 0.5, buf, i * 4);
    }
    const swap = cur;
    cur = buf;
    buf = swap;
  }

  const finalAligned = alignQuaternionHemisphere(cur);
  const out = finalAligned.values;
  const rawLast = (count - 1) * 4;
  const outLast = out.length - 4;
  out[0] = rawValues[0];
  out[1] = rawValues[1];
  out[2] = rawValues[2];
  out[3] = rawValues[3];
  if (quatDot(out, outLast, rawValues, rawLast) >= 0) {
    out[outLast] = rawValues[rawLast];
    out[outLast + 1] = rawValues[rawLast + 1];
    out[outLast + 2] = rawValues[rawLast + 2];
    out[outLast + 3] = rawValues[rawLast + 3];
  }
  return {
    times: uniform.times,
    values: out,
    modified: true,
  };
}

export function clampQuaternionExcursion(
  values: ArrayLike<number>,
  maxAngleDeg: number,
): { values: Float32Array<ArrayBuffer>; modified: boolean } {
  const count = Math.floor(values.length / 4);
  if (count < 2 || maxAngleDeg <= 0) {
    return { values: Float32Array.from(values), modified: false };
  }
  const out = Float32Array.from(values);
  const maxRad = maxAngleDeg * DEG_TO_RAD;
  const kneeRad = maxRad * 0.65;
  let modified = false;
  for (let i = 1; i < count; i++) {
    const o = i * 4;
    const angleRad = quatAngleDeg(out, 0, out, o) * DEG_TO_RAD;
    if (angleRad <= kneeRad) continue;
    const excess = angleRad - kneeRad;
    const headroom = maxRad - kneeRad;
    const softRad = kneeRad + headroom * Math.tanh(excess / headroom);
    const ratio = softRad / angleRad;
    quatSlerpInto(out, 0, out, o, ratio, out, o);
    modified = true;
  }
  if (!modified) return { values: out, modified: false };
  const aligned = alignQuaternionHemisphere(out);
  return { values: aligned.values, modified: true };
}

export function sanitizePositionTrack(
  rawTimes: ArrayLike<number>,
  rawValues: ArrayLike<number>,
  config: ClipSanitizeConfig,
): SanitizedTrack {
  const count = rawTimes.length;
  if (count < 2) {
    return {
      times: Float32Array.from(rawTimes),
      values: Float32Array.from(rawValues),
      modified: false,
    };
  }

  let hasJump = false;
  for (let i = 0; i < count - 1; i++) {
    const dt = rawTimes[i + 1] - rawTimes[i];
    if (dt <= 0) continue;
    const a = i * 3;
    const b = (i + 1) * 3;
    const dist = Math.hypot(
      rawValues[b] - rawValues[a],
      rawValues[b + 1] - rawValues[a + 1],
      rawValues[b + 2] - rawValues[a + 2],
    );
    if (dist / dt > config.maxPosMetersPerSec) {
      hasJump = true;
      break;
    }
  }

  if (!hasJump) {
    return {
      times: Float32Array.from(rawTimes),
      values: Float32Array.from(rawValues),
      modified: false,
    };
  }

  const uniform = resamplePositions(rawTimes, rawValues, config.fps);
  const n = uniform.times.length;
  let cur: Float32Array<ArrayBuffer> = uniform.values;
  let buf: Float32Array<ArrayBuffer> = new Float32Array(cur.length);
  const active = new Uint8Array(n);

  for (let pass = 0; pass < config.maxPasses; pass++) {
    active.fill(0);
    let anyJump = false;
    for (let i = 0; i < n - 1; i++) {
      const dt = uniform.times[i + 1] - uniform.times[i];
      if (dt <= 0) continue;
      const a = i * 3;
      const b = (i + 1) * 3;
      const dist = Math.hypot(
        cur[b] - cur[a],
        cur[b + 1] - cur[a + 1],
        cur[b + 2] - cur[a + 2],
      );
      if (dist / dt > config.maxPosMetersPerSec) {
        anyJump = true;
        if (i > 0) active[i] = 1;
        if (i + 1 < n - 1) active[i + 1] = 1;
        if (i - 1 > 0) active[i - 1] = 1;
        if (i + 2 < n - 1) active[i + 2] = 1;
      }
    }
    if (!anyJump) break;
    buf.set(cur);
    for (let i = 1; i < n - 1; i++) {
      if (!active[i]) continue;
      const p = (i - 1) * 3;
      const c = i * 3;
      const q = (i + 1) * 3;
      buf[c] = 0.25 * cur[p] + 0.5 * cur[c] + 0.25 * cur[q];
      buf[c + 1] = 0.25 * cur[p + 1] + 0.5 * cur[c + 1] + 0.25 * cur[q + 1];
      buf[c + 2] = 0.25 * cur[p + 2] + 0.5 * cur[c + 2] + 0.25 * cur[q + 2];
    }
    const swap = cur;
    cur = buf;
    buf = swap;
  }

  return {
    times: uniform.times,
    values: cur,
    modified: true,
  };
}
