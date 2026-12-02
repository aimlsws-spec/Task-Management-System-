import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CalendarCheck2, Clock, X } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, ErrorNote, Spinner } from "@/components/ui";
import { DECISION_LABEL, fmtDateTime, fmtDay, PriorityChip, StatusBadge } from "@/components/task-ui";
import { api } from "@/lib/api";

export type MissHistoryItem = {
  task_id: number;
  task_no: string;
  title: string;
  task_status: string;
  priority: string;
  company_name?: string | null;
  department_name?: string | null;
  deadline_version: number;
  missed_due_at: string | null;
  reason: string | null;
  progress_pct: number;
  work_completed?: string | null;
  remaining_work?: string | null;
  expected_completion_at?: string | null;
  submitted_at?: string | null;
  review_decision?: string | null;
  reviewed_by?: string | null;
  review_comment?: string | null;
  reviewed_at?: string | null;
  new_due_at?: string | null;
};

export type EmployeeMissHistory = {
  employee_id: number | null;
  full_name: string;
  employee_code: string;
  job_title: string | null;
  total_misses: number;
  currently_overdue: number;
  revised_deadlines_count: number;
  items: MissHistoryItem[];
};

export type EmployeeMissSummaryRow = {
  employee_id: number;
  full_name: string;
  employee_code: string;
  job_title: string | null;
  department_name: string | null;
  total_misses: number;
  revised_deadlines_count: number;
  currently_overdue_count: number;
  latest_miss_at: string | null;
};

export function DeadlineMissModal({
  employeeId,
  tz,
  onClose,
}: {
  employeeId: number | "me";
  tz?: string;
  onClose: () => void;
}) {
  const endpoint = employeeId === "me" ? "/me/deadline-misses" : `/employees/${employeeId}/deadline-misses`;
  const q = useQuery({
    queryKey: ["deadline-misses", employeeId],
    queryFn: () => api<EmployeeMissHistory>(endpoint),
  });

  const data = q.data;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-900/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Deadline miss history"
    >
      <Card className="my-4 w-full max-w-4xl p-4 shadow-2xl sm:my-6 sm:p-6">
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <AlertTriangle size={18} className="text-red-600" />
              <h2 className="text-base font-bold text-slate-900">
                {employeeId === "me" ? "My Missed Deadlines & New Dates" : `Deadline Miss History · ${data?.full_name ?? "Employee"}`}
              </h2>
            </div>
            {data && (
              <p className="mt-1 text-xs text-slate-500">
                {data.employee_code ? `${data.employee_code} · ` : ""}
                {data.job_title ?? "Team Member"}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X size={18} />
          </button>
        </div>

        {q.isLoading ? (
          <div className="py-10 flex justify-center">
            <Spinner />
          </div>
        ) : q.error ? (
          <div className="py-4">
            <ErrorNote error={q.error} />
          </div>
        ) : data ? (
          <div className="mt-4 space-y-5">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-red-200 bg-red-50/50 p-3 text-center">
                <div className="text-2xl font-bold text-red-700">{data.total_misses}</div>
                <div className="text-xs font-medium text-red-800">Total Deadlines Missed</div>
              </div>
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-center">
                <div className="text-2xl font-bold text-emerald-700">{data.revised_deadlines_count}</div>
                <div className="text-xs font-medium text-emerald-800">New Deadlines Granted</div>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-3 text-center">
                <div className="text-2xl font-bold text-amber-700">{data.currently_overdue}</div>
                <div className="text-xs font-medium text-amber-800">Currently Overdue Tasks</div>
              </div>
            </div>

            {data.items.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-8 text-center text-sm text-slate-500">
                No missed deadlines recorded. Great on-time track record!
              </div>
            ) : (
              <div className="max-h-[58vh] space-y-3 overflow-y-auto pr-1">
                {data.items.map((item, idx) => (
                  <div key={`${item.task_id}-${item.deadline_version}-${idx}`} className="rounded-xl border border-slate-200 bg-white p-4 text-sm shadow-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <Link
                          to={`/tasks/${item.task_id}`}
                          onClick={onClose}
                          className="font-semibold text-indigo-700 hover:underline"
                        >
                          {item.title}
                        </Link>
                        <span className="font-mono text-xs text-slate-400">{item.task_no}</span>
                        <Badge tone="grey">Deadline v{item.deadline_version}</Badge>
                        <StatusBadge status={item.task_status} />
                        <PriorityChip priority={item.priority} />
                      </div>
                      {item.department_name && (
                        <span className="text-xs text-slate-500">{item.department_name}</span>
                      )}
                    </div>

                    <div className="mt-3 grid gap-2 sm:grid-cols-2 text-xs">
                      <div className="flex items-center gap-1.5 rounded-lg bg-red-50 px-3 py-2 text-red-800">
                        <Clock size={14} className="shrink-0" />
                        <span>
                          <b>Missed Deadline:</b> {fmtDay(item.missed_due_at, tz)}
                        </span>
                      </div>
                      <div
                        className={`flex items-center gap-1.5 rounded-lg px-3 py-2 ${
                          item.new_due_at
                            ? "bg-emerald-50 text-emerald-800"
                            : "bg-slate-50 text-slate-600"
                        }`}
                      >
                        <CalendarCheck2 size={14} className="shrink-0" />
                        <span>
                          <b>New Assigned Deadline:</b>{" "}
                          {item.new_due_at ? fmtDay(item.new_due_at, tz) : "Not reassigned yet"}
                        </span>
                      </div>
                    </div>

                    <div className="mt-3 rounded-lg border border-slate-100 bg-slate-50/70 p-3 text-xs">
                      <div className="font-semibold text-slate-700">
                        Reason Added:{" "}
                        <span className="font-normal text-slate-800">
                          {item.reason ?? "No delay explanation submitted yet."}
                        </span>
                      </div>
                      {item.submitted_at && (
                        <div className="mt-1 text-[11px] text-slate-400">
                          Submitted {fmtDateTime(item.submitted_at, tz)} · Progress at submission: {item.progress_pct}%
                        </div>
                      )}
                    </div>

                    {item.review_decision && (
                      <div className="mt-2 flex flex-wrap items-center gap-2 rounded-lg bg-indigo-50/70 px-3 py-2 text-xs text-indigo-950">
                        <Badge tone={item.new_due_at ? "green" : item.review_decision === "rejected" ? "red" : "blue"}>
                          {DECISION_LABEL[item.review_decision] ?? item.review_decision.replace(/_/g, " ")}
                        </Badge>
                        <span>
                          by <b>{item.reviewed_by ?? "Reviewer"}</b>
                        </span>
                        {item.review_comment && <span className="text-slate-600">— “{item.review_comment}”</span>}
                        {item.reviewed_at && (
                          <span className="ml-auto text-[11px] text-slate-400">{fmtDateTime(item.reviewed_at, tz)}</span>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : null}

        <div className="mt-5 flex justify-end border-t border-slate-100 pt-3">
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
        </div>
      </Card>
    </div>
  );
}
