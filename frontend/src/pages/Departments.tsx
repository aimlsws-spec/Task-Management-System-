import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Building2, Network, Users } from "lucide-react";
import { useState, useEffect, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, Button, Card, ErrorNote, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Dept = {
  id: number;
  name: string;
  code: string;
  company_id?: number;
  head_employee_id: number | null;
  sub_head_employee_id: number | null;
  head_employee_ids?: number[];
  sub_head_employee_ids?: number[];
  qa_employee_id: number | null;
  is_active: boolean;
  is_system: boolean;
  self_service: boolean;
  is_shared?: boolean;
  company_ids?: number[];
};
type Emp = { id: number; full_name: string; is_active: boolean };

/** Administration > Departments: add, rename, activate/deactivate, delete, choose heads and QA testers, control sign-up visibility. */
export function Departments() {
  const qc = useQueryClient();
  const { can } = useAuth();
  const [params] = useSearchParams();
  const isAdding = params.get("add") === "1";

  const depts = useQuery({ queryKey: ["departments"], queryFn: () => api<Dept[]>("/departments") });
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<Array<{ id: number; name: string; code: string }>>("/companies") });
  const emps = useQuery({ queryKey: ["employees", "all"], queryFn: () => api<{ items: Emp[] }>("/employees", { params: { page_size: 200 } }), enabled: can("employee.view") });
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [codeTouched, setCodeTouched] = useState(false);
  const [selectedCompanyId, setSelectedCompanyId] = useState("");
  const [filterCompanyId, setFilterCompanyId] = useState("");
  const [regroup, setRegroup] = useState(true);
  const [editing, setEditing] = useState<{ id: number; name: string } | null>(null);
  const [managingLeaders, setManagingLeaders] = useState<Dept | null>(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const qCid = params.get("company_id");
    if (qCid) {
      setSelectedCompanyId(qCid);
      setFilterCompanyId(qCid);
    } else if (companies.data && companies.data.length > 0 && !selectedCompanyId) {
      setSelectedCompanyId(String(companies.data[0].id));
    }
  }, [companies.data, selectedCompanyId, params]);

  const handleNameChange = (val: string) => {
    setName(val);
    if (!codeTouched) {
      const generated = val
        .trim()
        .replace(/[^a-zA-Z0-9]+/g, "-")
        .toUpperCase()
        .slice(0, 15);
      setCode(generated);
    }
  };

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["departments"] });
    qc.invalidateQueries({ queryKey: ["employees"] });
    qc.invalidateQueries({ queryKey: ["hierarchy"] });
  };

  const create = useMutation({
    mutationFn: () =>
      api("/departments", {
        body: {
          name,
          code,
          company_id: selectedCompanyId ? Number(selectedCompanyId) : null,
        },
      }),
    onSuccess: () => {
      setName("");
      setCode("");
      setCodeTouched(false);
      refresh();
    },
  });
  const patch = useMutation({ mutationFn: (v: { id: number; body: Record<string, unknown> }) => api(`/departments/${v.id}`, { method: "PATCH", body: v.body }), onSuccess: () => { setEditing(null); refresh(); } });
  const del = useMutation({ mutationFn: (id: number) => api(`/departments/${id}`, { method: "DELETE" }), onSuccess: refresh });
  const setHead = useMutation({
    mutationFn: (v: { id: number; head: number | null }) => api<{ members_moved: number }>(`/departments/${v.id}/head`, { method: "PUT", body: { head_employee_id: v.head, regroup_members: regroup } }),
    onSuccess: (r) => { setNotice(r.members_moved ? `${r.members_moved} member(s) moved under the new head.` : ""); refresh(); },
  });
  const setSubHead = useMutation({
    mutationFn: (v: { id: number; subhead: number | null }) => api(`/departments/${v.id}/subhead`, { method: "PUT", body: { sub_head_employee_id: v.subhead } }),
    onSuccess: () => { setNotice("Department SubHead updated."); refresh(); },
  });
  const setQa = useMutation({
    mutationFn: (v: { id: number; qa: number | null }) => api(`/departments/${v.id}/qa`, { method: "PUT", body: { qa_employee_id: v.qa } }),
    onSuccess: refresh,
  });
  const submit = (e: FormEvent) => { e.preventDefault(); create.mutate(); };
  const err = create.error ?? patch.error ?? del.error ?? setHead.error ?? setSubHead.error ?? setQa.error;

  const currentSelectedCompany = companies.data?.find((c) => String(c.id) === selectedCompanyId);
  const filteredDepts = depts.data?.filter(
    (d) => !filterCompanyId || String(d.company_id) === filterCompanyId || d.company_ids?.includes(Number(filterCompanyId))
  ) || [];
  const customDeptsCount = filteredDepts.filter((d) => !d.is_system && d.code !== "UNASSIGNED").length;

  return (
    <>
      <PageHeader
        title="Departments & Leadership"
        subtitle="Step 2 of Organization Setup: Founder, CEO, and COO define functional departments before structuring hierarchy and inviting employees."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/hierarchy"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
            >
              <Network size={15} /> Configure Hierarchy
            </Link>
            <Link
              to="/role-invites"
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50/60 px-3 py-2 text-xs font-semibold text-indigo-700 shadow-sm hover:bg-indigo-100 transition-colors"
            >
              <span>✉️</span> Invite Team Members
            </Link>
            <Link
              to="/employees"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
            >
              <Users size={15} /> Employees Directory
            </Link>
          </div>
        }
      />

      {/* Stepper Flow Header */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-100 bg-gradient-to-r from-indigo-50/70 to-slate-50 p-4 text-xs">
        <div className="flex items-center gap-2.5">
          <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 font-bold text-white text-[11px] uppercase tracking-wide">
            Step 2
          </span>
          <div>
            <span className="font-semibold text-slate-900">Define Functional Departments</span>
            <span className="ml-2 text-slate-500">
              Create the departments for your company (e.g. Engineering, Sales, QA, HR). Next, configure hierarchy and invite team members.
            </span>
          </div>
        </div>
        <div className="flex items-center gap-3 font-medium">
          <Link to="/hierarchy" className="inline-flex items-center gap-1 text-indigo-700 hover:text-indigo-900 underline underline-offset-2">
            Step 3: Hierarchy <ArrowRight size={13} />
          </Link>
          <span className="text-slate-300">·</span>
          <Link to="/role-invites" className="inline-flex items-center gap-1 text-indigo-700 hover:text-indigo-900 underline underline-offset-2">
            Step 4: Invite Team <ArrowRight size={13} />
          </Link>
        </div>
      </div>

      <Card className={`mb-5 p-5 transition-all ${isAdding ? "border-indigo-400 bg-indigo-50/20 shadow-md ring-2 ring-indigo-100" : ""}`}>
        <h2 className="mb-1 text-sm font-semibold text-slate-900">Create New Department</h2>
        <p className="mb-4 text-xs text-slate-500">
          Departments represent your functional teams within {currentSelectedCompany ? currentSelectedCompany.name : "your company"}.
        </p>
        <form onSubmit={submit} className="grid gap-3 sm:flex sm:flex-wrap sm:items-end">
          <Field label="Department Name">
            <Input
              required
              placeholder="e.g. Software Development"
              value={name}
              onChange={(e) => handleNameChange(e.target.value)}
              className="w-full sm:w-64"
            />
          </Field>
          <Field label="Department Code">
            <Input
              required
              pattern="[A-Za-z0-9_-]+"
              placeholder="e.g. DEV"
              value={code}
              onChange={(e) => {
                setCode(e.target.value.toUpperCase());
                setCodeTouched(true);
              }}
              className="w-full sm:w-36 uppercase font-mono text-xs"
            />
          </Field>
          {companies.data && companies.data.length > 0 && (
            <Field label="Company">
              <Select
                value={selectedCompanyId}
                onChange={(e) => {
                  setSelectedCompanyId(e.target.value);
                  setFilterCompanyId(e.target.value);
                }}
                className="w-full sm:w-56 font-medium"
              >
                {companies.data.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.code.toUpperCase()})
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Button type="submit" disabled={create.isPending || !name.trim() || !code.trim()} className="w-full bg-indigo-600 text-white hover:bg-indigo-700 sm:w-auto">
            <Building2 size={15} /> Add Department
          </Button>
        </form>
        <label className="mt-4 flex items-center gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={regroup} onChange={(e) => setRegroup(e.target.checked)} />
          When appointing or changing a department head, automatically move existing members under the new head
        </label>
        {notice && <p className="mt-2 text-xs font-medium text-green-700">{notice}</p>}
        <div className="mt-3"><ErrorNote error={err} /></div>
      </Card>

      <Card className="overflow-x-auto">
        {companies.data && companies.data.length > 1 && (
          <div className="flex items-center justify-between border-b border-slate-100 p-3 text-xs bg-slate-50/50">
            <span className="font-medium text-slate-600">Filter by Company:</span>
            <Select
              className="max-w-xs text-xs py-1 font-medium"
              value={filterCompanyId}
              onChange={(e) => setFilterCompanyId(e.target.value)}
            >
              <option value="">All Companies</option>
              {companies.data.map((c) => (
                <option key={c.id} value={String(c.id)}>
                  {c.name} ({c.code})
                </option>
              ))}
            </Select>
          </div>
        )}
        {depts.isLoading ? <Spinner /> : (
          <>
            {customDeptsCount === 0 && (
              <div className="p-6 text-center text-xs text-slate-500 bg-slate-50/40 border-b border-slate-100">
                <p className="font-medium text-slate-700">No custom departments created yet for this company.</p>
                <p className="mt-1 text-slate-400">Use the form above to add departments like Engineering, Sales, QA, or HR.</p>
              </div>
            )}
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="p-3">Department</th>
                  <th className="p-3">Company</th>
                  <th className="p-3">Head</th>
                  <th className="p-3">SubHead</th>
                  <th className="p-3">QA tester</th>
                  <th className="p-3">Shown at sign-up</th>
                  <th className="p-3">Status</th>
                  <th className="p-3" />
                </tr>
              </thead>
              <tbody>
                {filteredDepts.map((d) => (
                  <tr key={d.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/50 transition-colors">
                    <td className="p-3">
                      {editing?.id === d.id ? (
                        <div className="flex flex-wrap gap-2">
                          <Input value={editing.name} onChange={(e) => setEditing({ id: d.id, name: e.target.value })} className="w-full sm:max-w-48 text-xs" />
                          <Button onClick={() => patch.mutate({ id: d.id, body: { name: editing.name } })}>Save</Button>
                          <Button variant="outline" onClick={() => setEditing(null)}>Cancel</Button>
                        </div>
                      ) : (
                        <>
                          <div className="font-medium text-slate-900 flex items-center gap-1.5">
                            {d.name}
                            {d.is_system && (
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                                System Holding
                              </span>
                            )}
                          </div>
                          <div className="text-xs font-mono text-slate-400">{d.code}</div>
                        </>
                      )}
                    </td>
                    <td className="p-3">
                      <span className="text-xs text-slate-600 font-medium">
                        {companies.data?.find((c) => c.id === d.company_id)?.name || (d.is_shared ? "Shared / All" : "Primary")}
                      </span>
                    </td>
                    <td className="p-3">
                      <Select className="max-w-56 text-xs" value={d.head_employee_id ?? ""} onChange={(e) => setHead.mutate({ id: d.id, head: e.target.value ? Number(e.target.value) : null })}>
                        <option value="">No head</option>
                        {emps.data?.items.filter((e) => e.is_active || e.id === d.head_employee_id).map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
                      </Select>
                    </td>
                    <td className="p-3">
                      <Select className="max-w-56 text-xs" value={d.sub_head_employee_id ?? ""} onChange={(e) => setSubHead.mutate({ id: d.id, subhead: e.target.value ? Number(e.target.value) : null })}>
                        <option value="">No subhead</option>
                        {emps.data?.items.filter((e) => e.is_active || e.id === d.sub_head_employee_id).map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
                      </Select>
                    </td>
                    <td className="p-3">
                      {d.is_system ? <span className="text-slate-400">—</span> : (
                        <Select className="max-w-56 text-xs" aria-label={`QA tester for ${d.name}`} value={d.qa_employee_id ?? ""} onChange={(e) => setQa.mutate({ id: d.id, qa: e.target.value ? Number(e.target.value) : null })}>
                          <option value="">No QA step</option>
                          {emps.data?.items.filter((e) => e.is_active || e.id === d.qa_employee_id).map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
                        </Select>
                      )}
                    </td>
                    <td className="p-3">
                      {d.is_system ? <span className="text-slate-400">—</span> : (
                        <input type="checkbox" aria-label={`Show ${d.name} at sign-up`} checked={d.self_service} onChange={(e) => patch.mutate({ id: d.id, body: { self_service: e.target.checked } })} />
                      )}
                    </td>
                    <td className="p-3"><Badge tone={d.is_active ? "green" : "grey"}>{d.is_active ? "Active" : "Inactive"}</Badge></td>
                    <td className="whitespace-nowrap p-3 text-right">
                      {!d.is_system && <Button variant="ghost" onClick={() => setManagingLeaders(d)}>Leaders</Button>}
                      {!d.is_system && editing?.id !== d.id && <Button variant="ghost" onClick={() => setEditing({ id: d.id, name: d.name })}>Rename</Button>}
                      {!d.is_system && <Button variant="ghost" onClick={() => patch.mutate({ id: d.id, body: { is_active: !d.is_active } })}>{d.is_active ? "Deactivate" : "Activate"}</Button>}
                      {!d.is_system && <Button variant="ghost" className="text-red-600 hover:text-red-700" onClick={() => confirm(`Delete ${d.name}? This only works for an empty department.`) && del.mutate(d.id)}>Delete</Button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Card>

      {managingLeaders && (
        <ManageLeadersModal
          dept={managingLeaders}
          emps={emps.data?.items ?? []}
          onClose={() => setManagingLeaders(null)}
          onSaved={() => {
            setManagingLeaders(null);
            setNotice("Department leaders updated successfully.");
            refresh();
          }}
        />
      )}
    </>
  );
}

function ManageLeadersModal({ dept, emps, onClose, onSaved }: { dept: Dept; emps: Emp[]; onClose: () => void; onSaved: () => void }) {
  const [headIds, setHeadIds] = useState<number[]>(dept.head_employee_ids ?? (dept.head_employee_id ? [dept.head_employee_id] : []));
  const [subHeadIds, setSubHeadIds] = useState<number[]>(dept.sub_head_employee_ids ?? (dept.sub_head_employee_id ? [dept.sub_head_employee_id] : []));
  const [search, setSearch] = useState("");

  const filtered = emps.filter((e) => e.is_active && e.full_name.toLowerCase().includes(search.toLowerCase()));

  const save = useMutation({
    mutationFn: () => api(`/departments/${dept.id}/leaders`, {
      method: "PUT",
      body: { head_employee_ids: headIds, sub_head_employee_ids: subHeadIds },
    }),
    onSuccess: onSaved,
  });

  const toggleHead = (id: number) => setHeadIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  const toggleSubHead = (id: number) => setSubHeadIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <Card className="w-full max-w-lg p-5">
        <h2 className="text-base font-semibold text-brand-ink">Manage Leaders for {dept.name}</h2>
        <p className="mt-1 text-xs text-slate-500">Multiple Heads and SubHeads can exist in a department. An employee can hold both Head and SubHead roles.</p>
        <Input className="my-3 text-xs" placeholder="Filter employees..." value={search} onChange={(e) => setSearch(e.target.value)} />
        <div className="max-h-60 overflow-y-auto space-y-2 rounded-lg border border-hairline p-2">
          {filtered.map((e) => (
            <div key={e.id} className="flex items-center justify-between rounded p-1.5 hover:bg-slate-50 text-xs">
              <span className="font-medium text-slate-800">{e.full_name}</span>
              <div className="flex items-center gap-4">
                <label className="flex items-center gap-1 cursor-pointer">
                  <input type="checkbox" checked={headIds.includes(e.id)} onChange={() => toggleHead(e.id)} />
                  <span>Head</span>
                </label>
                <label className="flex items-center gap-1 cursor-pointer">
                  <input type="checkbox" checked={subHeadIds.includes(e.id)} onChange={() => toggleSubHead(e.id)} />
                  <span>SubHead</span>
                </label>
              </div>
            </div>
          ))}
          {filtered.length === 0 && <p className="text-xs text-slate-400 p-2">No matching employees.</p>}
        </div>
        <div className="mt-4 flex items-center justify-end gap-2">
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button disabled={save.isPending} onClick={() => save.mutate()}>Save Leaders</Button>
        </div>
        <ErrorNote error={save.error} />
      </Card>
    </div>
  );
}
