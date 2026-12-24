import { useEffect, useMemo, useState } from "react";
import { playAt, sampleTimeline, type Timeline } from "../../lib/timeline";

export type PlayerStatus = "idle" | "playing" | "paused" | "repeating" | "done";

/** `seconds` is a time on the timeline; `repeating` while the main action repeats, also when that is paused. */
type TimeListener = (seconds: number, repeating: boolean) => void;

interface PlayerState {
  status: PlayerStatus;
  /** the action being shown */
  index: number;
}

export interface Player extends PlayerState {
  play(): void;
  /** Keeps the picture as it is. */
  pause(): void;
  /** Goes to a time on the timeline and stays there. */
  seek(seconds: number): void;
  /** Goes to the end, without the repeats. */
  finish(): void;
  /** Plays from the start. */
  replay(): void;
  /** Calls the listener now and at every change of time, until the returned function is called. */
  subscribe(listener: TimeListener): () => void;
}

/** The longest a frame can count for, so a tab that was in the background goes on where it was. */
const MAX_FRAME_SECONDS = 0.1;

const IDLE: PlayerState = { status: "idle", index: 0 };

export interface PlayerOptions {
  /** the main action repeats at the end */
  repeats: boolean;
  /** for less motion: shows each action as it is when it is done, one after another, and nothing between */
  inSteps: boolean;
}

/** Plays a timeline on requestAnimationFrame. No React in here. */
export function createPlayer(timeline: Timeline, { repeats, inSteps }: PlayerOptions) {
  /** seconds watched, with the repeats after the end of the timeline */
  let clock = 0;
  /** whether the learner went to the end, which leaves the repeats out */
  let finished = false;
  let raf = 0;
  let last = 0;
  let state = IDLE;
  const timeListeners = new Set<TimeListener>();
  const stateListeners = new Set<(state: PlayerState) => void>();

  const now = () => {
    const at = playAt(timeline, clock, repeats && !finished);
    if (!inSteps) return at;
    const { index } = sampleTimeline(timeline, at.seconds);
    // Stops short of the end, where the action after it starts.
    return { ...at, seconds: index === timeline.actions.length - 1 ? timeline.duration : timeline.actions[index].end - 1e-6 };
  };
  const tell = (listener: TimeListener) => {
    const { seconds, phase } = now();
    listener(seconds, phase === "repeating");
  };
  const update = (status: PlayerStatus) => {
    timeListeners.forEach(tell);
    const { seconds } = now();
    const { index } = sampleTimeline(timeline, seconds);
    if (status === state.status && index === state.index) return;
    state = { status, index };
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
    finished = false;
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
      finished = false;
      clock = Math.min(timeline.duration, Math.max(0, seconds));
      update("paused");
    },
    finish() {
      stop();
      finished = true;
      clock = timeline.duration;
      update("done");
    },
    replay: () => start(0),
    /** Asks for no more frames. */
    stop,
  };
}

/**
 * Lets a player play, by itself when there is a picture (`ready`), and tells `onChange` about it. The returned function
 * ends that: the player asks for no more frames, and nothing is heard of it any more.
 */
export function startPlayer(player: ReturnType<typeof createPlayer>, ready: boolean, onChange: (state: PlayerState) => void): () => void {
  const leave = player.onChange(onChange);
  if (ready) player.play();
  return () => {
    leave();
    player.stop();
  };
}

const NOTHING_TO_PLAY = {
  play() {},
  pause() {},
  seek() {},
  finish() {},
  replay() {},
  subscribe: () => () => {},
};

/**
 * Plays a timeline, which must be memoised. It starts by itself as soon as there is a picture (`ready`), and a new
 * one, or null, stops the one before.
 */
export function usePlayer(timeline: Timeline | null, { ready, repeats, inSteps }: PlayerOptions & { ready: boolean }): Player {
  const player = useMemo(() => timeline && createPlayer(timeline, { repeats, inSteps }), [timeline, repeats, inSteps]);
  const [last, setLast] = useState<{ player: typeof player; state: PlayerState }>({ player: null, state: IDLE });

  useEffect(() => (player ? startPlayer(player, ready, (state) => setLast({ player, state })) : undefined), [player, ready]);

  const state = last.player === player ? last.state : IDLE;
  return useMemo(() => {
    const { play, pause, seek, finish, replay, subscribe } = player ?? NOTHING_TO_PLAY;
    return { ...state, play, pause, seek, finish, replay, subscribe };
  }, [player, state]);
}
