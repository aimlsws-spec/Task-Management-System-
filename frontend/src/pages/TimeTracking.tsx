import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Clock, Pause, Play, Plus, Square, Trash2, Users } from "lucide-react";
import { Fragment, useEffect, useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Card, EmptyState, ErrorNote, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { fmtClock, fmtDuration, type ActiveTimer, type DailySummaryResponse, type TaskPage } from "@/components/task-ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type ProjectItem = { id: number; code: string; name: string; company_id?: number };

export function TimeTracking() {
  const { me } = useAuth();
  const qc = useQueryClient();
  const today = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const [targetDate, setTargetDate] = useState(today);
  const [projectFilter, setProjectFilter] = useState("");
  const [search, setSearch] = useState("");
  const [expandedEmp, setExpandedEmp] = useState<number | null>(null);

  // Quick manual entry state
  const [showManual, setShowManual] = useState(false);
  const [mTargetType, setMTargetType] = useState<"task" | "project">("task");
  const [mTaskId, setMTaskId] = useState("");
  const [mProjectId, setMProjectId] = useState("");
  const [mHours, setMHours] = useState("1");
  const [mMinutes, setMMinutes] = useState("0");
  const [mDate, setMDate] = useState(today);
  const [mNote, setMNote] = useState("");
  const [mSaved, setMSaved] = useState<string | null>(null);

  const isLeaderView = (me?.rank ?? 0) >= 40; // SubHead (40), Dept Head (50), Manager (70), CEO (90), Founder (120)

  const activeQ = useQuery({
    queryKey: ["time", "active"],
    queryFn: () => api<ActiveTimer>("/time/active"),
    refetchInterval: 45_000,
    refetchIntervalInBackground: false,
  });

  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!activeQ.data?.active) return;
    const id = window.setInterval(() => setTick((t) => t + 1), 1000);
    return () => window.clearInterval(id);
  }, [activeQ.data?.active?.time_log_id]);

  const summaryQ = useQuery({
    queryKey: ["time", "daily-summary", targetDate, projectFilter],
    queryFn: () =>
      api<DailySummaryResponse>("/time/daily-summary", {
        params: { target_date: targetDate, project_id: projectFilter || undefined },
      }),
    refetchInterval: 45_000,
    refetchIntervalInBackground: false,
  });

  const myTasksQ = useQuery({
    queryKey: ["tasks", "mine-open-for-time"],
    queryFn: () => api<TaskPage>("/tasks", { params: { mine: "true", page_size: 100 } }),
    enabled: Boolean(me?.employee),
  });
  const projectsQ = useQuery({
    queryKey: ["projects"],
    queryFn: () => api<ProjectItem[]>("/projects"),
  });

  const refreshAll = () => {
    for (const k of ["time", "task", "tasks", "project", "projects"]) {
      void qc.invalidateQueries({ queryKey: [k] });
    }
  };

  const pauseActive = useMutation({
    mutationFn: () => {
      const a = activeQ.data?.active;
      if (!a) throw new Error("No running timer");
      return api(a.task ? `/tasks/${a.task.id}/pause` : `/projects/${a.project!.id}/pause`, { body: {} });
    },
    onSuccess: refreshAll,
  });

  const stopActive = useMutation({
    mutationFn: () => {
      const a = activeQ.data?.active;
      if (!a) throw new Error("No running timer");
      return api(a.task ? `/tasks/${a.task.id}/stop` : `/projects/${a.project!.id}/stop`, { body: {} });
    },
    onSuccess: refreshAll,
  });

  const addManual = useMutation({
    mutationFn: () =>
      api("/time/manual-daily", {
        body: {
          task_id: mTargetType === "task" && mTaskId ? Number(mTaskId) : null,
          project_id: mTargetType === "project" && mProjectId ? Number(mProjectId) : null,
          hours: Number(mHours || 0),
          minutes: Number(mMinutes || 0),
          work_date: mDate || today,
          note: mNote.trim(),
        },
      }),
    onSuccess: () => {
      setMNote("");
      setMSaved("Manual daily hours saved.");
      setShowManual(false);
      refreshAll();
    },
  });

  const removeManual = useMutation({
    mutationFn: (id: number) => api(`/time/logs/${id}`, { method: "DELETE" }),
    onSuccess: refreshAll,
  });

  const rows = useMemo(() => {
    const emps = summaryQ.data?.employees ?? [];
    const q = search.trim().toLowerCase();
    if (!q) return emps;
    return emps.filter(
      (e) =>
        e.full_name.toLowerCase().includes(q) ||
        e.employee_code.toLowerCase().includes(q) ||
        (e.department_name ?? "").toLowerCase().includes(q),
    );
  }, [summaryQ.data, search]);

  const active = activeQ.data?.active;
  const activeElapsed = active ? active.elapsed_seconds + tick : 0;
  const s = summaryQ.data?.summary;

  return (
    <>
      <PageHeader
        title="Daily Hours & Time Tracker"
        subtitle={
          isLeaderView
            ? "Track today's active timer & manual hours across your team, average hours/day, and per-task/project effort."
            : "Start, pause, or end your timer on tasks/projects — or add today's hours manually if you forgot."
        }
        actions={
          me?.employee && (
            <Button onClick={() => { setMSaved(null); setShowManual((v) => !v); }}>
              <Plus size={15} /> {showManual ? "Close Manual Form" : "Log Today's Hours Manually"}
            </Button>
          )
        }
      />

      {active && (
        <Card className="mb-5 border-emerald-200 bg-emerald-50/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="grid h-10 w-10 place-items-center rounded-full bg-emerald-600 text-white">
                <Clock size={18} />
              </div>
              <div>
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-emerald-800">
                  <span className="h-2 w-2 rounded-full bg-emerald-600 animate-pulse" />
                  Running Timer · {fmtClock(activeElapsed)}
                </div>
                <div className="mt-0.5 text-sm font-semibold text-slate-900">
                  {active.task ? (
                    <Link to={`/tasks/${active.task.id}`} className="hover:underline">
                      {active.task.task_no} · {active.task.title}
                    </Link>
                  ) : active.project ? (
                    <Link to={`/projects/${active.project.id}`} className="hover:underline">
                      [{active.project.code}] {active.project.name}
                    </Link>
                  ) : "Active work"}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="outline" disabled={pauseActive.isPending} onClick={() => pauseActive.mutate()}>
                <Pause size={14} /> Pause
              </Button>
              <Button variant="danger" disabled={stopActive.isPending} onClick={() => stopActive.mutate()}>
                <Square size={14} /> End
              </Button>
            </div>
          </div>
          <ErrorNote error={pauseActive.error ?? stopActive.error} />
        </Card>
      )}

      {mSaved && <p className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm text-emerald-800">{mSaved}</p>}

      {showManual && me?.employee && (
        <Card className="mb-5 p-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">Manual Daily Hours Entry (Forgot Start / End?)</h2>
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              addManual.mutate();
            }}
            className="grid gap-3 sm:grid-cols-4"
          >
            <Field label="Log against">
              <Select value={mTargetType} onChange={(e) => setMTargetType(e.target.value as "task" | "project")}>
                <option value="task">Assigned Task</option>
                <option value="project">Assigned Project</option>
              </Select>
            </Field>
            {mTargetType === "task" ? (
              <div className="sm:col-span-3">
                <Field label="Choose task">
                  <Select required value={mTaskId} onChange={(e) => setMTaskId(e.target.value)}>
                    <option value="">Select task…</option>
                    {(myTasksQ.data?.items ?? []).map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.task_no} · {t.title} {t.project ? `(${t.project})` : ""}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
            ) : (
              <div className="sm:col-span-3">
                <Field label="Choose project">
                  <Select required value={mProjectId} onChange={(e) => setMProjectId(e.target.value)}>
                    <option value="">Select project…</option>
                    {(projectsQ.data ?? []).map((p) => (
                      <option key={p.id} value={p.id}>
                        [{p.code}] {p.name}
                      </option>
                    ))}
                  </Select>
                </Field>
              </div>
            )}
            <Field label="Hours (0–16)">
              <Input type="number" min={0} max={16} required value={mHours} onChange={(e) => setMHours(e.target.value)} />
            </Field>
            <Field label="Minutes (0–59)">
              <Input type="number" min={0} max={59} required value={mMinutes} onChange={(e) => setMMinutes(e.target.value)} />
            </Field>
            <Field label="Date worked">
              <Input type="date" max={today} required value={mDate} onChange={(e) => setMDate(e.target.value)} />
            </Field>
            <div className="flex flex-wrap items-end gap-1.5">
              {[
                { label: "30m", h: "0", m: "30" },
                { label: "1h", h: "1", m: "0" },
                { label: "2h", h: "2", m: "0" },
                { label: "4h", h: "4", m: "0" },
              ].map((q) => (
                <button
                  key={q.label}
                  type="button"
                  onClick={() => { setMHours(q.h); setMMinutes(q.m); }}
                  className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-indigo-50 hover:text-indigo-700 cursor-pointer"
                >
                  {q.label}
                </button>
              ))}
            </div>
            <div className="sm:col-span-4">
              <Field label="Work note (required)">
                <Input required minLength={3} value={mNote} onChange={(e) => setMNote(e.target.value)} placeholder="Describe what you worked on today..." />
              </Field>
            </div>
            <div className="sm:col-span-4 flex items-center gap-2">
              <Button type="submit" disabled={addManual.isPending}>{addManual.isPending ? "Saving…" : "Submit Daily Hours"}</Button>
              <Button type="button" variant="outline" onClick={() => setShowManual(false)}>Cancel</Button>
            </div>
          </form>
          <div className="mt-2"><ErrorNote error={addManual.error} /></div>
        </Card>
      )}

      {s && (
        <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Card className="p-4">
            <div className="text-xs text-slate-500">{targetDate === today ? "Total Hours Today" : `Hours on ${targetDate}`}</div>
            <div className="mt-1 text-2xl font-semibold text-brand-ink">{fmtDuration(s.total_today_seconds)}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-500">Employees Active</div>
            <div className="mt-1 text-2xl font-semibold text-brand-ink">{s.employees_logged_today}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-500">Avg Hours / Active Person</div>
            <div className="mt-1 text-2xl font-semibold text-indigo-700">{fmtDuration(s.avg_hours_per_active_employee)}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-slate-500">7-Day Avg Hours / Day</div>
            <div className="mt-1 text-2xl font-semibold text-slate-800">{fmtDuration(s.avg_daily_seconds)}</div>
          </Card>
        </div>
      )}

      <Card className="mb-4 p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Date">
            <Input type="date" max={today} value={targetDate} onChange={(e) => setTargetDate(e.target.value || today)} />
          </Field>
          <Field label="Project filter">
            <Select value={projectFilter} onChange={(e) => setProjectFilter(e.target.value)}>
              <option value="">All projects & standalone tasks</option>
              {(projectsQ.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  [{p.code}] {p.name}
                </option>
              ))}
            </Select>
          </Field>
          {isLeaderView && (
            <Field label="Search employee or department">
              <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Type name or department…" />
            </Field>
          )}
          <div className="flex items-end">
            <Button variant="outline" onClick={() => { setTargetDate(today); setProjectFilter(""); setSearch(""); }}>Today / Reset</Button>
          </div>
        </div>
      </Card>

      {summaryQ.isLoading && <Spinner />}
      <ErrorNote error={summaryQ.error ?? removeManual.error} />

      {summaryQ.data && (
        <Card className="overflow-x-auto">
          {rows.length === 0 ? (
            <EmptyState title="No employees found" hint="Start a timer on a task/project or submit manual hours today." icon={<Users size={20} />} />
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50/70 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="p-3">Employee</th>
                  <th className="p-3">{targetDate === today ? "Hours Today" : `Hours (${targetDate})`}</th>
                  <th className="p-3">Timer vs Manual</th>
                  <th className="p-3">7-Day Total</th>
                  <th className="p-3">Avg / Day</th>
                  <th className="p-3">Avg / Task</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((emp) => {
                  const open = expandedEmp === emp.employee_id;
                  return (
                    <Fragment key={emp.employee_id}>
                      <tr
                        onClick={() => setExpandedEmp(open ? null : emp.employee_id)}
                        className="border-b border-slate-100 hover:bg-slate-50/80 cursor-pointer"
                      >
                        <td className="p-3">
                          <div className="flex items-center gap-2">
                            {open ? <ChevronDown size={15} className="text-slate-400" /> : <ChevronRight size={15} className="text-slate-400" />}
                            <div>
                              <div className="font-medium text-slate-900">{emp.full_name}</div>
                              <div className="text-xs text-slate-500">{emp.employee_code}{emp.department_name ? ` · ${emp.department_name}` : ""}</div>
                            </div>
                          </div>
                        </td>
                        <td className="p-3 font-semibold text-brand-ink">{fmtDuration(emp.today_seconds)}</td>
                        <td className="p-3 text-xs text-slate-600">
                          {emp.today_seconds > 0 ? (
                            <>
                              Timer: <b>{fmtDuration(emp.today_timer_seconds)}</b> · Manual: <b>{fmtDuration(emp.today_manual_seconds)}</b>
                            </>
                          ) : "—"}
                        </td>
                        <td className="p-3">{fmtDuration(emp.period_seconds)}</td>
                        <td className="p-3 font-medium text-indigo-700">{emp.days_worked > 0 ? fmtDuration(emp.avg_daily_seconds) : "—"}</td>
                        <td className="p-3">{emp.tasks_worked_count > 0 ? fmtDuration(emp.avg_task_seconds) : "—"}</td>
                        <td className="p-3">
                          {emp.active_timer ? (
                            <Badge tone="green">
                              <Play size={10} className="mr-1 inline" />
                              Running ({emp.active_timer.task_no ?? emp.active_timer.project_name})
                            </Badge>
                          ) : emp.today_seconds > 0 ? (
                            <Badge tone="blue">Logged</Badge>
                          ) : (
                            <Badge tone="grey">No hours</Badge>
                          )}
                        </td>
                      </tr>
                      {open && (
                        <tr key={`${emp.employee_id}-detail`} className="bg-slate-50/60 border-b border-slate-200">
                          <td colSpan={7} className="p-4">
                            {emp.today_breakdown.length === 0 ? (
                              <p className="text-xs text-slate-500">No timer or manual entries logged on {targetDate}.</p>
                            ) : (
                              <div className="space-y-2.5">
                                <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                                  Tasks & Projects Breakdown ({targetDate})
                                </div>
                                {emp.today_breakdown.map((b, idx) => (
                                  <div key={idx} className="rounded-lg border border-slate-200 bg-white p-3">
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                      <div className="text-sm font-medium text-slate-900">
                                        {b.task_id ? (
                                          <Link to={`/tasks/${b.task_id}`} className="text-indigo-600 hover:underline">
                                            {b.task_no} · {b.task_title}
                                          </Link>
                                        ) : b.project_id ? (
                                          <Link to={`/projects/${b.project_id}`} className="text-indigo-600 hover:underline">
                                            Project: {b.project_name}
                                          </Link>
                                        ) : "Work item"}
                                        {b.task_id && b.project_name && <span className="ml-2 text-xs text-slate-400">[{b.project_name}]</span>}
                                      </div>
                                      <div className="text-xs font-semibold text-slate-800">
                                        {fmtDuration(b.total_seconds)}
                                        <span className="ml-2 font-normal text-slate-500">
                                          (Timer {fmtDuration(b.timer_seconds)} · Manual {fmtDuration(b.manual_seconds)})
                                        </span>
                                      </div>
                                    </div>
                                    <ul className="mt-2 space-y-1">
                                      {b.entries.map((entry) => (
                                        <li key={entry.id} className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600 border-t border-slate-100 pt-1">
                                          <span className="flex items-center gap-2">
                                            <Badge tone={entry.source === "manual" ? "orange" : entry.running ? "green" : "grey"}>
                                              {entry.source === "manual" ? "Manual" : entry.running ? "Live Timer" : "Timer"}
                                            </Badge>
                                            <span>{fmtDuration(entry.seconds)}</span>
                                            {entry.note && <span className="text-slate-700 italic">“{entry.note}”</span>}
                                          </span>
                                          {entry.source === "manual" && targetDate === today && (isLeaderView || emp.employee_id === me?.employee?.id) && (
                                            <button
                                              type="button"
                                              onClick={(ev) => { ev.stopPropagation(); removeManual.mutate(entry.id); }}
                                              className="text-slate-400 hover:text-red-600 cursor-pointer"
                                              title="Delete manual entry"
                                            >
                                              <Trash2 size={13} />
                                            </button>
                                          )}
                                        </li>
                                      ))}
                                    </ul>
                                  </div>
                                ))}
                              </div>
                            )}
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          )}
        </Card>
      )}
    </>
  );
}
