import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const hrScreeningPath = "/cheatsheets/hr-screening";
export const hrScreeningTitle = "HR-скрининг Python Backend / AI Engineer";

export const hrPriorities = {
  frequent: { title: "Чаще всего", description: "Подготовь ответы на типичные вопросы первого звонка." },
  common: { title: "Довольно часто", description: "Подготовь примеры из проектов и командной работы." },
  situational: { title: "По ситуации", description: "Повтори уточнения, которые зависят от роли и хода разговора." },
} as const;

export const hrPriorityOrder = ["frequent", "common", "situational"] as const;
type HrPriority = (typeof hrPriorityOrder)[number];

type HrQuestion = {
  id: number;
  question: string;
  answer: string;
  priority: HrPriority;
  followUp?: string;
};

export type HrStage = { id: number; title: string; questions: HrQuestion[] };
export type HrCheatsheet = { stages: HrStage[]; notes: string[] };

export function useHrCheatsheet(token: string | null) {
  return useQuery({
    queryKey: ["private-hr-cheatsheet", token],
    enabled: Boolean(token),
    gcTime: 0,
    retry: false,
    queryFn: async ({ signal }) =>
      (await api.get<HrCheatsheet | null>(hrScreeningPath, {
        signal,
        headers: { Authorization: `Bearer ${token}` },
      })).data,
  });
}

export function filterHrQuestions(stages: HrStage[], selectedStage: HrStage | undefined, query: string) {
  const normalize = (value: string) => value.toLowerCase().replaceAll("ё", "е");
  const words = normalize(query.trim()).split(/\s+/).filter(Boolean);
  return (selectedStage ? [selectedStage] : stages).flatMap(({ title, questions }) =>
    questions.flatMap((question) => {
      const text = normalize([title, question.question, question.answer, question.followUp].join(" "));
      return words.every((word) => text.includes(word)) ? [{ ...question, stage: title }] : [];
    }),
  );
}
