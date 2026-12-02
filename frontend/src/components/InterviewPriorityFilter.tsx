import { hrPriorities, hrPriorityOrder, type InterviewPrepPriority } from "../lib/hrScreening";

export function InterviewPriorityFilter({
  counts, value, onChange,
}: {
  counts: Record<InterviewPrepPriority, number>;
  value: InterviewPrepPriority | null;
  onChange: (value: InterviewPrepPriority | null) => void;
}) {
  const total = hrPriorityOrder.reduce((sum, priority) => sum + counts[priority], 0);

  return (
    <div className="interview-priority-filter" role="group" aria-label="Приоритет подготовки">
      {[null, ...hrPriorityOrder].map((priority) => (
        <button key={priority ?? "all"} type="button" aria-pressed={value === priority} onClick={() => onChange(priority)}>
          {priority ? hrPriorities[priority] : "Все"}{" "}
          <span className="interview-filter-count">{priority ? counts[priority] : total}</span>
        </button>
      ))}
    </div>
  );
}
