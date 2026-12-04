import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronDown, ChevronUp, FolderKanban, Plus, Sparkles, Trash2, UserPlus, Users, X } from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Badge, Button, Card, EmptyState, ErrorNote, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { PriorityChip, PRIORITY_OPTIONS, type VoiceNote } from "@/components/task-ui";
import { AiAssistModal } from "@/components/AiAssistModal";
import { VoiceNoteInput } from "@/components/VoiceNoteInput";
import { SmartVoiceDictationBar } from "@/components/SpeechToText";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

export type Person = { id: number; full_name: string; job_title: string | null };
export type ProjectSummary = {
  id: number; code: string; name: string; description: string | null; status: string; expected_result: string | null;
  priority?: string; special_note?: string | null;
  voice_notes?: VoiceNote[];
  company_id?: number;
  company?: { id: number; name: string; code: string } | null;
  head: Person | null; sub_head?: Person | null; heads?: Person[]; qa: Person | null; qa_members?: Person[];
  created_by?: Person | null;
  head_reviewed_at?: string | null; head_reviewed_by?: string | null; head_review_note?: string | null;
  can_head_complete?: boolean; can_complete?: boolean;
  starts_on: string | null; ends_on: string | null; deadline_pending?: boolean; can_set_deadline?: boolean; ready_for_review: boolean;
  assignee?: Person | null; progress_pct?: number;
  counts: { points: number; open_points: number; tasks: number; done_tasks: number; awaiting_review: number };
};
type Emp = Person & { is_active: boolean; company_id?: number; company_ids?: number[]; is_shared?: boolean; has_head?: boolean };

export const STATUS_TONE: Record<string, "green" | "grey" | "orange" | "indigo"> = { active: "green", on_hold: "orange", completed: "indigo", archived: "grey" };

export function useEmployees(companyId?: number | string | null) {
  return useQuery({
    queryKey: ["employees", "pick", companyId ?? "all"],
    queryFn: () => api<{ items: Emp[] }>("/employees", { params: { page_size: 200 } }),
    refetchOnMount: "always",
    select: (r) => r.items.filter((e) => {
      if (!e.is_active) return false;
      if (!companyId) return true;
      const cid = Number(companyId);
      if (e.is_shared) return true;
      if (e.company_id === cid) return true;
      if (e.company_ids && e.company_ids.includes(cid)) return true;
      return false;
    }),
  });
}

