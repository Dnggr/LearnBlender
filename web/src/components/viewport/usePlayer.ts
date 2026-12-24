import { useEffect, useEffectEvent, useMemo, useState } from "react";
import { playAt, sampleTimeline, type Timeline } from "../../lib/timeline";

export type PlayerStatus = "idle" | "playing" | "paused" | "repeating" | "done";

/** `seconds` is a time on the timeline; `repeating` while the main action repeats, also when that is paused. */
type TimeListener = (seconds: number, repeating: boolean) => void;

interface PlayerState {
  status: PlayerStatus;
  /** the action being shown */
  index: number;
  /** Whether it runs, or stands still somewhere between its start and its end. */
  partWay: boolean;
}

export interface Player extends PlayerState {
  play(): void;
  /** Keeps the picture as it is. */
  pause(): void;
  /** Goes to a time on the timeline and stays there. */
  seek(seconds: number): void;
  /** Plays from the start. */
  replay(): void;
  /** Calls the listener now and at every change of time, until the returned function is called. */
  subscribe(listener: TimeListener): () => void;
}

/** The longest a frame can count for, so a tab that was in the background goes on where it was. */
const MAX_FRAME_SECONDS = 0.1;

const IDLE: PlayerState = { status: "idle", index: 0, partWay: false };

/** Plays a timeline on requestAnimationFrame. No React in here. */
export function createPlayer(timeline: Timeline, repeats: boolean) {
  /** seconds watched, with the repeats after the end of the timeline */
  let clock = 0;
  let raf = 0;
  let last = 0;
  let state = IDLE;
  const timeListeners = new Set<TimeListener>();
  const stateListeners = new Set<(state: PlayerState) => void>();

  const now = () => playAt(timeline, clock, repeats);
  const tell = (listener: TimeListener) => {
    const { seconds, phase } = now();
    listener(seconds, phase === "repeating");
  };
  const update = (status: PlayerStatus) => {
    timeListeners.forEach(tell);
    const { seconds } = now();
    const { index } = sampleTimeline(timeline, seconds);
    const partWay = status === "playing" || status === "repeating" || (status === "paused" && seconds > 0 && seconds < timeline.duration);
    if (status === state.status && index === state.index && partWay === state.partWay) return;
    state = { status, index, partWay };
    stateListeners.forEach((listener) => listener(state));
  };
  const stop = () => {
    cancelAnimationFrame(raf);
    raf = 0;
  };
  const next = () => {
    raf = requestAnimationFrame((time) => {
      clock += Math.min(MAX_FRAME_SECONDS, Math.max(0, (time - last) / 1000));
      last = time;
      const { phase } = now();
      if (phase === "done") raf = 0;
      else next();
      update(phase);
    });
  };
  const start = (from: number) => {
    stop();
    clock = from;
    last = performance.now();
    next();
    update(now().phase);
  };

  return {
    state: () => state,
    onChange(listener: (state: PlayerState) => void) {
      stateListeners.add(listener);
      return () => void stateListeners.delete(listener);
    },
    subscribe(listener: TimeListener) {
      timeListeners.add(listener);
      tell(listener);
      return () => void timeListeners.delete(listener);
    },
    play() {
      if (raf) return;
      // At the end there is nothing left to play.
      start(clock === timeline.duration || now().phase === "done" ? 0 : clock);
    },
    pause() {
      if (!raf) return;
      stop();
      update("paused");
    },
    seek(seconds: number) {
      stop();
      clock = Math.min(timeline.duration, Math.max(0, seconds));
      update("paused");
    },
    replay: () => start(0),
    /** Asks for no more frames. */
    stop,
  };
}

const NOTHING_TO_PLAY = {
  play() {},
  pause() {},
  seek() {},
  replay() {},
  subscribe: () => () => {},
};

/**
 * Plays a timeline, which must be memoised. A new one stops the one before.
 * With `autoplay` it starts by itself. Without, it waits for `play`. With `repeats` the main action repeats at the end,
 * which is not for people who asked for less motion.
 */
export function usePlayer(timeline: Timeline | null, { autoplay, repeats, onDone }: { autoplay: boolean; repeats: boolean; onDone(): void }): Player {
  const player = useMemo(() => timeline && createPlayer(timeline, repeats), [timeline, repeats]);
  const [last, setLast] = useState<{ player: typeof player; state: PlayerState }>({ player: null, state: IDLE });
  const finished = useEffectEvent(() => onDone());

  useEffect(() => {
    if (!player) return;
    const leave = player.onChange((state) => {
      setLast({ player, state });
      if (state.status === "done") finished();
    });
    if (autoplay) player.play();
    return () => {
      leave();
      player.stop();
    };
  }, [player, autoplay]);

  const state = last.player === player ? last.state : IDLE;
  return useMemo(() => {
    const { play, pause, seek, replay, subscribe } = player ?? NOTHING_TO_PLAY;
    return { ...state, play, pause, seek, replay, subscribe };
  }, [player, state]);
}
