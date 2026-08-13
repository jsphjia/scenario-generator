import type { ViewerFrame } from "../../types/scenarioSpec";

export interface InterpolatedPose {
  x: number;
  y: number;
  z: number;
  heading_rad: number;
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

// Interpolate an angle along the shorter angular path (avoids spin-arounds
// when a heading wraps past +-pi).
function lerpAngle(a: number, b: number, t: number): number {
  const twoPi = 2 * Math.PI;
  const rawDiff = ((b - a + Math.PI) % twoPi + twoPi) % twoPi - Math.PI;
  return a + rawDiff * t;
}

// Given the 10Hz sampled `frames`, find the two bracketing frames around
// `time` and linearly interpolate every entity's pose between them
// (heading interpolated along the shorter angular path).
export function interpolatePoses(
  frames: ViewerFrame[],
  time: number
): Record<string, InterpolatedPose> {
  const result: Record<string, InterpolatedPose> = {};
  if (frames.length === 0) {
    return result;
  }

  const clamped = Math.min(Math.max(time, frames[0].t), frames[frames.length - 1].t);

  let lo = 0;
  let hi = frames.length - 1;
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (frames[mid].t <= clamped) {
      lo = mid;
    } else {
      hi = mid;
    }
  }

  const frameA = frames[lo];
  const frameB = frames[hi];
  const span = frameB.t - frameA.t;
  const localT = span > 0 ? (clamped - frameA.t) / span : 0;

  const posesB = new Map(frameB.poses.map((p) => [p.entity_id, p]));
  for (const poseA of frameA.poses) {
    const poseB = posesB.get(poseA.entity_id) ?? poseA;
    result[poseA.entity_id] = {
      x: lerp(poseA.x, poseB.x, localT),
      y: lerp(poseA.y, poseB.y, localT),
      z: lerp(poseA.z, poseB.z, localT),
      heading_rad: lerpAngle(poseA.heading_rad, poseB.heading_rad, localT),
    };
  }
  return result;
}