/** Projects: what the Founder/CEO wants (expected result), who heads it, the team, and the points to be assigned over time. */
export function Projects() {
  const { can } = useAuth();
  const [sp, setSp] = useSearchParams();
  const companyFilter = sp.get("company_id") || "";
  const setCompanyFilter = (cid: string) => {
    const next = new URLSearchParams(sp);
    if (cid) next.set("company_id", cid); else next.delete("company_id");
    setSp(next, { replace: true });
  };
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<{ id: number; name: string; code: string }[]>("/companies") });
  const list = useQuery({
    queryKey: ["projects", companyFilter],
    queryFn: () => api<ProjectSummary[]>("/projects", { params: { company_id: companyFilter || undefined } }),
    refetchInterval: 30_000,
    refetchIntervalInBackground: false,
  });
  const [creating, setCreating] = useState(sp.get("new") === "1");
  return (
    <>
      <PageHeader
        title="Projects"
        subtitle="Write down what you want and what result you expect. Add more points whenever you remember them, then assign each to an employee."
        actions={can("project.manage") ? <Button onClick={() => setCreating((v) => !v)}><Plus size={16} /> {creating ? "Close" : "New project"}</Button> : undefined}
      />
      {companies.data && companies.data.length > 1 && (
        <div className="mb-4 flex items-center gap-2">
          <span className="text-xs font-medium text-slate-600">Company:</span>
          <Select className="w-full sm:w-56 text-sm" value={companyFilter} onChange={(e) => setCompanyFilter(e.target.value)}>
            <option value="">All companies</option>
            {companies.data.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.code})</option>)}
          </Select>
        </div>
      )}
      {creating && <CreateProject onDone={() => setCreating(false)} initialCompanyId={companyFilter ? Number(companyFilter) : undefined} />}
      {list.isLoading ? <Spinner /> : !list.data?.length ? (
        <Card><EmptyState icon={<FolderKanban size={18} />} title="No projects yet" hint={can("project.manage") ? "Create your first project with “New project”." : "You are not part of any project yet."} /></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {list.data.map((p) => {
            const pct = p.counts.tasks ? Math.round((p.counts.done_tasks / p.counts.tasks) * 100) : 0;
            return (
              <Link key={p.id} to={`/projects/${p.id}`} className="group block rounded-xl border border-hairline bg-white p-5 shadow-card transition-[transform,box-shadow] duration-200 hover:-translate-y-0.5 hover:shadow-pop">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-base font-semibold text-brand-ink group-hover:text-indigo-700">{p.name}</span>
                      {p.company && (
                        <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[11px] font-semibold text-indigo-700 border border-indigo-200">
                          {p.company.code || p.company.name}
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-500">{p.code}</div>
                  </div>
                  <div className="flex flex-wrap justify-end gap-1.5">
                    <PriorityChip priority={p.priority || "medium"} />
                    {(p.deadline_pending || !p.ends_on) && <Badge tone="orange">Awaiting Head deadline</Badge>}
                    {p.ready_for_review && <Badge tone="purple">Ready for review</Badge>}
                    <Badge tone={STATUS_TONE[p.status] ?? "grey"}>{p.status.replace("_", " ")}</Badge>
                  </div>
                </div>
                {p.expected_result && <p className="mt-3 line-clamp-2 text-sm text-slate-600"><span className="font-medium text-slate-700">Expected: </span>{p.expected_result}</p>}
                <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-indigo-500 transition-[width]" style={{ width: `${pct}%` }} /></div>
                <div className="mt-2 flex flex-wrap justify-between gap-2 text-xs text-slate-500">
                  <span>{p.counts.done_tasks}/{p.counts.tasks} tasks done · {p.counts.open_points} point{p.counts.open_points === 1 ? "" : "s"} still to assign</span>
                  <span>{p.ends_on ? `Deadline ${p.ends_on}` : "Awaiting Head deadline"} · {p.heads && p.heads.length > 0 ? `Heads: ${p.heads.map((h) => h.full_name).join(", ")}` : p.head ? `Head: ${p.head.full_name}` : "No head: assign directly"}{p.qa_members && p.qa_members.length > 0 ? ` · QA: ${p.qa_members.map((q) => q.full_name).join(", ")}` : p.qa ? ` · QA: ${p.qa.full_name}` : ""}</span>
                </div>
              </Link>
            );
          })}
        </div>
      )}
    </>
  );
}

