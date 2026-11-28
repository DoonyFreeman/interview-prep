import { describe, expect, it } from "vitest";
import { filterHrQuestions, type HrStage } from "./hrScreening";

const stages: HrStage[] = [
  {
    id: 1,
    title: "Работа в команде",
    questions: [{
      id: 1,
      question: "Как давали обратную связь?",
      answer: "Мы обсуждали итоги на встрече.",
      priority: "common",
      followUp: "Подготовь пример из отчёта.",
    }],
  },
  {
    id: 2,
    title: "Опыт",
    questions: [{
      id: 2,
      question: "Чем гордишься?",
      answer: "Сделал отчёт.",
      priority: "frequent",
    }],
  },
];

describe("HR screening question filters", () => {
  it("combines topic and case-insensitive search across question fields", () => {
    expect(filterHrQuestions(stages, undefined, "команде ОТЧЕТ").map(({ id }) => id)).toEqual([1]);
    expect(filterHrQuestions(stages, stages[1], "отчет").map(({ id }) => id)).toEqual([2]);
    expect(filterHrQuestions(stages, stages[1], "команде отчет")).toEqual([]);
    expect(filterHrQuestions(stages, undefined, "   ")).toHaveLength(2);
  });
});
