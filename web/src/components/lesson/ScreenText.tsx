import type { Screen } from "@/lib/flow";
import { downloadUrl, type Lesson } from "@/lib/lessons";
import ExerciseScreen from "./ExerciseScreen";
import MistakesScreen from "./MistakesScreen";
import ReviewScreen from "./ReviewScreen";
import StartScreen from "./StartScreen";
import StepScreen from "./StepScreen";

interface ScreenTextProps {
  lesson: Lesson;
  screen: Screen;
  /** how many hints of the exercise are open */
  hintsShown: number;
  onShowHint(): void;
  /** plays the step's change once more; left out when there is nothing to see */
  onWatchAgain?(): void;
}

/** What a screen says, under or beside the model. */
export default function ScreenText({ lesson, screen, hintsShown, onShowHint, onWatchAgain }: ScreenTextProps) {
  switch (screen.kind) {
    case "start":
      return <StartScreen lesson={lesson} />;
    case "step": {
      const step = lesson.steps[screen.number - 1];
      return <StepScreen step={step} number={screen.number} downloadUrl={step.download && downloadUrl(lesson, step.download)} onWatchAgain={onWatchAgain} />;
    }
    case "mistakes":
      return <MistakesScreen mistakes={lesson.mistakes} />;
    case "exercise":
      return <ExerciseScreen lesson={lesson} hintsShown={hintsShown} onShowHint={onShowHint} />;
    case "review":
      return <ReviewScreen cards={lesson.cards} />;
  }
}