/** Searchable collapsible multi-person picker so mobile and desktop stay uncluttered after selection. */
function CollapsiblePeoplePicker({
  label,
  hint,
  people,
  loading,
  selectedIds,
  onToggle,
  open,
  onOpenChange,
  searchPlaceholder = "Search by name or role…",
  emptyButtonLabel = "Select people",
}: {
  label: string;
  hint?: string;
  people: Person[];
  loading?: boolean;
  selectedIds: number[];
  onToggle: (id: number) => void;
  open: boolean;
  onOpenChange: (v: boolean) => void;
  searchPlaceholder?: string;
  emptyButtonLabel?: string;
}) {
  const [query, setQuery] = useState("");
  const chosen = useMemo(() => people.filter((p) => selectedIds.includes(p.id)), [people, selectedIds]);
  const filtered = useMemo(
    () =>
      people.filter(
        (p) =>
          p.full_name.toLowerCase().includes(query.toLowerCase()) ||
          (p.job_title ?? "").toLowerCase().includes(query.toLowerCase()),
      ),
    [people, query],
  );

  return (
    <div className="rounded-xl border border-hairline bg-[#fafbfc] p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-brand-ink">{label}</span>
          {selectedIds.length > 0 && (
            <span className="tabular inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
              <Users size={11} /> {selectedIds.length}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => onOpenChange(!open)}
          className={cn(
            "inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer",
            open
              ? "bg-indigo-600 text-white hover:bg-indigo-700"
              : "border border-hairline bg-white text-brand-ink hover:bg-slate-50",
          )}
        >
          {open ? (
            <>
              <Check size={13} /> Done{selectedIds.length > 0 ? ` (${selectedIds.length})` : ""}
            </>
          ) : (
            <>
              <UserPlus size={13} /> {selectedIds.length > 0 ? "Add / edit" : emptyButtonLabel}
            </>
          )}
        </button>
      </div>

      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}

      {chosen.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {chosen.map((p) => (
            <span
              key={p.id}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-xs font-medium text-brand-ink"
            >
              <span>{p.full_name}</span>
              <button
                type="button"
                onClick={() => onToggle(p.id)}
                aria-label={`Remove ${p.full_name}`}
                className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-red-600 cursor-pointer"
              >
                <X size={12} />
              </button>
            </span>
          ))}
        </div>
      )}

      {open && (
        <div className="mt-3 space-y-2 border-t border-slate-200/70 pt-3">
          <Input
            placeholder={searchPlaceholder}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="bg-white"
          />
          <div className="max-h-56 overflow-y-auto rounded-lg border border-hairline bg-white divide-y divide-slate-100">
            {loading && <div className="p-3"><Spinner /></div>}
            {filtered.map((p) => {
              const selected = selectedIds.includes(p.id);
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => onToggle(p.id)}
                  className={cn(
                    "flex w-full min-h-[46px] items-center justify-between gap-2.5 px-3 py-2 text-left transition-colors cursor-pointer",
                    selected ? "bg-indigo-50/75" : "hover:bg-slate-50",
                  )}
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span
                      className={cn(
                        "flex h-4 w-4 shrink-0 items-center justify-center rounded border text-white",
                        selected ? "border-indigo-600 bg-indigo-600" : "border-slate-300 bg-white",
                      )}
                    >
                      {selected && <Check size={11} strokeWidth={2.5} />}
                    </span>
                    <span className="truncate text-sm font-medium text-brand-ink">{p.full_name}</span>
                  </div>
                  {p.job_title && <span className="truncate text-xs text-slate-400">{p.job_title}</span>}
                </button>
              );
            })}
            {!loading && filtered.length === 0 && (
              <p className="p-3 text-center text-xs text-slate-500">No people match “{query}”.</p>
            )}
          </div>
          {selectedIds.length > 0 && (
            <Button type="button" onClick={() => onOpenChange(false)} className="w-full sm:w-auto">
              <Check size={14} /> Done selecting ({selectedIds.length})
            </Button>
          )}
        </div>
      )}
    </div>
  );
}

