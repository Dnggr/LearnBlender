import { useEffect, useMemo, useState } from "react";
import { firstFrame, frameAfter, type Clip } from "../../lib/clip";

type FrameListener = (frame: number) => void;

export interface ClipPlayer {
  playing: boolean;
  play(): void;
  /** Keeps the picture as it is. */
  pause(): void;
  /** Goes to a frame and stays there. */
  seek(frame: number): void;
  /** Calls the listener now and at every change of the frame, until the returned function is called. */
  subscribe(listener: FrameListener): () => void;
}

/** The longest a frame of the screen can count for, so a tab that was in the background goes on where it was. */
const MAX_FRAME_SECONDS = 0.1;

/** Plays a clip over and over on requestAnimationFrame. No React in here. */
export function createClipPlayer(clip: Clip, onPlaying: (playing: boolean) => void) {
  let frame = firstFrame(clip);
  let raf = 0;
  let last = 0;
  const listeners = new Set<FrameListener>();
  const tell = () => listeners.forEach((listener) => listener(frame));
  const next = () => {
    raf = requestAnimationFrame((time) => {
      frame = frameAfter(clip, frame, Math.min(MAX_FRAME_SECONDS, Math.max(0, (time - last) / 1000)));
      last = time;
      next();
      tell();
    });
  };
  const stop = () => {
    cancelAnimationFrame(raf);
    raf = 0;
  };
  return {
    play() {
      if (raf) return;
      last = performance.now();
      next();
      onPlaying(true);
    },
    pause() {
      if (!raf) return;
      stop();
      onPlaying(false);
    },
    seek(to: number) {
      const ran = raf !== 0;
      stop();
      frame = to;
      tell();
      if (ran) onPlaying(false);
    },
    subscribe(listener: FrameListener) {
      listeners.add(listener);
      listener(frame);
      return () => void listeners.delete(listener);
    },
    /** Asks for no more frames, and says nothing. */
    stop,
  };
}

/**
 * Plays a clip, which must be memoised. It starts by itself when it is on the picture, unless the learner asked for less
 * motion (`calm`). On another screen (`place`) with the same clip it goes on, also when it was paused.
 */
export function useClip(clip: Clip | null, calm: boolean, place: string): ClipPlayer | null {
  const [playing, setPlaying] = useState(false);
  const player = useMemo(() => clip && createClipPlayer(clip, setPlaying), [clip]);
  useEffect(() => {
    if (!player) return;
    if (calm) player.pause();
    else player.play();
    return () => {
      player.stop();
      setPlaying(false);
    };
  }, [player, calm, place]);
  return useMemo(() => player && { playing, play: player.play, pause: player.pause, seek: player.seek, subscribe: player.subscribe }, [player, playing]);
}
