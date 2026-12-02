import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { getToken } from "../lib/token";
import { hrPriorities, hrPriorityOrder } from "../lib/hrScreening";
import { pythonAiInterviewPath } from "../lib/pythonAiInterview";

type ResumeCase = {
  page: number;
  title: string;
  priority: (typeof hrPriorityOrder)[number];
  questions: { question: string; answer: string }[];
  verify: string;
};

type InterviewResume = { cases: ResumeCase[]; pdf: boolean };
const resumePath = `${pythonAiInterviewPath}/resume`;

export function PrivateInterviewResume({ token }: { token: string }) {
  const { data, isSuccess } = useQuery({
    queryKey: ["private-interview-resume", token],
    gcTime: 0,
    retry: false,
    queryFn: async ({ signal }) => (
      await api.get<InterviewResume | null>(resumePath, {
        signal,
        headers: { Authorization: `Bearer ${token}` },
      })
    ).data,
  });
  const [opening, setOpening] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  async function openPdf(page?: number) {
    if (pending.current) return;
    setError("");
    const tab = window.open("about:blank", "_blank");
    if (!tab) {
      setError("Разреши открытие новой вкладки и попробуй снова.");
      return;
    }
    tab.opener = null;
    const controller = new AbortController();
    pending.current = controller;
    setOpening(true);
    try {
      const { data: pdf } = await api.get<Blob>(`${resumePath}/pdf`, {
        responseType: "blob",
        signal: controller.signal,
        headers: { Authorization: `Bearer ${token}` },
      });
      if (controller.signal.aborted || getToken() !== token || tab.closed) {
        tab.close();
        return;
      }
      if (pdf.type !== "application/pdf") throw new Error("Unexpected file type");
      const url = URL.createObjectURL(pdf);
      window.setTimeout(() => URL.revokeObjectURL(url), 5 * 60 * 1000);
      tab.location.replace(page ? `${url}#page=${page}` : url);
    } catch {
      tab.close();
      if (!controller.signal.aborted) setError("Не удалось открыть PDF. Попробуй ещё раз.");
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setOpening(false);
    }
  }

  if (!isSuccess || !data) return null;

  return (
    <section className="interview-evidence interview-agent-guide" lang="ru" aria-labelledby="interview-resume-title">
      <div className="interview-evidence-body">
        <h2 className="font-display text-xl font-bold text-ink" id="interview-resume-title">По моему резюме</h2>
        {data.pdf && (
          <button type="button" className="cheatsheet-action cheatsheet-action-primary"
            disabled={opening} onClick={() => void openPdf()}>
            {opening ? "Открываем PDF…" : "Посмотреть PDF · 8 листов"}
          </button>
        )}
        {error && <p role="alert">{error}</p>}
        <details className="interview-evidence">
          <summary>Вопросы по резюме <span className="cheatsheet-page-count">{data.cases.length} кейсов</span></summary>
          <div className="interview-evidence-body interview-agent-guide-content">
            <p>Приоритет — ориентир для подготовки. В PDF показаны варианты реализации и схемы для разбора на интервью.</p>
            {hrPriorityOrder.map((priority) => {
              const cases = data.cases.filter((item) => item.priority === priority);
              if (cases.length === 0) return null;
              return (
                <section className="interview-group" key={priority}>
                  <h2 className="font-display">{hrPriorities[priority].title}</h2>
                  {cases.map(({ page, title, questions, verify }) => (
                    <article className="interview-question" key={page}>
                      <h3>{title}</h3>
                      {questions.map(({ question, answer }) => (
                        <details className="interview-personal" key={question}>
                          <summary>{question}</summary>
                          <p>{answer}</p>
                        </details>
                      ))}
                      <p className="interview-followup"><strong>Что вспомнить по проекту</strong> {verify}</p>
                      {data.pdf && (
                        <button type="button" className="cheatsheet-action cheatsheet-action-secondary"
                          disabled={opening} onClick={() => void openPdf(page)}>
                          Открыть лист {page} в PDF
                        </button>
                      )}
                    </article>
                  ))}
                </section>
              );
            })}
          </div>
        </details>
      </div>
    </section>
  );
}