function CreateProject({ onDone, initialCompanyId }: { onDone: () => void; initialCompanyId?: number }) {
  const { me } = useAuth();
  const qc = useQueryClient();
  const nav = useNavigate();
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<{ id: number; name: string; code: string }[]>("/companies") });
  const [selectedCompanyId, setSelectedCompanyId] = useState<string>(initialCompanyId ? String(initialCompanyId) : "");
  const emps = useEmployees(selectedCompanyId || null);
  const today = new Date().toISOString().slice(0, 10);
  const [f, setF] = useState({ name: "", description: "", special_note: "", priority: "medium", expected_result: "", starts_on: today, ends_on: "" });
  const [assignee, setAssignee] = useState("");
  const [team, setTeam] = useState<number[]>([]);
  const [selectedHeads, setSelectedHeads] = useState<number[]>([]);
  const [selectedQAs, setSelectedQAs] = useState<number[]>([]);
  const [teamOpen, setTeamOpen] = useState(false);
  const [reviewersOpen, setReviewersOpen] = useState(false);
  const [headsOpen, setHeadsOpen] = useState(false);
  const [qasOpen, setQasOpen] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [voiceNotes, setVoiceNotes] = useState<VoiceNote[]>([]);
  const [points, setPoints] = useState([{ title: "", expected_result: "" }]);

  const create = useMutation({
    mutationFn: () => api<{ id: number }>("/projects", {
      body: {
        name: f.name, description: f.description || null, expected_result: f.expected_result || null,
        priority: f.priority, special_note: f.special_note || null,
        voice_note_ids: voiceNotes.map((v) => v.id),
        company_id: selectedCompanyId ? Number(selectedCompanyId) : undefined,
        assignee_id: assignee ? Number(assignee) : null,
        head_employee_id: selectedHeads[0] ?? null,
        sub_head_employee_id: selectedHeads[1] ?? null,
        head_employee_ids: selectedHeads,
        qa_employee_id: selectedQAs[0] ?? null,
        qa_employee_ids: selectedQAs,
        member_ids: team,
        starts_on: f.starts_on || null, ends_on: f.ends_on || null,
        points: points.filter((p) => p.title.trim().length >= 2).map((p) => ({ title: p.title.trim(), expected_result: p.expected_result.trim() || null })),
      },
    }),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["projects"] }); qc.invalidateQueries({ queryKey: ["task-meta"] }); onDone(); nav(`/projects/${r.id}`); },
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const myEmpId = me?.employee?.id ?? null;
  const peopleList = emps.data ?? [];
  const pickedEmps = useMemo(
    () => peopleList.filter((e) => Number(assignee) === e.id || team.includes(e.id)),
    [peopleList, assignee, team],
  );
  const hasExplicitHead = selectedHeads.some((hid) => hid !== myEmpId);
  const headlessSelected = hasExplicitHead ? [] : pickedEmps.filter((e) => e.has_head !== true);
  const hasProjectHead = hasExplicitHead || (pickedEmps.length > 0 && headlessSelected.length === 0);
  const projectDeadlineRequired = !hasProjectHead;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (projectDeadlineRequired && !f.ends_on) return;
    create.mutate();
  };
  const toggle = (id: number) => setTeam((t) => (t.includes(id) ? t.filter((x) => x !== id) : [...t, id]));
  const toggleHead = (id: number) => setSelectedHeads((heads) => (heads.includes(id) ? heads.filter((x) => x !== id) : [...heads, id]));
  const toggleQA = (id: number) => setSelectedQAs((qas) => (qas.includes(id) ? qas.filter((x) => x !== id) : [...qas, id]));

  return (
    <Card className="mx-auto mb-6 max-w-4xl p-4 sm:p-6">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-brand-ink">Create &amp; assign project</h2>
        <button
          type="button"
          onClick={onDone}
          className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
        >
          <X size={14} /> Close
        </button>
      </div>

      <SmartVoiceDictationBar
        targetType="project"
        companyId={selectedCompanyId || null}
        onApplyFields={(fields) =>
          setF((prev) => ({
            ...prev,
            name: fields.title || prev.name,
            description: fields.description || prev.description,
            special_note: fields.special_note ?? prev.special_note,
            expected_result: fields.expected_result ?? prev.expected_result,
            priority: fields.priority || prev.priority,
            ends_on: fields.due_date || prev.ends_on,
          }))
        }
      />

      <form onSubmit={submit} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          {companies.data && companies.data.length > 1 && (
            <div className="sm:col-span-2">
              <Field label="Company">
                <Select value={selectedCompanyId} onChange={(e) => {
                  setSelectedCompanyId(e.target.value);
                  setAssignee("");
                  setTeam([]);
                  setSelectedHeads([]);
                  setSelectedQAs([]);
                }}>
                  <option value="">Default Company</option>
                  {companies.data.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.code})</option>)}
                </Select>
              </Field>
            </div>
          )}

          <div className="sm:col-span-2">
            <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-medium text-slate-700">Project name *</span>
              <button
                type="button"
                onClick={() => setAiOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 cursor-pointer"
              >
                <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                Suggest details
              </button>
            </div>
            <Input required minLength={2} value={f.name} onChange={set("name")} placeholder="e.g. Elala or HRMS" />
          </div>

          <Field label="Priority">
            <Select value={f.priority} onChange={set("priority")}>
              {PRIORITY_OPTIONS.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
            </Select>
          </Field>

          <Field label="Assign primary owner (optional)">
            <Select value={assignee} onChange={(e) => setAssignee(e.target.value)}>
              <option value="">No single lead assignee</option>
              {peopleList.map((e) => <option key={e.id} value={e.id}>{e.full_name}{e.job_title ? ` · ${e.job_title}` : ""}</option>)}
            </Select>
          </Field>

          <Field label="Start date">
            <Input type="date" value={f.starts_on} onChange={set("starts_on")} />
          </Field>
          <Field label={projectDeadlineRequired ? "Project deadline *" : "Project deadline (optional — Head sets if empty)"}>
            <Input required={projectDeadlineRequired} type="date" min={f.starts_on || today} value={f.ends_on} onChange={set("ends_on")} />
            {!hasProjectHead ? (
              <p className="mt-1 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
                {headlessSelected.length > 0
                  ? "This employee does not have any head between you and them — you need to add a deadline (or select a Project Head below)."
                  : "No head is set between you and the team — you need to add a deadline (or select a Project Head below)."}
              </p>
            ) : !f.ends_on ? (
              <p className="mt-1 text-[11px] text-amber-700">
                Leave empty to notify the mediator Head between you and the team to set the deadline before releasing the project.
              </p>
            ) : null}
          </Field>

          <div className="sm:col-span-2">
            <div className="mb-1 text-xs font-medium text-slate-700">What is this project about? (optional)</div>
            <textarea rows={3} value={f.description} onChange={set("description")} className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-card focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-100" placeholder="Write project description or attach a voice note below…" />
          </div>

          <div className="sm:col-span-2">
            <div className="mb-1 text-xs font-medium text-slate-700">Special Note (optional)</div>
            <textarea rows={2} value={f.special_note} onChange={set("special_note")} className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-card focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-100" placeholder="Special note or instructions..." />
          </div>

          <div className="sm:col-span-2">
            <VoiceNoteInput
              notes={voiceNotes}
              onAdded={(vn) => setVoiceNotes((prev) => [...prev, vn])}
              onRemoved={(id) => setVoiceNotes((prev) => prev.filter((x) => x.id !== id))}
            />
          </div>

          <div className="sm:col-span-2">
            <div className="mb-1 text-xs font-medium text-slate-700">Expected result: what should exist when finished?</div>
            <textarea rows={2} value={f.expected_result} onChange={set("expected_result")} className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-card focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-100" placeholder="Key deliverables or outcome..." />
          </div>
        </div>

        {/* Collapsible Project Team & Reviewers */}
        <div
          className="space-y-3 border-t border-slate-100 pt-4"
          onFocusCapture={() => {
            // keep UX clean when typing into scope points below
          }}
        >
          <CollapsiblePeoplePicker
            label="Project team (optional)"
            hint="If selected, tasks created inside this project can only be assigned to these members."
            people={peopleList}
            loading={emps.isLoading}
            selectedIds={team}
            onToggle={toggle}
            open={teamOpen}
            onOpenChange={setTeamOpen}
            emptyButtonLabel="Choose team members"
          />

          <div className="rounded-xl border border-hairline bg-[#fafbfc] p-3.5">
            <button
              type="button"
              onClick={() => setReviewersOpen((v) => !v)}
              className="flex w-full items-center justify-between gap-2 text-left cursor-pointer"
            >
              <div>
                <div className="text-xs font-semibold text-brand-ink">
                  Heads &amp; QA reviewers (optional)
                  {(selectedHeads.length > 0 || selectedQAs.length > 0) && (
                    <span className="ml-2 font-medium text-indigo-600">
                      · {selectedHeads.length} head{selectedHeads.length === 1 ? "" : "s"}, {selectedQAs.length} QA
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-xs text-slate-500">
                  Defaults to the assignee’s department head and QA when left empty.
                </p>
              </div>
              {reviewersOpen ? <ChevronUp size={16} className="shrink-0 text-slate-500" /> : <ChevronDown size={16} className="shrink-0 text-slate-500" />}
            </button>

            {reviewersOpen && (
              <div className="mt-3 space-y-3 border-t border-slate-200/70 pt-3">
                <CollapsiblePeoplePicker
                  label="Project Heads / Sub-heads"
                  people={peopleList}
                  loading={emps.isLoading}
                  selectedIds={selectedHeads}
                  onToggle={toggleHead}
                  open={headsOpen}
                  onOpenChange={setHeadsOpen}
                  searchPlaceholder="Search heads / sub-heads…"
                  emptyButtonLabel="Select heads"
                />
                <CollapsiblePeoplePicker
                  label="Assigned QA testers"
                  hint="Multiple QA testers share one unified testing stage."
                  people={peopleList}
                  loading={emps.isLoading}
                  selectedIds={selectedQAs}
                  onToggle={toggleQA}
                  open={qasOpen}
                  onOpenChange={setQasOpen}
                  searchPlaceholder="Search QA members…"
                  emptyButtonLabel="Select QA"
                />
              </div>
            )}
          </div>
        </div>

        {/* Responsive Scope Points */}
        <div className="border-t border-slate-100 pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="text-xs font-semibold text-brand-ink">Project points (checklist / deliverables)</span>
              <p className="text-xs text-slate-500">Break work into points now or add more later.</p>
            </div>
            <Button type="button" variant="outline" className="text-xs py-1.5" onClick={() => setPoints([...points, { title: "", expected_result: "" }])}>
              <Plus size={14} /> Add point
            </Button>
          </div>
          <div className="mt-2.5 space-y-2.5">
            {points.map((p, i) => (
              <div key={i} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] items-center rounded-xl border border-hairline bg-[#fafbfc] p-2.5 sm:border-0 sm:bg-transparent sm:p-0">
                <Input
                  placeholder={`Point ${i + 1}`}
                  value={p.title}
                  onChange={(e) => setPoints(points.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)))}
                />
                <Input
                  placeholder="Expected result (optional)"
                  value={p.expected_result}
                  onChange={(e) => setPoints(points.map((x, j) => (j === i ? { ...x, expected_result: e.target.value } : x)))}
                />
                {points.length > 1 && (
                  <Button
                    type="button"
                    variant="ghost"
                    aria-label="Remove point"
                    onClick={() => setPoints(points.filter((_, j) => j !== i))}
                    className="justify-self-end"
                  >
                    <Trash2 size={16} />
                  </Button>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
          <Button type="submit" disabled={create.isPending} className="w-full sm:w-auto">
            {create.isPending ? "Creating project…" : "Create project"}
          </Button>
          <ErrorNote error={create.error} />
        </div>
      </form>

      <AiAssistModal
        isOpen={aiOpen}
        onClose={() => setAiOpen(false)}
        title={f.name}
        companyId={selectedCompanyId ? Number(selectedCompanyId) : 1}
        priority={f.priority}
        targetType="project"
        existingDescription={f.description}
        existingSpecialNote={f.special_note}
        onApply={(desc, note) => {
          setF((prev) => ({ ...prev, description: desc, special_note: note }));
        }}
        onApplyDescription={(desc) => setF((prev) => ({ ...prev, description: desc }))}
        onApplySpecialNote={(note) => setF((prev) => ({ ...prev, special_note: note }))}
      />
    </Card>
  );
}
