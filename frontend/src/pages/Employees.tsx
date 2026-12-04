import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MailCheck, Network, UserPlus } from "lucide-react";
import { useState, useMemo, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, Button, Card, ErrorNote, Field, Input, PageHeader, PasswordInput, Select, Spinner } from "@/components/ui";
import { PendingApprovalsCard } from "@/components/PendingApprovalsCard";
import { DeadlineMissModal } from "@/components/DeadlineMissModal";
import { api } from "@/lib/api";
import { Can, useAuth } from "@/lib/auth";

type Employee = {
  id: number; employee_code: string; full_name: string; email: string; job_title: string | null;
  department_id: number; company_id?: number; status: string; is_active: boolean; roles: string[]; reports_to_id: number | null;
  supervised_department_ids?: number[];
  missed_deadline_count?: number;
};
type Dept = { id: number; name: string; code: string; company_id?: number; company_ids?: number[]; is_active: boolean; is_system?: boolean };
type Company = { id: number; name: string; code: string };
type Page = { items: Employee[]; total: number };

export function Employees() {
  const qc = useQueryClient();
  const { can, me } = useAuth();
  const isOwner = Boolean(me?.roles?.includes("owner"));
  const isCeo = Boolean(me?.roles?.includes("ceo") && !isOwner && !me?.roles?.includes("admin"));
  const isManager = Boolean(me?.roles?.includes("manager") && !isOwner && !me?.roles?.includes("admin") && !isCeo);
  const callerSupervisedIds = me?.employee?.supervised_department_ids ?? [];

  const [params] = useSearchParams();
  const [q, setQ] = useState("");
  const [dept, setDept] = useState("");
  const [companyId, setCompanyId] = useState("");
  const [creating, setCreating] = useState(params.get("add") === "1");
  const [editing, setEditing] = useState<Employee | null>(null);
  const [missEmpId, setMissEmpId] = useState<number | null>(null);

  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<Company[]>("/companies") });
  const depts = useQuery({ queryKey: ["departments"], queryFn: () => api<Dept[]>("/departments") });
  const list = useQuery({
    queryKey: ["employees", q, dept, companyId],
    queryFn: () => api<Page>("/employees", { params: { q, department_id: dept, company_id: companyId || undefined, page_size: 100 } }),
  });
  const deptName = (id: number) => depts.data?.find((d) => d.id === id)?.name ?? "—";
  const visibleDepts = useMemo(
    () =>
      (depts.data ?? []).filter(
        (d) =>
          !d.is_system &&
          d.code !== "MGMT" &&
          d.code !== "UNASSIGNED" &&
          (!isManager || callerSupervisedIds.length === 0 || callerSupervisedIds.includes(d.id)),
      ),
    [depts.data, isManager, callerSupervisedIds],
  );
  const byId = new Map(list.data?.items.map((e) => [e.id, e.full_name]));

  const deactivate = useMutation({
    mutationFn: (id: number) => api(`/employees/${id}/deactivate`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });

  return (
    <>
      <PageHeader
        title="Employees & Staff Directory"
        subtitle={`${list.data?.total ?? 0} people in your scope`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/role-emails"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
            >
              <MailCheck size={15} /> Invite by Email
            </Link>
            {can("hierarchy.manage") && (
              <Link
                to="/hierarchy"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
              >
                <Network size={15} /> View Hierarchy
              </Link>
            )}
            <Can permission="employee.manage">
              <Button onClick={() => setCreating((v) => !v)} className="bg-indigo-600 hover:bg-indigo-700 text-white">
                <UserPlus size={15} /> {creating ? "Close Form" : "Add Employee Directly"}
              </Button>
            </Can>
          </div>
        }
      />
      {creating && (
        <CreateEmployee
          depts={depts.data ?? []}
          employees={list.data?.items ?? []}
          companies={companies.data ?? []}
          isCeo={isCeo}
          onDone={() => { setCreating(false); qc.invalidateQueries({ queryKey: ["employees"] }); qc.invalidateQueries({ queryKey: ["hierarchy-tree"] }); }}
        />
      )}
      {editing && (
        <EditEmployee
          key={editing.id}
          emp={editing}
          depts={depts.data ?? []}
          employees={list.data?.items ?? []}
          isCeo={isCeo}
          onClose={() => setEditing(null)}
          onDone={() => { setEditing(null); qc.invalidateQueries({ queryKey: ["employees"] }); qc.invalidateQueries({ queryKey: ["hierarchy-tree"] }); }}
        />
      )}
      {can("employee.manage") && (
        <div className="mb-4">
          <PendingApprovalsCard companyId={companyId} compact={true} />
        </div>
      )}
      <div className="mb-4 flex flex-wrap gap-3">
        <Input className="w-full sm:max-w-xs" placeholder="Search name or code" value={q} onChange={(e) => setQ(e.target.value)} />
        {companies.data && companies.data.length > 1 && (
          <Select className="w-full sm:max-w-xs" value={companyId} onChange={(e) => setCompanyId(e.target.value)}>
            <option value="">All companies</option>
            {companies.data.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.code.toUpperCase()})</option>)}
          </Select>
        )}
        <Select className="w-full sm:max-w-xs" value={dept} onChange={(e) => setDept(e.target.value)}>
          <option value="">All departments</option>
          {visibleDepts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </Select>
      </div>
      <Card className="overflow-x-auto">
        {list.isLoading ? <Spinner /> : (
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
              <tr><th className="p-3">Name</th><th className="p-3">Department</th><th className="p-3">Roles</th><th className="p-3">Reports to</th><th className="p-3">Missed</th><th className="p-3">Status</th><th className="p-3" /></tr>
            </thead>
            <tbody>
              {list.data?.items.map((e) => {
                const isFounderRow = e.roles.includes("owner");
                const isProtectedAccount = isFounderRow || e.roles.includes("admin");
                const visibleRoles = isFounderRow ? ["owner"] : e.roles;
                const displayName = isFounderRow && e.full_name === "Administrator" ? "Founder" : e.full_name;
                const displayTitle = isFounderRow && e.job_title === "System Administrator" ? "Founder" : (e.job_title ?? e.email);
                const missCount = e.missed_deadline_count ?? 0;
                return (
                  <tr key={e.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/80 transition-colors">
                    <td className="p-3"><div className="font-medium text-slate-900">{displayName}</div><div className="text-xs text-slate-500">{e.employee_code} · {displayTitle}</div></td>
                    <td className="p-3 text-slate-700">
                      {e.roles.includes("manager") && e.supervised_department_ids && e.supervised_department_ids.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {e.supervised_department_ids.map((did) => (
                            <span key={did} className="inline-flex items-center px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 text-[11px] font-medium border border-indigo-200">
                              {deptName(did)}
                            </span>
                          ))}
                        </div>
                      ) : (
                        deptName(e.department_id)
                      )}
                    </td>
                    <td className="p-3"><div className="flex flex-wrap gap-1">{visibleRoles.map((r) => <Badge key={r} tone={r === "owner" ? "orange" : r === "ceo" ? "purple" : r === "manager" ? "indigo" : "grey"}>{r === "owner" ? "Founder" : r.replace("_", " ")}</Badge>)}</div></td>
                    <td className="p-3 text-slate-700">{e.reports_to_id ? byId.get(e.reports_to_id) ?? `#${e.reports_to_id}` : "—"}</td>
                    <td className="p-3">
                      {isProtectedAccount ? (
                        <span className="text-xs text-slate-400">—</span>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setMissEmpId(e.id)}
                          className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold transition-colors ${
                            missCount > 0
                              ? "border-red-200 bg-red-50 text-red-700 hover:bg-red-100"
                              : "border-slate-200 bg-slate-50 text-slate-500 hover:bg-slate-100"
                          }`}
                          title="Click to inspect missed deadline reasons and reassignments"
                        >
                          ×{missCount}
                        </button>
                      )}
                    </td>
                    <td className="p-3"><Badge tone={e.is_active ? "green" : "grey"}>{e.is_active ? e.status.replace("_", " ") : "inactive"}</Badge></td>
                    <td className="p-3 text-right">
                      {isProtectedAccount ? (
                        <span className="text-[11px] font-medium text-slate-400">Protected</span>
                      ) : (
                        <>
                          {can("employee.manage") && e.is_active && (
                            <Button variant="ghost" onClick={() => setEditing(e)}>Edit</Button>
                          )}
                          {can("employee.manage") && e.is_active && (
                            <Button variant="ghost" className="text-red-600 hover:text-red-700" onClick={() => confirm(`Deactivate ${e.full_name}? They will be signed out immediately.`) && deactivate.mutate(e.id)}>Deactivate</Button>
                          )}
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </Card>
      <ErrorNote error={list.error ?? deactivate.error} />
      {missEmpId !== null && (
        <DeadlineMissModal
          employeeId={missEmpId}
          onClose={() => setMissEmpId(null)}
        />
      )}
    </>
  );
}

const ALL_ROLES = ["employee", "sub_head", "department_head", "manager", "ceo", "owner"];

function EditEmployee({ emp, depts, employees, isCeo, onClose, onDone }: { emp: Employee; depts: Dept[]; employees: Employee[]; isCeo: boolean; onClose: () => void; onDone: () => void }) {
  const { can, me } = useAuth();
  const isOwner = Boolean(me?.roles?.includes("owner"));
  const isAdmin = Boolean(me?.roles?.includes("admin"));
  const isManager = Boolean(me?.roles?.includes("manager") && !isOwner && !isAdmin && !isCeo);
  const callerSupervisedIds = me?.employee?.supervised_department_ids ?? [];
  const canManageHierarchy = can("hierarchy.manage");

  const allowedRoles = useMemo(() => {
    if (isManager) return ["employee", "sub_head", "department_head"];
    if (isCeo) return ["employee", "sub_head", "department_head", "manager"];
    return ALL_ROLES;
  }, [isCeo, isManager]);

  const selectableDepts = useMemo(() => {
    return depts.filter((d) => {
      if (!(d.is_active || String(d.id) === String(emp.department_id))) return false;
      if (d.is_system || d.code === "MGMT" || d.code === "UNASSIGNED") {
        return String(d.id) === String(emp.department_id);
      }
      if (isManager && callerSupervisedIds.length > 0 && !callerSupervisedIds.includes(d.id)) {
        return false;
      }
      return true;
    });
  }, [depts, emp.department_id, isManager, callerSupervisedIds]);

  const scopeDepts = useMemo(
    () => depts.filter((d) => d.is_active && !d.is_system && d.code !== "MGMT" && d.code !== "UNASSIGNED"),
    [depts],
  );

  const [f, setF] = useState({
    job_title: emp.job_title ?? "",
    department_id: String(emp.department_id),
    role: emp.roles[0] ?? "employee",
    reports_to_id: emp.reports_to_id ? String(emp.reports_to_id) : "",
    status: emp.status === "on_leave" ? "on_leave" : "active",
  });
  const [supervisedDeptIds, setSupervisedDeptIds] = useState<number[]>(emp.supervised_department_ids ?? []);

  const m = useMutation({
    mutationFn: async () => {
      const patch: Record<string, unknown> = { job_title: f.job_title || null, department_id: Number(f.department_id), status: f.status };
      // Only send roles when changed: a role change signs that user out so new permissions apply at once.
      if (f.role !== (emp.roles[0] ?? "employee")) patch.role_codes = [f.role];
      if (!isManager && f.role === "manager") {
        patch.supervised_department_ids = supervisedDeptIds;
      }
      await api(`/employees/${emp.id}`, { method: "PATCH", body: patch });
      const newBoss = f.reports_to_id ? Number(f.reports_to_id) : null;
      if (canManageHierarchy && newBoss !== emp.reports_to_id) {
        await api("/hierarchy/relationships", { body: { employee_id: emp.id, reports_to_id: newBoss } });
      }
    },
    onSuccess: onDone,
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = (e: FormEvent) => { e.preventDefault(); m.mutate(); };
  return (
    <Card className="mb-5 p-5">
      <h2 className="mb-4 text-sm font-semibold text-slate-900">Edit {emp.full_name} <span className="font-normal text-slate-500">· {emp.employee_code}</span></h2>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Job title"><Input value={f.job_title} onChange={set("job_title")} /></Field>
        <Field label="Department">
          <Select value={f.department_id} onChange={set("department_id")}>
            {selectableDepts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
        </Field>
        <Field label="Role">
          <Select value={f.role} onChange={set("role")}>
            {[...new Set([...allowedRoles, f.role])].map((r) => <option key={r} value={r}>{r === "owner" ? "Founder" : r.replace("_", " ")}</option>)}
          </Select>
        </Field>
        {canManageHierarchy && (
          <Field label="Reports to">
            <Select value={f.reports_to_id} onChange={set("reports_to_id")}>
              <option value="">None (Top Level / Executive)</option>
              {employees.filter((e) => e.id !== emp.id).map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
            </Select>
          </Field>
        )}
        <Field label="Availability">
          <Select value={f.status} onChange={set("status")}>
            <option value="active">Active</option>
            <option value="on_leave">On leave</option>
          </Select>
        </Field>
        {!isManager && f.role === "manager" && (
          <div className="sm:col-span-2 lg:col-span-3 rounded-lg border border-indigo-200 bg-indigo-50/40 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-800">Departments Supervised by COO ({supervisedDeptIds.length} selected)</span>
              <div className="flex gap-2 text-xs">
                <button type="button" onClick={() => setSupervisedDeptIds(scopeDepts.map((d) => d.id))} className="text-indigo-700 hover:underline">Select all</button>
                <span className="text-slate-300">|</span>
                <button type="button" onClick={() => setSupervisedDeptIds([])} className="text-slate-600 hover:underline">Clear</button>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {scopeDepts.map((d) => {
                const checked = supervisedDeptIds.includes(d.id);
                return (
                  <label
                    key={d.id}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-xs font-medium cursor-pointer ${
                      checked ? "bg-indigo-600 text-white border-indigo-600" : "bg-white text-slate-700 border-slate-200"
                    }`}
                  >
                    <input
                      type="checkbox"
                      className="sr-only"
                      checked={checked}
                      onChange={(e) =>
                        setSupervisedDeptIds((prev) =>
                          e.target.checked ? (prev.includes(d.id) ? prev : [...prev, d.id]) : prev.filter((id) => id !== d.id),
                        )
                      }
                    />
                    <span>{d.name}</span>
                  </label>
                );
              })}
            </div>
          </div>
        )}
        <div className="flex items-end gap-2">
          <Button type="submit" disabled={m.isPending} className="bg-indigo-600 hover:bg-indigo-700 text-white">Save changes</Button>
          <Button type="button" variant="outline" onClick={onClose}>Cancel</Button>
        </div>
        <div className="sm:col-span-2 lg:col-span-3"><ErrorNote error={m.error} /></div>
      </form>
    </Card>
  );
}

