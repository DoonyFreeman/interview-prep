import { useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import { InterviewPriorityFilter } from "../components/InterviewPriorityFilter";
import { useAuth } from "../auth/AuthContext";
import {
  filterHrQuestions,
  hrPriorities,
  hrPriorityOrder,
  hrScreeningTitle,
  useHrCheatsheet,
  type HrCheatsheet,
  type InterviewPrepPriority,
} from "../lib/hrScreening";
import "../components/cheatsheets.css";
import "../components/python-ai-interview.css";

function HrQuestions({ sheet }: { sheet: HrCheatsheet }) {
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState("");
  const [priority, setPriority] = useState<InterviewPrepPriority | null>(null);
  const resultsRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const stage = sheet.stages.find(({ id }) => String(id) === params.get("topic"));
  const filteredQuestions = filterHrQuestions(sheet.stages, stage, query);
  const byPriority = {
    frequent: filteredQuestions.filter((item) => item.priority === "frequent"),
    common: filteredQuestions.filter((item) => item.priority === "common"),
    situational: filteredQuestions.filter((item) => item.priority === "situational"),
  };
  const visiblePriorities = priority ? [priority] : hrPriorityOrder;
  const visibleCount = priority ? byPriority[priority].length : filteredQuestions.length;
  const total = sheet.stages.reduce((count, group) => count + group.questions.length, 0);

  function showResultsStart() {
    const results = resultsRef.current;
    if (results && results.getBoundingClientRect().top < 80) {
      results.scrollIntoView({ block: "start" });
    }
  }

  function selectStage(id?: number) {
    const next = new URLSearchParams(params);
    if (id === undefined) next.delete("topic");
    else next.set("topic", String(id));
    setParams(next, { preventScrollReset: true });
  }

  return (
    <>
      <header className="interview-header">
        <h1 className="font-display">{hrScreeningTitle}</h1>
        <p className="interview-description">
          Вопросы первого звонка с рекрутером и готовые ответы на основе твоего опыта.
          Частотность — ориентир для подготовки по типичным сценариям HR-скрининга.
        </p>
      </header>
      {sheet.notes.length > 0 && (
        <details className="interview-evidence">
          <summary>Что проверить перед звонком</summary>
          <div className="interview-evidence-body">
            <ul className="hr-screening-notes">{sheet.notes.map((note) => <li key={note}>{note}</li>)}</ul>
          </div>
        </details>
      )}

      <div className="interview-layout">
        <aside className="interview-filters" aria-label="Фильтры вопросов">
          <label htmlFor="hr-screening-search">Поиск по вопросам и ответам</label>
          <input
            id="hr-screening-search"
            ref={searchRef}
            type="search"
            value={query}
            placeholder="Например, команда"
            onChange={(event) => {
              showResultsStart();
              setQuery(event.target.value);
            }}
          />
          <div className="interview-topics" role="group" aria-label="Разделы">
            <button type="button" aria-pressed={!stage} onClick={() => {
              showResultsStart();
              selectStage();
            }}>
              Все разделы
            </button>
            {sheet.stages.map(({ id, title }) => (
              <button key={id} type="button" aria-pressed={stage?.id === id} onClick={() => {
                showResultsStart();
                selectStage(id);
              }}>
                {title}
              </button>
            ))}
          </div>
        </aside>

        <div className="interview-results" ref={resultsRef}>
          <InterviewPriorityFilter value={priority} onChange={setPriority}
            counts={{ frequent: byPriority.frequent.length, common: byPriority.common.length, situational: byPriority.situational.length }}
          />
          <p className="interview-count" role="status">Вопросов {visibleCount} из {total}</p>
          {visibleCount === 0 && (
            <div className="interview-empty">
              <p>По этому запросу вопросов нет.</p>
              <button type="button" className="cheatsheet-action cheatsheet-action-secondary" onClick={() => {
                setQuery("");
                setPriority(null);
                selectStage();
                searchRef.current?.focus();
              }}>
                Сбросить фильтры
              </button>
            </div>
          )}
          {visiblePriorities.map((priority) => {
            const questions = byPriority[priority];
            if (questions.length === 0) return null;
            return (
              <section key={priority} className="interview-group" aria-labelledby={`hr-${priority}`}>
                <h2 className="font-display" id={`hr-${priority}`}>{hrPriorities[priority]}</h2>
                {questions.map(({ id, stage, question, answer, followUp }) => (
                  <details className="interview-question interview-rehearsal" key={id} open={id === 1}>
                    <summary>
                      <span className="interview-question-meta">{stage}</span>
                      <span className="interview-rehearsal-title">{question}</span>
                    </summary>
                    <div className="interview-rehearsal-answer">
                      <p>{answer}</p>
                      {followUp && <p className="interview-followup"><strong>Что подготовить</strong> {followUp}</p>}
                    </div>
                  </details>
                ))}
              </section>
            );
          })}
        </div>
      </div>
    </>
  );
}

export function HrScreeningPage() {
  const { token } = useAuth();
  const { data, isSuccess, isError, isPending, refetch } = useHrCheatsheet(token);
  const [suspended, setSuspended] = useState(false);

  useLayoutEffect(() => {
    window.scrollTo(0, 0);

    // Drop private content before a back/forward snapshot and recheck the session on restore.
    function hidePrivateContent(event: PageTransitionEvent) {
      if (event.persisted) flushSync(() => setSuspended(true));
    }
    function reloadOnRestore(event: PageTransitionEvent) {
      if (event.persisted) window.location.reload();
    }
    window.addEventListener("pagehide", hidePrivateContent);
    window.addEventListener("pageshow", reloadOnRestore);
    return () => {
      window.removeEventListener("pagehide", hidePrivateContent);
      window.removeEventListener("pageshow", reloadOnRestore);
    };
  }, []);

  return (
    <div className="cheatsheet-reader interview-reader" lang="ru">
      <Link to="/cheatsheets" className="cheatsheet-back-link">
        <span aria-hidden="true">←</span> Все шпаргалки
      </Link>
      {token && !suspended && isSuccess && data ? <HrQuestions key={token} sheet={data} /> : (
        <header className="interview-header">
          <h1 className="font-display">{hrScreeningTitle}</h1>
          {suspended || (token && isPending) ? <p role="status">Загружаем шпаргалку…</p> : isError ? (
            <div role="alert">
              <p>Не удалось загрузить шпаргалку.</p>
              <button type="button" className="cheatsheet-action cheatsheet-action-secondary" onClick={() => void refetch()}>
                Повторить
              </button>
            </div>
          ) : <p>Шпаргалка недоступна для этого аккаунта.</p>}
        </header>
      )}
    </div>
  );
}
