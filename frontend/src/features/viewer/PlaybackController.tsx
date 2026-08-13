import { useEffect, useRef, useState } from "react";

interface PlaybackControllerProps {
  /** Seconds -- typically the last frame's `t`. */
  duration: number;
  onTimeChange: (t: number) => void;
}

// Cap state updates to roughly this many per second of real elapsed time,
// regardless of how often the browser actually invokes the rAF callback.
// Some environments (notably headless/offscreen Chromium, which has no
// real display to vsync against) can fire requestAnimationFrame far faster
// than 60Hz, sometimes in a tight back-to-back burst; calling setState on
// every single tick in that case can cascade fast enough to trip React's
// nested-update-depth guard. Accumulating elapsed time and only committing
// a state update once enough of it has passed is the standard fix and
// keeps behavior correct (and visually identical) on a normal display too.
const MIN_STEP_INTERVAL_S = 1 / 60;

// Play/pause + scrub controls. Owns its own `currentTime` state and reports
// it up via `onTimeChange` so a parent can drive `SceneCanvas`. Advances
// time with requestAnimationFrame while playing (plain DOM controls live
// outside the R3F <Canvas>, so useFrame isn't available here) and stops at
// the end rather than looping.
export function PlaybackController({ duration, onTimeChange }: PlaybackControllerProps) {
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const rafRef = useRef<number | null>(null);
  const lastTsRef = useRef<number | null>(null);
  // Mirrors "should the rAF loop keep going", checked synchronously at the
  // top of every `step` call. This is intentionally NOT derived solely from
  // React's `playing` state: browsers (notably headless/backgrounded tabs)
  // can flush a burst of several queued rAF callbacks back-to-back without
  // yielding, and each one calling setState would otherwise cascade fast
  // enough to trip React's nested-update-depth guard before the `playing`
  // effect-cleanup below gets a chance to run and cancel the loop. Setting
  // this ref immediately (synchronously) whenever we want to stop makes
  // every queued callback bail out on its first line, independent of
  // render/effect timing.
  const activeRef = useRef(false);

  useEffect(() => {
    onTimeChange(time);
  }, [time, onTimeChange]);

  useEffect(() => {
    if (!playing || duration <= 0) {
      activeRef.current = false;
      lastTsRef.current = null;
      return;
    }

    activeRef.current = true;

    const step = (ts: number) => {
      if (!activeRef.current) {
        return;
      }

      if (lastTsRef.current === null) {
        lastTsRef.current = ts;
        rafRef.current = requestAnimationFrame(step);
        return;
      }

      const dt = (ts - lastTsRef.current) / 1000;
      if (dt < MIN_STEP_INTERVAL_S) {
        // Too soon since the last committed update -- don't touch React
        // state, just wait for a later tick (see MIN_STEP_INTERVAL_S).
        rafRef.current = requestAnimationFrame(step);
        return;
      }
      lastTsRef.current = ts;

      let reachedEnd = false;
      setTime((prev) => {
        const next = prev + dt;
        if (next >= duration) {
          reachedEnd = true;
          return duration;
        }
        return next;
      });
      if (reachedEnd) {
        activeRef.current = false;
        setPlaying(false);
        return;
      }
      rafRef.current = requestAnimationFrame(step);
    };

    rafRef.current = requestAnimationFrame(step);
    return () => {
      activeRef.current = false;
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
      }
      lastTsRef.current = null;
    };
  }, [playing, duration]);

  const togglePlay = () => {
    if (time >= duration) {
      setTime(0);
    }
    setPlaying((p) => !p);
  };

  const scrubTo = (value: number) => {
    activeRef.current = false;
    setPlaying(false);
    setTime(value);
  };

  return (
    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", marginTop: "0.5rem" }}>
      <button onClick={togglePlay}>{playing ? "Pause" : "Play"}</button>
      <input
        type="range"
        min={0}
        max={duration}
        step={0.01}
        value={time}
        onChange={(e) => scrubTo(Number(e.target.value))}
        style={{ flex: 1 }}
      />
      <span style={{ fontVariantNumeric: "tabular-nums", minWidth: "4ch" }}>
        {time.toFixed(1)}s
      </span>
    </div>
  );
}