export function CreateEmployee({ depts, employees, companies, isCeo, onDone }: { depts: Dept[]; employees: Employee[]; companies: Company[]; isCeo: boolean; onDone: () => void }) {
  const { me } = useAuth();
  const isOwner = Boolean(me?.roles?.includes("owner"));
  const isAdmin = Boolean(me?.roles?.includes("admin"));
  const isManager = Boolean(me?.roles?.includes("manager") && !isOwner && !isAdmin && !isCeo);
  const callerSupervisedIds = me?.employee?.supervised_department_ids ?? [];

  const allowedRoles = useMemo(() => {
    if (isManager) return ["employee", "sub_head", "department_head"];
    if (isCeo) return ["employee", "sub_head", "department_head", "manager"];
    return ALL_ROLES;
  }, [isCeo, isManager]);

  const [f, setF] = useState({
    email: "", full_name: "", employee_code: "",
    company_id: companies.length > 0 ? String(companies[0].id) : "1",
    department_id: "", job_title: "", temp_password: "", role: "employee", reports_to_id: ""
  });
  const [supervisedDeptIds, setSupervisedDeptIds] = useState<number[]>([]);

  // Filter departments for chosen company (and caller's supervised scope when COO)
  const availableDepts = useMemo(() => {
    const cid = Number(f.company_id);
    return depts.filter((d) => {
      if (!d.is_active || d.is_system || d.code === "MGMT" || d.code === "UNASSIGNED") return false;
      if (isManager && callerSupervisedIds.length > 0 && !callerSupervisedIds.includes(d.id)) return false;
      if (!d.company_id && (!d.company_ids || d.company_ids.length === 0)) return true;
      if (d.company_id === cid) return true;
      return Array.isArray(d.company_ids) && d.company_ids.includes(cid);
    });
  }, [depts, f.company_id, isManager, callerSupervisedIds]);

  const m = useMutation({
    mutationFn: () =>
      api("/employees", {
        body: {
          email: f.email, full_name: f.full_name, employee_code: f.employee_code.trim() || undefined,
          department_id: Number(f.department_id || supervisedDeptIds[0]),
          company_id: Number(f.company_id) || undefined,
          job_title: f.job_title || null, temp_password: f.temp_password, role_codes: [f.role],
          reports_to_id: f.reports_to_id ? Number(f.reports_to_id) : null,
          supervised_department_ids: !isManager && f.role === "manager" ? supervisedDeptIds : undefined,
        },
      }),
    onSuccess: onDone,
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => {
    if (k === "company_id" || k === "role") setSupervisedDeptIds([]);
    setF({ ...f, [k]: e.target.value });
  };
  const submit = (e: FormEvent) => { e.preventDefault(); m.mutate(); };
  return (
    <Card className="mb-5 p-5 border-indigo-200 bg-indigo-50/20 shadow-sm">
      <div className="mb-4">
        <h2 className="text-sm font-semibold text-indigo-950">Add Employee Directly</h2>
        <p className="text-xs text-slate-500">Create an employee account immediately and assign their department, role, and reporting manager.</p>
      </div>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Full name"><Input required value={f.full_name} onChange={set("full_name")} placeholder="e.g. Alex Morgan" /></Field>
        <Field label="Email address"><Input type="email" required value={f.email} onChange={set("email")} placeholder="alex@company.com" /></Field>
        {companies.length > 0 && (
          <Field label="Company">
            <Select value={f.company_id} onChange={set("company_id")}>
              {companies.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.code.toUpperCase()})</option>)}
            </Select>
          </Field>
        )}
        <Field label="Department">
          <Select required={f.role !== "manager" || supervisedDeptIds.length === 0} value={f.department_id} onChange={set("department_id")}>
            <option value="">Select department…</option>
            {availableDepts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
        </Field>
        <Field label="Job title"><Input value={f.job_title} onChange={set("job_title")} placeholder="e.g. Senior Backend Engineer" /></Field>
        <Field label="Role to Assign">
          <Select value={f.role} onChange={set("role")}>
            {allowedRoles.map((r) => <option key={r} value={r}>{r === "owner" ? "Founder" : r.replace("_", " ")}</option>)}
          </Select>
        </Field>
        {!isManager && f.role === "manager" && (
          <div className="sm:col-span-2 lg:col-span-3 rounded-lg border border-indigo-200 bg-white p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-800">Departments Supervised by COO ({supervisedDeptIds.length} of {availableDepts.length} selected)</span>
              {availableDepts.length > 0 && (
                <div className="flex gap-2 text-xs">
                  <button type="button" onClick={() => setSupervisedDeptIds(availableDepts.map((d) => d.id))} className="text-indigo-700 hover:underline">Select all</button>
                  <span className="text-slate-300">|</span>
                  <button type="button" onClick={() => setSupervisedDeptIds([])} className="text-slate-600 hover:underline">Clear</button>
                </div>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {availableDepts.map((d) => {
                const checked = supervisedDeptIds.includes(d.id);
                return (
                  <label
                    key={d.id}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border text-xs font-medium cursor-pointer ${
                      checked ? "bg-indigo-600 text-white border-indigo-600" : "bg-white text-slate-700 border-slate-200"
                    }`}
                  >
                    <input
                      type="checkbox"
                      className="sr-only"
                      checked={checked}
                      onChange={(e) =>
                        setSupervisedDeptIds((prev) =>
                          e.target.checked ? (prev.includes(d.id) ? prev : [...prev, d.id]) : prev.filter((id) => id !== d.id),
                        )
                      }
                    />
                    <span>{d.name}</span>
                  </label>
                );
              })}
            </div>
          </div>
        )}
        <Field label="Reports to (Manager)">
          <Select value={f.reports_to_id} onChange={set("reports_to_id")}>
            <option value="">None (Top Level / Executive)</option>
            {employees.map((e) => <option key={e.id} value={e.id}>{e.full_name}</option>)}
          </Select>
        </Field>
        <Field label="Employee ID / Code (optional)"><Input value={f.employee_code} onChange={set("employee_code")} placeholder="Leave blank for auto-generation" /></Field>
        <Field label="Temporary password (must change at first login)"><PasswordInput required minLength={10} value={f.temp_password} onChange={set("temp_password")} placeholder="At least 10 chars" /></Field>
        <div className="flex items-end gap-2">
          <Button type="submit" disabled={m.isPending} className="bg-indigo-600 hover:bg-indigo-700 text-white">Create Employee</Button>
        </div>
        <div className="sm:col-span-2 lg:col-span-3"><ErrorNote error={m.error} /></div>
      </form>
    </Card>
  );
}
