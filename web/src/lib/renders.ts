import type { Screen } from "./flow";
import type { Lesson, Render } from "./lessons";

/**
 * The picture that Blender made of what is on a screen, or undefined when the screen has only the 3D model. The viewer
 * has a light of its own, so a lesson about light shows a render of each step. The start shows that of the goal.
 */
export function renderOf(lesson: Lesson, screen: Screen): Render | undefined {
  if (screen.kind === "step") return lesson.steps.find(({ id }) => id === screen.stepId)?.render;
  if (screen.kind === "exercise") return lesson.exerciseRender;
  return screen.kind === "start" ? lesson.goal.render : undefined;
}

export const renderUrl = (lesson: Lesson, render: Render): string => `/lessons/${lesson.id}/${render.file}`;
