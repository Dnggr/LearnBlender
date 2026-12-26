import generated from "../generated/lessons.json";
import { lessonNumber, type Lesson, type LessonRow } from "./lessons";
import type { ResultLesson } from "./result";

// The text of all lessons, over a megabyte. A component that runs in the browser gets its lesson from the page, and
// must not import this file or one that does. Only the result page needs it there.

/** All lessons in course order. The sync script validates and sorts them. */
export const LESSONS = generated as unknown as Lesson[];

export const getLesson = (id: string): Lesson | undefined => LESSONS.find((l) => l.id === id);

export const LESSON_ROWS: LessonRow[] = LESSONS.map((l) => ({ id: l.id, level: l.level, order: l.order, number: lessonNumber(l), title: l.title, cards: l.cards.length }));

/** What the result page needs: the rows with the name and the advice of each check. */
export const RESULT_LESSONS: ResultLesson[] = LESSONS.map((l, i) => ({
  ...LESSON_ROWS[i],
  checks: l.checks.map(({ rule, name, label, hint }) => ({ rule, name, label, hint })),
}));

/** The same with words to find each lesson by. */
export const LESSON_ROWS_WITH_WORDS: LessonRow[] = LESSONS.map((l, i) => ({ ...LESSON_ROWS[i], about: `${l.why} ${l.goal.caption}` }));

/** The lesson that follows this one in the course, passed or not. None after the last. */
export const lessonAfter = (id: string): Lesson | undefined => LESSONS[LESSONS.findIndex((l) => l.id === id) + 1];
