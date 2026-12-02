import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { getToken } from "../lib/token";
import { InterviewPriorityFilter } from "./InterviewPriorityFilter";
import { hrPriorities, hrPriorityOrder, type InterviewPrepPriority } from "../lib/hrScreening";
import { pythonAiInterviewPath } from "../lib/pythonAiInterview";

type ResumeCase = {
  page: number;
  title: string;
  priority: InterviewPrepPriority;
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
  const [priority, setPriority] = useState<InterviewPrepPriority | null>(null);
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
  const byPriority = {
    frequent: data.cases.filter((item) => item.priority === "frequent"),
    common: data.cases.filter((item) => item.priority === "common"),
    situational: data.cases.filter((item) => item.priority === "situational"),
  };
  const visiblePriorities = priority ? [priority] : hrPriorityOrder;

  return (
    <section className="interview-evidence interview-agent-guide interview-resume" lang="ru" aria-labelledby="interview-resume-title">
      <div className="interview-resume-body">
        <header className="interview-resume-header">
          <div>
            <h2 className="font-display" id="interview-resume-title">По моему резюме</h2>
            <p>Вопросы о твоих проектах, личном вкладе и результатах.</p>
          </div>
          {data.pdf && (
            <button type="button" className="cheatsheet-action cheatsheet-action-primary"
              disabled={opening} onClick={() => void openPdf()}>
              {opening ? "Открываем PDF…" : "Посмотреть PDF · 8 листов"}
            </button>
          )}
        </header>
        {error && <p role="alert">{error}</p>}
        <details className="interview-evidence" open>
          <summary>Вопросы по резюме <span className="cheatsheet-page-count">Кейсы · {data.cases.length}</span></summary>
          <div className="interview-evidence-body interview-agent-guide-content">
            <p>Приоритет — ориентир для подготовки. В PDF показаны варианты реализации и схемы для разбора на интервью.</p>
            <InterviewPriorityFilter value={priority} onChange={setPriority}
              counts={{ frequent: byPriority.frequent.length, common: byPriority.common.length, situational: byPriority.situational.length }}
            />
            {visiblePriorities.map((groupPriority) => {
              const cases = byPriority[groupPriority];
              if (cases.length === 0) return priority === null ? null : (
                <p key={groupPriority} role="status">Кейсов с таким приоритетом пока нет.</p>
              );
              return (
                <section className="interview-group" key={groupPriority}>
                  <h3 className="interview-resume-priority font-display">{hrPriorities[groupPriority]}</h3>
                  {cases.map(({ page, title, questions, verify }) => (
                    <article className="interview-question" key={page}>
                      <header className="interview-resume-case-header">
                        <h4 className="interview-resume-case-title">{title}</h4>
                        {data.pdf && (
                          <button type="button" className="cheatsheet-action cheatsheet-action-secondary"
                            aria-label={`Открыть лист ${page} в PDF`}
                            disabled={opening} onClick={() => void openPdf(page)}>
                            Лист {page} <span aria-hidden="true">↗</span>
                          </button>
                        )}
                      </header>
                      {questions.map(({ question, answer }) => (
                        <details className="interview-personal" key={question} open>
                          <summary>{question}</summary>
                          <p>{answer}</p>
                        </details>
                      ))}
                      <p className="interview-followup"><strong>Что вспомнить по проекту</strong> {verify}</p>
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
