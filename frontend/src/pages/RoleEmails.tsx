import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Building2, MailCheck, Network, Send } from "lucide-react";
import { useState, useMemo, useEffect, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Badge, Button, Card, EmptyState, ErrorNote, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { OrgPosition } from "@/pages/Hierarchy";

type Invite = {
  id: number;
  email: string;
  role_code: string;
  role_name: string;
  post_name?: string | null;
  company_id?: number | null;
  company_name?: string | null;
  department_id?: number | null;
  department_name?: string | null;
  supervised_department_ids?: number[];
  supervised_departments?: { id: number; name: string; code: string }[];
  position_id?: number | null;
  position_title?: string | null;
  reports_to_employee_id?: number | null;
  reports_to_name?: string | null;
  claimed: boolean;
  claimed_at: string | null;
  created_at: string;
};

type Company = { id: number; name: string; code: string };
type Department = { id: number; name: string; code: string; company_id?: number | null; is_system?: boolean };

// Admin accounts are never created here; executive & department roles are invited here.
const ALL_ROLES = [
  { value: "employee", label: "Employee" },
  { value: "sub_head", label: "Department SubHead" },
  { value: "department_head", label: "Department Head" },
  { value: "manager", label: "Manager / Executive (e.g. COO)" },
  { value: "ceo", label: "CEO" },
  { value: "owner", label: "Founder" },
];

/** Employee & Role Invitations: register the email of each Founder, CEO, Manager or Employee.
 *  When that person signs up with this email, they receive their role, company and department automatically. */
export function RoleEmails() {
  const { me, can } = useAuth();
  const [params] = useSearchParams();
  const isOwner = me?.roles?.includes("owner");
  const isAdmin = me?.roles?.includes("admin");
  const isCeo = me?.roles?.includes("ceo") && !isOwner && !isAdmin;
  const isManager = me?.roles?.includes("manager") && !isOwner && !isAdmin && !isCeo;
  const supervisedIds = me?.employee?.supervised_department_ids ?? [];

  const allowedRoles = useMemo(() => {
    if (isManager) {
      return ALL_ROLES.filter((r) => ["employee", "sub_head", "department_head"].includes(r.value));
    }
    if (isCeo) {
      return ALL_ROLES.filter((r) => ["employee", "sub_head", "department_head", "manager"].includes(r.value));
    }
    return ALL_ROLES;
  }, [isCeo, isManager]);

  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("employee");
  const [postName, setPostName] = useState("");
  const [positionId, setPositionId] = useState<string>("");
  const [reportsToId, setReportsToId] = useState<string>("");
  const [companyId, setCompanyId] = useState<string>("");
  const [departmentId, setDepartmentId] = useState<string>("");
  const [supervisedDeptIds, setSupervisedDeptIds] = useState<number[]>([]);

  const companiesQuery = useQuery({
    queryKey: ["companies"],
    queryFn: () => api<Company[]>("/companies"),
  });
  const companies = companiesQuery.data || [];

  const departmentsQuery = useQuery({
    queryKey: ["departments"],
    queryFn: () => api<Department[]>("/departments"),
  });
  const allDepartments = departmentsQuery.data || [];

  useEffect(() => {
    const qCid = params.get("company_id");
    if (qCid) {
      setCompanyId(qCid);
    } else if (companies.length > 0 && !companyId) {
      setCompanyId(String(companies[0].id));
    }
  }, [companies, companyId, params]);

  const activeCompanyId = Number(companyId) || (companies.length > 0 ? companies[0].id : 1);
  const activeCompany = companies.find((c) => c.id === activeCompanyId);

  const positionsQuery = useQuery({
    queryKey: ["hierarchy-positions", activeCompanyId],
    queryFn: () => api<OrgPosition[]>("/hierarchy/positions", { params: { company_id: activeCompanyId } }),
    enabled: Boolean(activeCompanyId) && can("hierarchy.manage"),
  });
  const openPositions = useMemo(
    () =>
      (positionsQuery.data || []).filter(
        (p) =>
          !p.assigned_employee_id &&
          !p.invite &&
          allowedRoles.some((r) => r.value === p.role_code) &&
          (!isManager || supervisedIds.length === 0 || (p.department_id != null && supervisedIds.includes(p.department_id))),
      ),
    [positionsQuery.data, allowedRoles, isManager, supervisedIds],
  );

  const activeManagersQuery = useQuery({
    queryKey: ["employees", "invite-managers", activeCompanyId],
    queryFn: () =>
      api<{ items: { id: number; full_name: string; job_title: string | null }[] }>("/employees", {
        params: { company_id: activeCompanyId, page_size: 200, status: "active" },
      }),
    enabled: Boolean(activeCompanyId),
  });

  // Filter strictly to non-system, active departments belonging to the active company
  // (and supervised departments when the caller is a department-scoped COO).
  const companyDepartments = useMemo(() => {
    return allDepartments.filter((d) => {
      if (d.code === "UNASSIGNED" || d.code === "MGMT" || d.is_system) return false;
      if (isManager && supervisedIds.length > 0 && !supervisedIds.includes(d.id)) return false;
      if (d.company_id === activeCompanyId) return true;
      const cids = (d as any).company_ids;
      if (Array.isArray(cids) && cids.includes(activeCompanyId)) return true;
      return false;
    });
  }, [allDepartments, activeCompanyId, isManager, supervisedIds]);

  const isExecutiveRole = ["owner", "ceo", "manager"].includes(role);
  const isDeptRequired = ["employee", "sub_head", "department_head"].includes(role);
  const isManagerScopeRequired = role === "manager" && !positionId && companyDepartments.length > 0;
  const showCompanyPicker = !isCeo && !isManager ? companies.length > 0 : companies.length > 1;

  useEffect(() => {
    if (isDeptRequired && companyDepartments.length > 0) {
      const exists = companyDepartments.some((d) => String(d.id) === departmentId);
      if (!departmentId || !exists) {
        setDepartmentId(String(companyDepartments[0].id));
      }
    } else if (!isDeptRequired && !departmentId) {
      setDepartmentId("");
    }
  }, [companyDepartments, departmentId, isDeptRequired]);

  const handleCompanyChange = (newCid: string) => {
    setCompanyId(newCid);
    setPositionId("");
    setReportsToId("");
    setSupervisedDeptIds([]);
    const cidNum = Number(newCid);
    const depts = allDepartments.filter((d) => {
      if (d.code === "UNASSIGNED" || d.code === "MGMT" || d.is_system) return false;
      if (isManager && supervisedIds.length > 0 && !supervisedIds.includes(d.id)) return false;
      if (d.company_id === cidNum) return true;
      const cids = (d as any).company_ids;
      return Array.isArray(cids) && cids.includes(cidNum);
    });
    setDepartmentId(depts.length > 0 ? String(depts[0].id) : "");
  };

  const handleRoleChange = (newRole: string) => {
    setRole(newRole);
    setSupervisedDeptIds([]);
    if (["employee", "sub_head", "department_head"].includes(newRole)) {
      if (companyDepartments.length > 0) {
        setDepartmentId(String(companyDepartments[0].id));
      } else {
        setDepartmentId("");
      }
    } else {
      setDepartmentId("");
    }
  };

  const list = useQuery({ queryKey: ["role-invites"], queryFn: () => api<Invite[]>("/role-invites") });
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["role-invites"] });
    qc.invalidateQueries({ queryKey: ["employees"] });
    qc.invalidateQueries({ queryKey: ["hierarchy-positions"] });
  };

  const handleSelectPosition = (pid: string) => {
    setPositionId(pid);
    if (!pid) return;
    const pos = openPositions.find((p) => String(p.id) === pid);
    if (!pos) return;
    setRole(pos.role_code);
    setPostName(pos.title);
    setDepartmentId(pos.department_id ? String(pos.department_id) : "");
    setReportsToId(pos.reports_to_employee_id ? String(pos.reports_to_employee_id) : "");
  };

  const add = useMutation({
    mutationFn: () =>
      api("/role-invites", {
        body: {
          email,
          role_code: role,
          company_id: activeCompanyId,
          department_id: isExecutiveRole ? (departmentId ? Number(departmentId) : undefined) : Number(departmentId),
          supervised_department_ids: role === "manager" ? supervisedDeptIds : undefined,
          post_name: postName.trim() || undefined,
          position_id: positionId ? Number(positionId) : undefined,
          reports_to_employee_id: reportsToId ? Number(reportsToId) : undefined,
        },
      }),
    onSuccess: () => {
      setEmail("");
      setPostName("");
      setPositionId("");
      setReportsToId("");
      setSupervisedDeptIds([]);
      refresh();
    },
  });

  const [resent, setResent] = useState<number | null>(null);
  const resend = useMutation({
    mutationFn: (id: number) => api(`/role-invites/${id}/resend`, { method: "POST" }),
    onSuccess: (_r, id) => {
      setResent(id);
      refresh();
    },
  });

  const revoke = useMutation({
    mutationFn: (id: number) => api(`/role-invites/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
  });

  const canSubmit =
    !add.isPending &&
    (!isManagerScopeRequired || supervisedDeptIds.length > 0) &&
    (Boolean(positionId) || !isDeptRequired || (companyDepartments.length > 0 && !!departmentId));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    add.mutate();
  };

  return (
    <>
      <PageHeader
        title="Employee & Role Invitations"
        subtitle={
          isCeo
            ? "Step 4 of Organization Setup: Invite COO, Department Heads, and Employees with their designated company scope and functional department."
            : isManager
            ? "Step 4 of Organization Setup: COO & Manager invite Department Heads, SubHeads, and Employees according to role and department."
            : "Step 4 of Organization Setup: Founder, CEO, and COO invite Department Heads and Employees according to role and department."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {can("department.manage") && (
              <Link
                to="/departments"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
              >
                <Building2 size={15} /> Departments
              </Link>
            )}
            {can("hierarchy.manage") && (
              <Link
                to="/hierarchy"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
              >
                <Network size={15} /> Hierarchy
              </Link>
            )}
          </div>
        }
      />

      {/* Stepper Flow Banner */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-100 bg-gradient-to-r from-indigo-50/70 to-slate-50 p-4 text-xs">
        <div className="flex items-center gap-2.5">
          <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 font-bold text-white text-[11px] uppercase tracking-wide">
            Step 4
          </span>
          <div>
            <span className="font-semibold text-slate-900">Invite Team Members According to Role & Department</span>
            <span className="ml-2 text-slate-500">
              Department Heads and Employees require an active department created in Step 2.
            </span>
          </div>
        </div>
        {(can("department.manage") || can("hierarchy.manage")) && (
          <div className="flex items-center gap-3 font-medium">
            {can("department.manage") && (
              <Link to="/departments" className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900">
                <ArrowLeft size={13} /> Step 2: Departments
              </Link>
            )}
            {can("department.manage") && can("hierarchy.manage") && <span className="text-slate-300">·</span>}
            {can("hierarchy.manage") && (
              <Link to="/hierarchy" className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900">
                Step 3: Hierarchy
              </Link>
            )}
          </div>
        )}
      </div>

      <Card className="mb-5 p-5">
        {/* Warning Banner if No Departments Exist for Selected Company (when not assigning an open executive blueprint slot) */}
        {!positionId && isDeptRequired && companyDepartments.length === 0 && (
          <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50/90 p-4 text-amber-950">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <span className="text-lg">⚠️</span>
                <div>
                  <h4 className="text-sm font-bold text-amber-950">
                    Departments Must Be Created First
                  </h4>
                  <p className="mt-0.5 text-xs text-amber-900">
                    No departments have been set up yet for <strong>{activeCompany?.name || "this company"}</strong>. Department Heads, SubHeads, and Employees cannot be invited without a department.
                  </p>
                </div>
              </div>
              {can("department.manage") && (
                <Link
                  to={`/departments?add=1&company_id=${activeCompanyId}`}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-amber-700 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-amber-800 transition-colors"
                >
                  <Building2 size={14} /> Create Departments First →
                </Link>
              )}
            </div>
          </div>
        )}

        <form onSubmit={submit} className="grid gap-3 sm:flex sm:flex-wrap sm:items-end">
          <Field label="Email Address">
            <Input
              type="email"
              required
              className="w-full sm:w-64"
              placeholder="name@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </Field>
          {openPositions.length > 0 && (
            <Field label="Hierarchy Seat (Optional)">
              <Select
                value={positionId}
                onChange={(e) => handleSelectPosition(e.target.value)}
                className="w-full sm:w-60 font-medium"
              >
                <option value="">Custom role / no preset seat</option>
                {openPositions.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}{p.department_name ? ` (${p.department_name})` : ""}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Field label="Role to Grant">
            <Select value={role} onChange={(e) => handleRoleChange(e.target.value)} className="w-full sm:w-56 font-medium">
              {allowedRoles.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </Select>
          </Field>

          {role === "manager" && (
            <Field label="Post / Designation (e.g. COO)">
              <Input
                placeholder="e.g. COO, Chief Operating Officer"
                value={postName}
                onChange={(e) => setPostName(e.target.value)}
                className="w-full sm:w-56"
              />
            </Field>
          )}

          {showCompanyPicker && (
            <Field label="Company">
              <Select value={companyId} onChange={(e) => handleCompanyChange(e.target.value)} className="w-full sm:w-52 font-medium">
                {companies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.code.toUpperCase()})
                  </option>
                ))}
              </Select>
            </Field>
          )}

          {isDeptRequired ? (
            <Field label="Department (Required)">
              <Select
                required
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
                className={`w-full sm:w-52 ${companyDepartments.length === 0 ? "border-amber-300 bg-amber-50/50" : ""}`}
                disabled={companyDepartments.length === 0}
              >
                {companyDepartments.length === 0 ? (
                  <option value="" disabled>No departments created yet</option>
                ) : (
                  <>
                    <option value="" disabled>Select department…</option>
                    {companyDepartments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </>
                )}
              </Select>
            </Field>
          ) : role === "manager" ? (
            <div className="w-full rounded-lg border border-indigo-200 bg-indigo-50/40 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div>
                  <span className="text-xs font-semibold text-slate-800">Departments Supervised by COO *</span>
                  <span className="ml-2 text-xs text-slate-500">
                    ({supervisedDeptIds.length} of {companyDepartments.length} selected)
                  </span>
                </div>
                {companyDepartments.length > 0 && (
                  <div className="flex items-center gap-2 text-xs">
                    <button
                      type="button"
                      onClick={() => setSupervisedDeptIds(companyDepartments.map((d) => d.id))}
                      className="text-indigo-700 hover:underline font-medium"
                    >
                      Select all
                    </button>
                    <span className="text-slate-300">|</span>
                    <button
                      type="button"
                      onClick={() => setSupervisedDeptIds([])}
                      className="text-slate-600 hover:underline"
                    >
                      Clear
                    </button>
                  </div>
                )}
              </div>
              {companyDepartments.length === 0 ? (
                <div className="text-xs text-slate-500">No departments created in this company yet.</div>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {companyDepartments.map((d) => {
                    const checked = supervisedDeptIds.includes(d.id);
                    return (
                      <label
                        key={d.id}
                        className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border text-xs font-medium cursor-pointer transition-colors ${
                          checked
                            ? "bg-indigo-600 text-white border-indigo-600"
                            : "bg-white text-slate-700 border-slate-200 hover:border-indigo-300"
                        }`}
                      >
                        <input
                          type="checkbox"
                          className="sr-only"
                          checked={checked}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSupervisedDeptIds((prev) => (prev.includes(d.id) ? prev : [...prev, d.id]));
                            } else {
                              setSupervisedDeptIds((prev) => prev.filter((id) => id !== d.id));
                            }
                          }}
                        />
                        <span>{d.name}</span>
                      </label>
                    );
                  })}
                </div>
              )}
              {isManagerScopeRequired && supervisedDeptIds.length === 0 && (
                <p className="mt-1.5 text-[11px] text-amber-700">
                  Select at least one department. This COO will only access, invite employees to, and receive task loop notifications for the selected departments.
                </p>
              )}
            </div>
          ) : (
            <Field label="Department Scope">
              <div className="h-10 px-3 flex items-center text-xs font-medium text-slate-500 bg-slate-100 rounded-lg border border-slate-200 w-full sm:w-52">
                Executive Leadership
              </div>
            </Field>
          )}

          {!positionId && (activeManagersQuery.data?.items?.length ?? 0) > 0 && (
            <Field label="Reports to (Optional)">
              <Select
                value={reportsToId}
                onChange={(e) => setReportsToId(e.target.value)}
                className="w-full sm:w-52"
              >
                <option value="">Auto by hierarchy</option>
                {activeManagersQuery.data!.items.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name}{m.job_title ? ` (${m.job_title})` : ""}
                  </option>
                ))}
              </Select>
            </Field>
          )}

          <Button
            type="submit"
            disabled={!canSubmit}
            className={`w-full sm:w-auto text-white ${!canSubmit ? "bg-slate-400 cursor-not-allowed" : "bg-indigo-600 hover:bg-indigo-700"}`}
          >
            <Send size={15} />{" "}
            {add.isPending
              ? "Sending..."
              : isDeptRequired && companyDepartments.length === 0
              ? "Create Departments First"
              : "Send Invitation"}
          </Button>
        </form>

        <p className="mt-3 text-xs text-slate-500">
          Founder, CEO, and COO can invite team members. For Department Heads, SubHeads, and Employees, the chosen department is assigned upon sign-up. If the person already has an account, the role and department are granted immediately.
        </p>
        <div className="mt-3">
          <ErrorNote error={add.error ?? revoke.error ?? resend.error} />
        </div>
      </Card>

      <Card className="overflow-x-auto">
        {list.isLoading ? (
          <div className="p-8 flex justify-center"><Spinner /></div>
        ) : !list.data?.length ? (
          <EmptyState
            icon={<MailCheck size={18} />}
            title="No invitations sent yet"
            hint="Register your employees, managers, or executives above so they can sign up with direct role assignments."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/75 text-xs uppercase tracking-wider text-slate-500 font-semibold">
                <th className="p-3">Email</th>
                <th className="p-3">Role & Designation</th>
                <th className="p-3">Company</th>
                <th className="p-3">Department</th>
                <th className="p-3">Status</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {list.data.map((i) => (
                <tr key={i.id} className="hover:bg-slate-50/80 transition-colors">
                  <td className="p-3 font-medium text-slate-900">{i.email}</td>
                  <td className="p-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone={i.role_code === "owner" ? "orange" : i.role_code === "ceo" ? "purple" : i.role_code === "manager" ? "indigo" : "grey"}>
                        {i.role_code === "owner" ? "Founder" : i.role_name}
                      </Badge>
                      {i.post_name && i.post_name !== i.role_name && (
                        <span className="text-xs font-medium text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
                          {i.post_name}
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="p-3 text-xs text-slate-600">
                    {i.company_name || `Company #${i.company_id || 1}`}
                  </td>
                  <td className="p-3 text-xs text-slate-600">
                    {i.role_code === "manager" && i.supervised_departments && i.supervised_departments.length > 0 ? (
                      <div className="flex flex-wrap gap-1">
                        {i.supervised_departments.map((d) => (
                          <span key={d.id} className="inline-flex items-center px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 text-[11px] font-medium border border-indigo-200">
                            {d.name}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <div>{i.department_name || (["owner", "ceo", "manager"].includes(i.role_code) ? "Executive / Leadership" : "—")}</div>
                    )}
                    {(i.position_title || i.reports_to_name) && (
                      <div className="mt-0.5 text-[11px] text-indigo-700">
                        {i.position_title ? `Seat: ${i.position_title}` : ""}
                        {i.position_title && i.reports_to_name ? " · " : ""}
                        {i.reports_to_name ? `Reports to ${i.reports_to_name}` : ""}
                      </div>
                    )}
                  </td>
                  <td className="p-3">
                    {i.claimed ? <Badge tone="green">Signed up</Badge> : <Badge tone="orange">Waiting for sign-up</Badge>}
                  </td>
                  <td className="p-3 text-right">
                    {!i.claimed && (
                      <Button variant="ghost" disabled={resend.isPending} onClick={() => resend.mutate(i.id)}>
                        {resent === i.id ? "Sent again ✓" : "Resend email"}
                      </Button>
                    )}
                    {!i.claimed && (
                      <Button
                        variant="ghost"
                        className="text-red-600 hover:text-red-700"
                        onClick={() => confirm(`Remove ${i.email}? They will sign up as a normal Employee.`) && revoke.mutate(i.id)}
                      >
                        Remove
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}
