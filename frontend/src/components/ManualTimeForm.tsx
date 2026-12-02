import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Clock } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Button, ErrorNote, Field, Input, Select } from "@/components/ui";
import { api } from "@/lib/api";

export function ManualTimeForm({
  taskId,
  projectId,
  taskOptions,
  onDone,
  onCancel,
  allowTargetPick = false,
}: {
  taskId?: number | null;
  projectId?: number | null;
  taskOptions?: { id: number; task_no: string; title: string }[];
  onDone?: () => void;
  onCancel?: () => void;
  allowTargetPick?: boolean;
}) {
  const qc = useQueryClient();
  const today = new Date().toISOString().slice(0, 10);
  const [selectedTaskId, setSelectedTaskId] = useState(taskId ? String(taskId) : "");
  const [hours, setHours] = useState("1");
  const [minutes, setMinutes] = useState("0");
  const [workDate, setWorkDate] = useState(today);
  const [note, setNote] = useState("");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const mut = useMutation({
    mutationFn: () =>
      api("/time/manual-daily", {
        body: {
          task_id: selectedTaskId ? Number(selectedTaskId) : taskId ?? null,
          project_id: projectId ?? null,
          hours: Number(hours || 0),
          minutes: Number(minutes || 0),
          work_date: workDate || today,
          note: note.trim(),
        },
      }),
    onSuccess: () => {
      setNote("");
      setSavedMsg("Hours logged cleanly.");
      for (const k of ["task", "project", "projects", "time", "tasks"]) {
        void qc.invalidateQueries({ queryKey: [k] });
      }
      onDone?.();
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setSavedMsg(null);
    mut.mutate();
  };

  return (
    <form onSubmit={submit} className="rounded-lg border border-slate-200 bg-slate-50/80 p-3.5 space-y-3">
      <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
        <Clock size={14} className="text-indigo-600" />
        <span>Log Manual Hours (Forgot Start / End?)</span>
      </div>
      <div className="grid gap-3 sm:grid-cols-4">
        {allowTargetPick && taskOptions && taskOptions.length > 0 && (
          <div className="sm:col-span-4">
            <Field label="Task inside this project (optional — leave blank for general project hours)">
              <Select value={selectedTaskId} onChange={(e) => setSelectedTaskId(e.target.value)}>
                <option value="">General project work</option>
                {taskOptions.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.task_no} · {t.title}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
        )}
        <Field label="Hours (0–16)">
          <Input type="number" min={0} max={16} required value={hours} onChange={(e) => setHours(e.target.value)} />
        </Field>
        <Field label="Minutes (0–59)">
          <Input type="number" min={0} max={59} required value={minutes} onChange={(e) => setMinutes(e.target.value)} />
        </Field>
        <Field label="Date worked">
          <Input type="date" max={today} required value={workDate} onChange={(e) => setWorkDate(e.target.value)} />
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
              onClick={() => { setHours(q.h); setMinutes(q.m); }}
              className="rounded border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 hover:bg-indigo-50 hover:text-indigo-700 cursor-pointer"
            >
              +{q.label}
            </button>
          ))}
        </div>
        <div className="sm:col-span-4">
          <Field label="What did you work on? (required)">
            <Input required minLength={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Finished API testing and bug fixes..." />
          </Field>
        </div>
      </div>
      <ErrorNote error={mut.error} />
      {savedMsg && <p className="text-xs font-medium text-emerald-700">{savedMsg}</p>}
      <div className="flex items-center gap-2">
        <Button type="submit" disabled={mut.isPending}>{mut.isPending ? "Saving…" : "Save Manual Hours"}</Button>
        {onCancel && <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>}
      </div>
    </form>
  );
}
