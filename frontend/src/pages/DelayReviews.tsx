import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, ErrorNote, Input, PageHeader, Spinner } from "@/components/ui";
import { DeadlineMissModal, type EmployeeMissSummaryRow } from "@/components/DeadlineMissModal";
import { RequestRow } from "@/components/TaskAccountability";
import { EscalationBadge, fmtDay, PriorityChip, WHY, type DelayQueue, type ExtensionReq } from "@/components/task-ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const todayStr = () => new Date().toISOString().slice(0, 10);

/** Everything late that needs a head/manager: missing explanations, explanations to approve + assign new deadline, extension requests, and employee miss summary. */
export function DelayReviews() {
  const qc = useQueryClient();
  const { me } = useAuth();
  const tz = me?.user.timezone;
  const leadership = !!me?.roles.some((r) => r === "owner" || r === "ceo");
  const q = useQuery({ queryKey: ["delays", "queue"], queryFn: () => api<DelayQueue>("/delays/queue") });
  const reqs = useQuery({ queryKey: ["extension-requests"], queryFn: () => api<ExtensionReq[]>("/extension-requests") });
  const missSummaryQ = useQuery({
    queryKey: ["deadline-misses", "summary"],
    queryFn: () => api<EmployeeMissSummaryRow[]>("/deadline-misses/summary"),
  });

  const [dates, setDates] = useState<Record<number, string>>({});
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [missEmpId, setMissEmpId] = useState<number | null>(null);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  const reviewMut = useMutation({
    mutationFn: (b: { explanationId: number; decision: string; due_date?: string; comment?: string }) =>
      api(`/delay-reasons/${b.explanationId}/review`, {
        body: { decision: b.decision, due_date: b.due_date || null, comment: b.comment?.trim() || null },
      }),
    onSuccess: (_data, vars) => {
      setBannerMsg(
        vars.decision === "revised_deadline_approved"
          ? `Approved & assigned new deadline (${vars.due_date}). Email notifications sent to the employee, loop heads, CEO, and Founder.`
          : "Delay explanation decision recorded.",
      );
      qc.invalidateQueries({ queryKey: ["delays"] });
      qc.invalidateQueries({ queryKey: ["tasks"] });
      qc.invalidateQueries({ queryKey: ["deadline-misses"] });
    },
  });

  if (q.isLoading) return <Spinner />;
  const d = q.data ?? { missing: [], awaiting: [] };
  const summaryRows = missSummaryQ.data ?? [];

  return (
    <>
      <PageHeader
        title="Delays & extensions"
        subtitle={
          leadership
            ? "Approved & escalated delay reasons, reassigned deadlines, and organization-wide deadline miss tracking."
            : "Late work in your loop. Approve a delay reason and assign a new deadline date — everyone in the loop, CEO, and Founder will be notified by email."
        }
      />

      {bannerMsg && (
        <div className="mb-4 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          <span>{bannerMsg}</span>
          <button type="button" onClick={() => setBannerMsg(null)} className="text-emerald-600 hover:text-emerald-900">
            ✕
          </button>
        </div>
      )}

      <div className="space-y-5">
        <Card className="overflow-x-auto">
          <div className="p-4 pb-0">
            <h2 className="text-sm font-semibold">
              Overdue with no valid explanation <Badge tone={d.missing.length ? "red" : "grey"}>{d.missing.length}</Badge>
            </h2>
          </div>
          <table className="mt-2 w-full text-left text-sm">
            <tbody>
              {d.missing.map((m) => (
                <tr key={m.task_id} className="border-t border-slate-100">
                  <td className="p-3">
                    <Link to={`/tasks/${m.task_id}`} className="font-medium hover:underline">
                      {m.title}
                    </Link>
                    <div className="text-xs text-slate-500">
                      {m.task_no} · {m.assignee}
                      {m.assignee_id && (m.assignee_missed_count ?? 0) > 0 && (
                        <>
                          {" · "}
                          <button
                            type="button"
                            onClick={() => setMissEmpId(m.assignee_id!)}
                            className="font-semibold text-red-600 hover:underline"
                          >
                            Missed ×{m.assignee_missed_count}
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                  <td className="p-3"><PriorityChip priority={m.priority} /></td>
                  <td className="whitespace-nowrap p-3 text-xs text-red-700">due {fmtDay(m.due_at, tz)}</td>
                  <td className="p-3 text-xs text-slate-600">{WHY[m.why]?.replace("Your manager asked", "Manager asked").replace("your last", "their last") ?? m.why}</td>
                  <td className="p-3"><EscalationBadge level={m.escalation_level} /></td>
                </tr>
              ))}
              {d.missing.length === 0 && (
                <tr>
                  <td className="p-6 text-center text-slate-500">Everyone who is late has explained.</td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>

        <Card className="p-4">
          <h2 className="text-sm font-semibold">
            Explanations waiting for your decision <Badge tone={d.awaiting.length ? "orange" : "grey"}>{d.awaiting.length}</Badge>
          </h2>
          <ul className="mt-3 space-y-3">
            {d.awaiting.map((a) => {
              const suggestedDate = dates[a.explanation.id] ?? (a.explanation.expected_completion_at ? a.explanation.expected_completion_at.slice(0, 10) : "");
              const note = notes[a.explanation.id] ?? "";
              return (
                <li key={a.task_id} className="rounded-xl border border-slate-200 p-4 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link to={`/tasks/${a.task_id}`} className="font-semibold text-indigo-700 hover:underline">
                      {a.title}
                    </Link>
                    <span className="text-xs text-slate-500">
                      {a.task_no} · {a.assignee} · due {fmtDay(a.due_at, tz)}
                    </span>
                    <EscalationBadge level={a.escalation_level} />
                    {a.extension_count > 0 && <Badge tone="orange">Extended ×{a.extension_count}</Badge>}
                    {a.assignee_id && (a.assignee_missed_count ?? 0) > 0 && (
                      <button
                        type="button"
                        onClick={() => setMissEmpId(a.assignee_id!)}
                        className="rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-700 border border-red-200 hover:bg-red-100"
                      >
                        Missed ×{a.assignee_missed_count} (view history)
                      </button>
                    )}
                  </div>
                  <p className="mt-2 rounded-lg bg-slate-50 p-2.5 text-slate-800">{a.explanation.reason}</p>
                  <p className="mt-1.5 text-xs text-slate-500">
                    {a.explanation.progress_pct}% done · remaining: {a.explanation.remaining_work} · proposed finish:{" "}
                    <b>{fmtDay(a.explanation.expected_completion_at, tz)}</b>
                  </p>

                  {/* Approve Reason & Assign New Deadline inline controls */}
                  <div className="mt-3 flex flex-wrap items-end gap-2 rounded-lg border border-indigo-100 bg-indigo-50/40 p-3">
                    <div>
                      <label className="mb-1 block text-[11px] font-semibold text-slate-700">New Deadline Date</label>
                      <Input
                        type="date"
                        min={todayStr()}
                        value={suggestedDate}
                        onChange={(e) => setDates({ ...dates, [a.explanation.id]: e.target.value })}
                        className="w-full sm:w-40 bg-white py-1 text-xs"
                      />
                    </div>
                    <div className="min-w-0 w-full sm:w-auto sm:min-w-[200px] sm:flex-1">
                      <label className="mb-1 block text-[11px] font-semibold text-slate-700">Approval Note (optional)</label>
                      <Input
                        placeholder="Note shown in email to employee, CEO & Founder..."
                        value={note}
                        onChange={(e) => setNotes({ ...notes, [a.explanation.id]: e.target.value })}
                        className="bg-white py-1 text-xs"
                      />
                    </div>
                    <Button
                      className="bg-indigo-600 hover:bg-indigo-700 text-white py-1.5 text-xs"
                      disabled={reviewMut.isPending || !suggestedDate}
                      onClick={() =>
                        reviewMut.mutate({
                          explanationId: a.explanation.id,
                          decision: "revised_deadline_approved",
                          due_date: suggestedDate,
                          comment: note,
                        })
                      }
                    >
                      Approve & Assign New Deadline
                    </Button>
                    <Button
                      variant="outline"
                      className="py-1.5 text-xs"
                      disabled={reviewMut.isPending}
                      onClick={() =>
                        reviewMut.mutate({
                          explanationId: a.explanation.id,
                          decision: "accepted",
                          comment: note,
                        })
                      }
                    >
                      {leadership ? "Accept Only" : "Approve Reason Only"}
                    </Button>
                    <Link to={`/tasks/${a.task_id}`}>
                      <Button variant="ghost" className="py-1.5 text-xs">
                        Ask / Reject
                      </Button>
                    </Link>
                  </div>
                </li>
              );
            })}
            {d.awaiting.length === 0 && <li className="text-sm text-slate-500">Nothing is waiting.</li>}
          </ul>
          <div className="mt-2">
            <ErrorNote error={reviewMut.error} />
          </div>
        </Card>

        <Card className="p-4">
          <h2 className="text-sm font-semibold">
            Extension requests <Badge tone={reqs.data?.length ? "orange" : "grey"}>{reqs.data?.length ?? 0}</Badge>
          </h2>
          <ul className="mt-3 space-y-3">
            {reqs.data?.map((r) => (
              <li key={r.id}>
                <div className="mb-1 text-sm">
                  <Link to={`/tasks/${r.task_id}`} className="font-medium hover:underline">
                    {r.title}
                  </Link>{" "}
                  <span className="text-xs text-slate-500">
                    {r.task_no} · {r.assignee}
                  </span>
                </div>
                <RequestRow r={r} tz={tz} canDecide />
              </li>
            ))}
            {reqs.data?.length === 0 && <li className="text-sm text-slate-500">No pending requests.</li>}
          </ul>
        </Card>

        {/* Employee Deadline Miss Count & History Summary (Loop Heads, COO, CEO, Founder) */}
        <Card className="overflow-x-auto p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">Deadline Miss Tracker by Employee</h2>
              <p className="text-xs text-slate-500">
                Inspect how many times each employee missed a deadline, the reasons submitted, who approved them, and the reassigned dates.
              </p>
            </div>
          </div>
          {missSummaryQ.isLoading ? (
            <Spinner />
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/75 uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="p-2.5">Employee</th>
                  <th className="p-2.5">Department</th>
                  <th className="p-2.5">Total Missed</th>
                  <th className="p-2.5">New Deadlines Granted</th>
                  <th className="p-2.5">Currently Overdue</th>
                  <th className="p-2.5 text-right">Audit History</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summaryRows.map((row) => (
                  <tr key={row.employee_id} className="hover:bg-slate-50/70">
                    <td className="p-2.5">
                      <div className="font-semibold text-slate-900">{row.full_name}</div>
                      <div className="text-[11px] text-slate-400">
                        {row.employee_code} · {row.job_title ?? "Team Member"}
                      </div>
                    </td>
                    <td className="p-2.5 text-slate-600">{row.department_name ?? "—"}</td>
                    <td className="p-2.5">
                      {row.total_misses > 0 ? (
                        <Badge tone="red">Missed ×{row.total_misses}</Badge>
                      ) : (
                        <Badge tone="green">0 misses</Badge>
                      )}
                    </td>
                    <td className="p-2.5 font-medium text-emerald-700">{row.revised_deadlines_count}</td>
                    <td className="p-2.5 font-medium text-amber-700">{row.currently_overdue_count}</td>
                    <td className="p-2.5 text-right">
                      <Button variant="outline" className="py-1 px-2.5 text-xs" onClick={() => setMissEmpId(row.employee_id)}>
                        View Reasons & Dates
                      </Button>
                    </td>
                  </tr>
                ))}
                {summaryRows.length === 0 && (
                  <tr>
                    <td colSpan={6} className="p-6 text-center text-slate-500">
                      No employee deadline records in scope.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      {missEmpId !== null && <DeadlineMissModal employeeId={missEmpId} tz={tz} onClose={() => setMissEmpId(null)} />}
    </>
  );
}
