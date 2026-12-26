import type { Lesson } from "@/lib/lessons";
import { wholeIds } from "@/lib/wholeIds";
import { ScreenTitle } from "../LessonParts";

export default function MistakesScreen({ mistakes }: Pick<Lesson, "mistakes">) {
  return (
    <>
      <ScreenTitle>Common mistakes</ScreenTitle>
      <ul className="mt-4 grid gap-5">
        {mistakes.map(({ problem, fix }) => (
          <li key={problem} className="leading-relaxed">
            <p className="font-semibold">{wholeIds(problem)}</p>
            <p className="mt-1 text-muted">{wholeIds(fix)}</p>
          </li>
        ))}
      </ul>
    </>
  );
}
