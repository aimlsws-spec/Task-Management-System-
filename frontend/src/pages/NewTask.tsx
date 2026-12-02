import { useMutation, useQuery } from "@tanstack/react-query";
import { useMemo, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Check, ChevronDown, ChevronUp, Sparkles, UserPlus, Users, X } from "lucide-react";
import { Badge, Button, Card, ErrorNote, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { fmtDay, LevelBadge, OverdueBadge, PriorityChip, PriorityCounts, PRIORITY_OPTIONS, StatusBadge, type Task, type TaskPage, type Workload } from "@/components/task-ui";
import { AiAssistModal } from "@/components/AiAssistModal";
import { VoiceNoteInput } from "@/components/VoiceNoteInput";
import { SmartVoiceDictationBar } from "@/components/SpeechToText";
import { useEmployees } from "@/pages/Projects";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

type Meta = {
  categories: { id: number; name: string }[];
  types: { id: number; name: string; requires_review: boolean }[];
  projects: { id: number; code: string; name: string; company_id?: number; has_head?: boolean }[];
};

/** Assign a task to one or more people, using a collapsible picker so mobile and desktop stay clean. */
export function NewTask() {
  const nav = useNavigate();
  const { me } = useAuth();
  const [sp] = useSearchParams();
  const canOmitDeadline = Boolean(me?.roles.some((r) => ["owner", "ceo", "manager"].includes(r)));
  const today = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const initialAssignee = sp.get("assignee") ? Number(sp.get("assignee")) : null;

  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<{ id: number; name: string; code: string }[]>("/companies") });
  const [selectedCompanyId, setSelectedCompanyId] = useState<string>("");
  const [assignees, setAssignees] = useState<number[]>(initialAssignee ? [initialAssignee] : []);
  const [pickerOpen, setPickerOpen] = useState(!initialAssignee);
  const [showWorkloadPreview, setShowWorkloadPreview] = useState(false);
  const [showReviewers, setShowReviewers] = useState(false);

  const [search, setSearch] = useState("");
  const [headSearch, setHeadSearch] = useState("");
  const [qaSearch, setQaSearch] = useState("");
  const [selectedHeads, setSelectedHeads] = useState<number[]>([]);
  const [selectedQAs, setSelectedQAs] = useState<number[]>([]);
  const [aiOpen, setAiOpen] = useState(false);
  const [voiceNotes, setVoiceNotes] = useState<import("@/components/task-ui").VoiceNote[]>([]);
  const [f, setF] = useState({
    title: "", description: "", instructions: "", priority: "medium", due_date: "", start_date: today,
    project_id: sp.get("project_id") || "", category_id: "", type_id: "",
  });

  const meta = useQuery({
    queryKey: ["task-meta", selectedCompanyId],
    queryFn: () => api<Meta>("/task-meta", { params: { company_id: selectedCompanyId || undefined } }),
  });

  const selectedProj = meta.data?.projects.find((p) => String(p.id) === f.project_id);
  const effectiveCompanyId = selectedProj?.company_id ? String(selectedProj.company_id) : selectedCompanyId;

  const people = useQuery({
    queryKey: ["workload", effectiveCompanyId],
    queryFn: () => api<Workload[]>("/workload", { params: { company_id: effectiveCompanyId || undefined } }),
    refetchOnMount: "always",
  });

  const myEmpId = me?.employee?.id ?? null;
  const chosenPeople = useMemo(
    () => (people.data ?? []).filter((p) => assignees.includes(p.employee_id)),
    [people.data, assignees],
  );
  const singleChosen = chosenPeople.length === 1 ? chosenPeople[0] : null;
  const overloadedChosen = chosenPeople.filter((p) => p.level !== "normal");
  const hasHeadOverride = selectedHeads.some((hid) => hid !== myEmpId) || Boolean(selectedProj?.has_head);
  const headlessAssignees = useMemo(
    () => (hasHeadOverride ? [] : chosenPeople.filter((p) => p.has_head !== true)),
    [hasHeadOverride, chosenPeople],
  );
  const headlessNeedsDeadline = headlessAssignees.length > 0;
  const deadlineRequired = chosenPeople.length > 0 ? headlessNeedsDeadline : (!canOmitDeadline && !f.project_id);

  const theirTasks = useQuery({
    queryKey: ["tasks", "of", singleChosen?.employee_id],
    queryFn: () => api<TaskPage>("/tasks", { params: { assignee_id: singleChosen!.employee_id, open: "true", page_size: 8 } }),
    enabled: Boolean(singleChosen && showWorkloadPreview),
  });

  const everyone = useEmployees(effectiveCompanyId || null);
  const loopPeople = useMemo(() => {
    const seen = new Map<number, { id: number; full_name: string; job_title: string | null }>();
    for (const e of everyone.data ?? []) seen.set(e.id, e);
    for (const w of people.data ?? []) if (!seen.has(w.employee_id)) seen.set(w.employee_id, { id: w.employee_id, full_name: w.full_name, job_title: w.job_title });
    return [...seen.values()].filter((e) => !assignees.includes(e.id)).sort((a, b) => a.full_name.localeCompare(b.full_name));
  }, [everyone.data, people.data, assignees]);

  const list = useMemo(
    () =>
      (people.data ?? []).filter(
        (p) =>
          !p.is_me &&
          (p.full_name.toLowerCase().includes(search.toLowerCase()) ||
            (p.job_title ?? "").toLowerCase().includes(search.toLowerCase()) ||
            (p.department ?? "").toLowerCase().includes(search.toLowerCase())),
      ),
    [people.data, search],
  );

  const filteredHeads = useMemo(
    () => loopPeople.filter((p) => p.full_name.toLowerCase().includes(headSearch.toLowerCase()) || (p.job_title ?? "").toLowerCase().includes(headSearch.toLowerCase())),
    [loopPeople, headSearch],
  );
  const filteredQAs = useMemo(
    () => loopPeople.filter((p) => p.full_name.toLowerCase().includes(qaSearch.toLowerCase()) || (p.job_title ?? "").toLowerCase().includes(qaSearch.toLowerCase())),
    [loopPeople, qaSearch],
  );

  const toggleAssignee = (id: number) => {
    setAssignees((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const removeAssignee = (id: number) => {
    setAssignees((prev) => {
      const next = prev.filter((x) => x !== id);
      if (next.length === 0) setPickerOpen(true);
      return next;
    });
  };

  const toggleHead = (id: number) => {
    setSelectedHeads((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleQA = (id: number) => {
    setSelectedQAs((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const create = useMutation({
    mutationFn: () =>
      api<{ task: Task; tasks?: Task[]; count?: number; warnings: string[] }>("/tasks", {
        body: {
          title: f.title,
          description: f.description,
          instructions: f.instructions || null,
          special_note: f.instructions || null,
          voice_note_ids: voiceNotes.map((v) => v.id),
          assignee_id: assignees[0],
          assignee_ids: assignees,
          company_id: effectiveCompanyId ? Number(effectiveCompanyId) : undefined,
          priority: f.priority,
          due_date: f.due_date || null,
          start_date: f.start_date || today,
          project_id: f.project_id ? Number(f.project_id) : null,
          category_id: f.category_id ? Number(f.category_id) : null,
          type_id: f.type_id ? Number(f.type_id) : null,
          head_employee_id: selectedHeads[0] ?? null,
          sub_head_employee_id: selectedHeads[1] ?? null,
          head_employee_ids: selectedHeads,
          qa_employee_id: selectedQAs[0] ?? null,
          qa_employee_ids: selectedQAs,
        },
      }),
    onSuccess: (r) => {
      const count = r.count ?? r.tasks?.length ?? 1;
      if (count > 1) {
        nav("/tasks", {
          state: {
            createdMessage: `Assigned “${r.task.title}” to ${count} team members.`,
            warnings: r.warnings,
          },
        });
      } else {
        nav(`/tasks/${r.task.id}`, { state: { warnings: r.warnings, created: true } });
      }
    },
  });

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (assignees.length === 0) return;
    if (deadlineRequired && !f.due_date) return;
    create.mutate();
  };

  const submitLabel =
    create.isPending
      ? "Assigning…"
      : assignees.length === 0
      ? "Choose at least one person"
      : assignees.length === 1 && singleChosen
      ? `Assign to ${singleChosen.full_name}`
      : `Assign to ${assignees.length} people`;

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Assign a task"
        subtitle="Select one or more people, then add task details below."
      />

      <div className="space-y-4">
        {/* 1. Assignees — collapses automatically once people are chosen so mobile stays focused */}
        <Card className="p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">1 · Assign to</span>
              {assignees.length > 0 && (
                <span className="tabular inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                  <Users size={12} /> {assignees.length} selected
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {companies.data && companies.data.length > 1 && (
                <select
                  aria-label="Filter by company"
                  value={selectedCompanyId}
                  onChange={(e) => {
                    setSelectedCompanyId(e.target.value);
                    setAssignees([]);
                    setPickerOpen(true);
                    setSelectedHeads([]);
                    setSelectedQAs([]);
                  }}
                  className="rounded-lg border border-hairline bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none"
                >
                  <option value="">All Companies</option>
                  {companies.data.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code})
                    </option>
                  ))}
                </select>
              )}

              {assignees.length > 0 && !pickerOpen && (
                <button
                  type="button"
                  onClick={() => setPickerOpen(true)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-semibold text-brand-ink hover:bg-slate-50 cursor-pointer"
                >
                  <UserPlus size={13} /> Add / change people
                </button>
              )}

              {assignees.length > 0 && pickerOpen && (
                <button
                  type="button"
                  onClick={() => setPickerOpen(false)}
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 cursor-pointer"
                >
                  <Check size={13} /> Done ({assignees.length})
                </button>
              )}
            </div>
          </div>

          {/* Selected people summary chips */}
          {chosenPeople.length > 0 && (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {chosenPeople.map((p) => (
                <span
                  key={p.employee_id}
                  className="inline-flex items-center gap-2 rounded-lg border border-indigo-200 bg-indigo-50/70 px-2.5 py-1.5 text-xs font-medium text-indigo-950"
                >
                  <span className="font-semibold">{p.full_name}</span>
                  <span className="tabular text-[11px] text-indigo-700">
                    {p.open_tasks} open
                    {p.level !== "normal" ? ` · ${p.level === "high" ? "busy" : "over"}` : ""}
                  </span>
                  {p.has_head === false && !hasHeadOverride && (
                    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                      No head
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => removeAssignee(p.employee_id)}
                    aria-label={`Remove ${p.full_name}`}
                    className="rounded p-0.5 text-indigo-500 hover:bg-white hover:text-red-600 cursor-pointer"
                  >
                    <X size={13} />
                  </button>
                </span>
              ))}
            </div>
          )}

          {/* Overload & optional single-assignee workload inspection */}
          {!pickerOpen && chosenPeople.length > 0 && (
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
              {overloadedChosen.length > 0 ? (
                <p className="text-orange-700">
                  {overloadedChosen.map((p) => p.full_name).join(", ")}{" "}
                  {overloadedChosen.length === 1 ? "already has" : "already have"} a heavy workload over the next 7 days.
                </p>
              ) : (
                <span className="text-slate-500">
                  {chosenPeople.length > 1
                    ? `A separate tracked task will be created for each of the ${chosenPeople.length} selected people.`
                    : `${singleChosen?.job_title ?? "Team member"} · ${singleChosen?.department ?? ""}`}
                </span>
              )}

              {singleChosen && (
                <button
                  type="button"
                  onClick={() => setShowWorkloadPreview((v) => !v)}
                  className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:text-indigo-700 cursor-pointer"
                >
                  {showWorkloadPreview ? "Hide current tasks" : `View ${singleChosen.open_tasks} open tasks`}
                  {showWorkloadPreview ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                </button>
              )}
            </div>
          )}

          {!pickerOpen && singleChosen && showWorkloadPreview && (
            <div className="mt-3 rounded-xl border border-hairline bg-[#fafbfc] p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-3">
                  <span>Open: <b>{singleChosen.open_tasks}</b></span>
                  <span>Overdue: <b className={singleChosen.overdue_tasks ? "text-red-600" : ""}>{singleChosen.overdue_tasks}</b></span>
                  <PriorityCounts c={singleChosen.by_priority} />
                </div>
                <LevelBadge level={singleChosen.level} />
              </div>
              {theirTasks.data && theirTasks.data.items.length > 0 && (
                <ul className="mt-2 divide-y divide-slate-200/70">
                  {theirTasks.data.items.map((t) => (
                    <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
                      <span className="min-w-0 truncate font-medium text-slate-700">{t.title}</span>
                      <span className="flex items-center gap-1.5">
                        <PriorityChip priority={t.priority} />
                        <StatusBadge status={t.status} />
                        {t.is_overdue && <OverdueBadge />}
                        <span className="text-slate-400">{fmtDay(t.due_at, me?.user.timezone, "Pending")}</span>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Collapsible searchable multi-select directory */}
          {pickerOpen && (
            <div className="mt-3 space-y-2.5 border-t border-slate-100 pt-3">
              <Input
                placeholder="Search by name, role, or department…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />

              <div className="max-h-72 overflow-y-auto rounded-xl border border-hairline bg-white divide-y divide-slate-100">
                {people.isLoading && <div className="p-4"><Spinner /></div>}
                {list.map((p) => {
                  const selected = assignees.includes(p.employee_id);
                  return (
                    <button
                      key={p.employee_id}
                      type="button"
                      onClick={() => toggleAssignee(p.employee_id)}
                      className={cn(
                        "flex w-full min-h-[52px] items-center justify-between gap-3 px-3 py-2.5 text-left transition-colors cursor-pointer",
                        selected ? "bg-indigo-50/75" : "hover:bg-slate-50",
                      )}
                    >
                      <div className="flex min-w-0 items-center gap-3">
                        <span
                          className={cn(
                            "flex h-5 w-5 shrink-0 items-center justify-center rounded border text-white transition-colors",
                            selected ? "border-indigo-600 bg-indigo-600" : "border-slate-300 bg-white",
                          )}
                        >
                          {selected && <Check size={13} strokeWidth={2.5} />}
                        </span>
                        <div className="min-w-0">
                          <div className="truncate text-sm font-medium text-brand-ink">{p.full_name}</div>
                          <div className="truncate text-xs text-slate-500">
                            {p.job_title ?? "Team member"} · {p.department}
                          </div>
                        </div>
                      </div>

                      <div className="flex shrink-0 items-center gap-2 text-xs">
                        <span className="tabular text-slate-500 hidden sm:inline">
                          <b>{p.open_tasks}</b> open
                          {p.overdue_tasks > 0 && <span className="ml-1 font-semibold text-red-600">· {p.overdue_tasks} late</span>}
                        </span>
                        <LevelBadge level={p.level} />
                      </div>
                    </button>
                  );
                })}
                {!people.isLoading && list.length === 0 && (
                  <p className="p-4 text-center text-sm text-slate-500">No people match “{search}”.</p>
                )}
              </div>

              {assignees.length > 0 && (
                <div className="flex flex-col gap-2 rounded-xl border border-indigo-200 bg-indigo-50/60 p-2.5 sm:flex-row sm:items-center sm:justify-between">
                  <span className="text-xs font-medium text-indigo-950">
                    {assignees.length} {assignees.length === 1 ? "person" : "people"} selected — tap Done to hide this list and enter task details.
                  </span>
                  <Button type="button" onClick={() => setPickerOpen(false)} className="w-full sm:w-auto">
                    <Check size={14} /> Done selecting ({assignees.length})
                  </Button>
                </div>
              )}
            </div>
          )}
        </Card>

        {/* 2. Details — auto-collapses the big picker list once assignee(s) are chosen */}
        <div
          onFocusCapture={() => {
            if (assignees.length > 0 && pickerOpen) setPickerOpen(false);
          }}
        >
        <Card className="p-4 sm:p-5">
          <div className="pb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">2 · Task details</div>
          <SmartVoiceDictationBar
            targetType="task"
            companyId={effectiveCompanyId || null}
            onApplyFields={(fields) =>
              setF((prev) => ({
                ...prev,
                title: fields.title || prev.title,
                description: fields.description || prev.description,
                instructions: fields.special_note ?? prev.instructions,
                priority: fields.priority || prev.priority,
                due_date: fields.due_date || prev.due_date,
              }))
            }
          />
          <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <div className="flex items-center justify-between mb-1.5 gap-2 flex-wrap">
                <span className="text-xs font-medium text-slate-700">Task title *</span>
                <button
                  type="button"
                  onClick={() => setAiOpen(true)}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium rounded-lg bg-white text-slate-700 hover:bg-slate-50 transition-colors border border-hairline cursor-pointer"
                >
                  <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                  Suggest details
                </button>
              </div>
              <Input required minLength={3} maxLength={200} value={f.title} onChange={set("title")} placeholder="e.g. Elala UI changes or HRMS employee attendance" />
            </div>

            <div className="sm:col-span-2">
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-slate-700">
                  {voiceNotes.length > 0 ? "Description (optional — voice note attached)" : "Description"}
                </span>
              </div>
              <textarea
                required={voiceNotes.length === 0}
                minLength={voiceNotes.length === 0 ? 3 : undefined}
                rows={4}
                value={f.description}
                onChange={set("description")}
                placeholder={voiceNotes.length > 0 ? "Optional text notes (voice note is attached below)…" : "Write what needs to be done, or attach a voice note below…"}
                className="block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-2 focus:outline-indigo-200"
              />
            </div>

            <div className="sm:col-span-2">
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-slate-700">Special Note (optional)</span>
              </div>
              <textarea
                rows={2}
                value={f.instructions}
                onChange={set("instructions")}
                className="block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-2 focus:outline-indigo-200"
                placeholder="Special notes or instructions..."
              />
            </div>

            <div className="sm:col-span-2">
              <VoiceNoteInput
                notes={voiceNotes}
                onAdded={(vn) => setVoiceNotes((prev) => [...prev, vn])}
                onRemoved={(id) => setVoiceNotes((prev) => prev.filter((x) => x.id !== id))}
              />
            </div>

            <Field label="Priority">
              <Select value={f.priority} onChange={set("priority")}>
                {PRIORITY_OPTIONS.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
              </Select>
            </Field>
            <Field
              label={
                deadlineRequired
                  ? "Deadline date *"
                  : "Deadline date (optional — Head sets if left blank)"
              }
            >
              <Input required={deadlineRequired} type="date" min={today} value={f.due_date} onChange={set("due_date")} />
              {headlessNeedsDeadline ? (
                <p className="mt-1 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
                  {headlessAssignees.length === 1
                    ? "This employee does not have any head between you and them — you need to add a deadline (or select a Head below)."
                    : `These employees (${headlessAssignees.map((p) => p.full_name).join(", ")}) do not have any head between you and them — you need to add a deadline (or select a Head below).`}
                </p>
              ) : !deadlineRequired && !f.due_date ? (
                <p className="mt-1 text-[11px] text-amber-700">
                  Leave empty to notify the mediator Head between you and the employee to set the deadline before the employee receives the task.
                </p>
              ) : null}
            </Field>
            <Field label="Start date (defaults to today)">
              <Input type="date" value={f.start_date} onChange={set("start_date")} />
            </Field>
            <Field label="Project (optional)">
              <Select
                value={f.project_id}
                onChange={(e) => {
                  const pid = e.target.value;
                  setF({ ...f, project_id: pid });
                  if (pid) {
                    const pr = meta.data?.projects.find((x) => String(x.id) === pid);
                    if (pr?.company_id) {
                      setSelectedCompanyId(String(pr.company_id));
                    }
                  }
                }}
              >
                <option value="">None</option>
                {meta.data?.projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    [{p.code}] {p.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Category">
              <Select value={f.category_id} onChange={set("category_id")}>
                <option value="">None</option>
                {meta.data?.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
            <Field label="Task type">
              <Select value={f.type_id} onChange={set("type_id")}>
                <option value="">None</option>
                {meta.data?.types.map((t) => <option key={t.id} value={t.id}>{t.name}{t.requires_review ? " (needs review)" : ""}</option>)}
              </Select>
            </Field>

            {/* Collapsible Reviewers & QA section so mobile stays uncluttered */}
            <div className="sm:col-span-2 rounded-xl border border-hairline bg-[#fafbfc] p-3">
              <button
                type="button"
                onClick={() => setShowReviewers((v) => !v)}
                className="flex w-full items-center justify-between gap-2 text-left cursor-pointer"
              >
                <div>
                  <div className="text-xs font-semibold text-brand-ink">
                    Reviewers &amp; QA testers (optional)
                    {(selectedHeads.length > 0 || selectedQAs.length > 0) && (
                      <span className="ml-2 font-medium text-indigo-600">
                        · {selectedHeads.length} head{selectedHeads.length === 1 ? "" : "s"}, {selectedQAs.length} QA
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Defaults to each assignee’s department Head and QA if skipped.
                  </p>
                </div>
                {showReviewers ? <ChevronUp size={16} className="shrink-0 text-slate-500" /> : <ChevronDown size={16} className="shrink-0 text-slate-500" />}
              </button>

              {showReviewers && (
                <div className="mt-3 grid gap-4 border-t border-slate-200/70 pt-3 sm:grid-cols-2">
                  <div>
                    <div className="mb-1 text-xs font-medium text-slate-700">Heads / Sub-heads ({selectedHeads.length})</div>
                    <Input
                      placeholder="Search heads..."
                      value={headSearch}
                      onChange={(e) => setHeadSearch(e.target.value)}
                      className="text-xs py-1 mb-1.5 bg-white"
                    />
                    <div className="max-h-36 overflow-y-auto rounded-lg border border-hairline bg-white p-1.5 space-y-1">
                      {filteredHeads.map((e) => (
                        <label key={e.id} className="flex items-center gap-2 text-xs text-slate-700 hover:bg-slate-50 p-1 rounded cursor-pointer">
                          <input
                            type="checkbox"
                            checked={selectedHeads.includes(e.id)}
                            onChange={() => toggleHead(e.id)}
                            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                          />
                          <span>{e.full_name}{e.job_title ? ` · ${e.job_title}` : ""}</span>
                        </label>
                      ))}
                      {filteredHeads.length === 0 && <p className="p-1 text-xs text-slate-400">No matching heads.</p>}
                    </div>
                  </div>

                  <div>
                    <div className="mb-1 text-xs font-medium text-slate-700">QA Testers ({selectedQAs.length})</div>
                    <Input
                      placeholder="Search QA members..."
                      value={qaSearch}
                      onChange={(e) => setQaSearch(e.target.value)}
                      className="text-xs py-1 mb-1.5 bg-white"
                    />
                    <div className="max-h-36 overflow-y-auto rounded-lg border border-hairline bg-white p-1.5 space-y-1">
                      {filteredQAs.map((e) => (
                        <label key={e.id} className="flex items-center gap-2 text-xs text-slate-700 hover:bg-slate-50 p-1 rounded cursor-pointer">
                          <input
                            type="checkbox"
                            checked={selectedQAs.includes(e.id)}
                            onChange={() => toggleQA(e.id)}
                            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                          />
                          <span>{e.full_name}{e.job_title ? ` · ${e.job_title}` : ""}</span>
                        </label>
                      ))}
                      {filteredQAs.length === 0 && <p className="p-1 text-xs text-slate-400">No matching QA testers.</p>}
                    </div>
                  </div>
                </div>
              )}
            </div>

            <div className="sm:col-span-2 flex flex-col sm:flex-row sm:items-center gap-3 border-t border-slate-100 pt-4">
              <Button type="submit" disabled={assignees.length === 0 || create.isPending} className="w-full sm:w-auto">
                {submitLabel}
              </Button>
              <Badge>Assigned by you</Badge>
            </div>
            <div className="sm:col-span-2"><ErrorNote error={create.error} /></div>
          </form>
        </Card>
        </div>
      </div>

      <AiAssistModal
        isOpen={aiOpen}
        onClose={() => setAiOpen(false)}
        title={f.title}
        companyId={effectiveCompanyId ? Number(effectiveCompanyId) : 1}
        priority={f.priority}
        targetType="task"
        existingDescription={f.description}
        existingSpecialNote={f.instructions}
        onApply={(desc, note) => {
          setF((prev) => ({ ...prev, description: desc, instructions: note }));
        }}
        onApplyDescription={(desc) => setF((prev) => ({ ...prev, description: desc }))}
        onApplySpecialNote={(note) => setF((prev) => ({ ...prev, instructions: note }))}
      />
    </div>
  );
}
