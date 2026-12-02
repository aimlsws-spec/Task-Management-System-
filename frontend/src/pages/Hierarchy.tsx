import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Building2,
  Check,
  GitFork,
  Layers,
  Mail,
  Network,
  Pencil,
  Plus,
  Search,
  Send,
  Trash2,
  UserPlus,
  X,
} from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorNote,
  Field,
  Input,
  PageHeader,
  Select,
  Spinner,
} from "@/components/ui";
import {
  ChangeManagerModal,
  OrgHierarchyTree,
  initials,
  type EmployeeItem,
  type HierarchyNode,
} from "@/components/OrgHierarchyTree";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Company = {
  id: number;
  name: string;
  code: string;
  logo_url?: string | null;
  is_active: boolean;
};

type DepartmentItem = {
  id: number;
  name: string;
  code: string;
  company_id?: number | null;
  company_ids?: number[];
  is_system?: boolean;
};

export type OrgPosition = {
  id: number;
  company_id: number;
  title: string;
  role_code: string;
  department_id: number | null;
  department_name: string | null;
  parent_position_id: number | null;
  reports_to_employee_id: number | null;
  reports_to_employee: { id: number; full_name: string; job_title: string | null } | null;
  assigned_employee_id: number | null;
  assigned_employee: { id: number; full_name: string; job_title: string | null } | null;
  invite: { id: number; email: string; claimed: boolean } | null;
  sort_order: number;
};

const ROLE_LABELS: Record<string, string> = {
  ceo: "CEO",
  manager: "COO / Executive Manager",
  department_head: "Department Head",
  sub_head: "Department Sub-Head",
  employee: "Employee",
};

const ROLE_TONES: Record<string, "purple" | "indigo" | "blue" | "grey"> = {
  ceo: "purple",
  manager: "indigo",
  department_head: "blue",
  sub_head: "grey",
  employee: "grey",
};

export function Hierarchy() {
  const { me, can } = useAuth();
  const isOwner = Boolean(me?.roles?.includes("owner"));
  const isAdmin = Boolean(me?.roles?.includes("admin"));
  const isCEO = Boolean(me?.roles?.includes("ceo"));
  const isManager = Boolean(me?.roles?.includes("manager") && !isOwner && !isCEO);
  const canManageHierarchy = can("hierarchy.manage");
  const canInvite = can("employee.manage");

  const [activeTab, setActiveTab] = useState<"blueprint" | "tree" | "table">(
    canManageHierarchy ? "blueprint" : "tree",
  );
  const [selectedCompanyId, setSelectedCompanyId] = useState<string>("");
  const [search, setSearch] = useState("");
  const [editingEmployee, setEditingEmployee] = useState<{
    id: number;
    full_name: string;
    current_manager_id: number | null;
  } | null>(null);

  const companiesQuery = useQuery({
    queryKey: ["companies"],
    queryFn: () => api<Company[]>("/companies"),
  });

  const companies = companiesQuery.data || [];

  const effectiveCompanyId = useMemo(() => {
    if (selectedCompanyId) return selectedCompanyId;
    if (companies.length > 0) return String(companies[0].id);
    return "";
  }, [selectedCompanyId, companies]);

  const cidNum = effectiveCompanyId ? Number(effectiveCompanyId) : undefined;

  const employeesQuery = useQuery({
    queryKey: ["employees", "company", cidNum],
    queryFn: () =>
      api<{ items: EmployeeItem[]; total: number }>("/employees", {
        params: { company_id: cidNum, page_size: 200, status: "active" },
      }),
    enabled: !!cidNum || companies.length === 0,
  });

  const treeQuery = useQuery({
    queryKey: ["hierarchy-tree", cidNum],
    queryFn: () =>
      api<HierarchyNode[]>("/hierarchy/tree", {
        params: cidNum ? { company_id: cidNum } : undefined,
      }),
    enabled: !!cidNum || companies.length === 0,
  });

  const positionsQuery = useQuery({
    queryKey: ["hierarchy-positions", cidNum],
    queryFn: () =>
      api<OrgPosition[]>("/hierarchy/positions", {
        params: cidNum ? { company_id: cidNum } : undefined,
      }),
    enabled: !!cidNum,
  });

  const allEmployees = employeesQuery.data?.items || [];
  const rawTree = treeQuery.data || [];
  const positions = positionsQuery.data || [];

  const departmentsQuery = useQuery({
    queryKey: ["departments"],
    queryFn: () => api<DepartmentItem[]>("/departments"),
  });
  const customDepts = (departmentsQuery.data || []).filter(
    (d) =>
      !d.is_system &&
      d.code !== "UNASSIGNED" &&
      d.code !== "MGMT" &&
      (d.company_id === cidNum ||
        (Array.isArray(d.company_ids) && cidNum !== undefined && d.company_ids.includes(cidNum)) ||
        !d.company_id),
  );
  const hasDepartments = customDepts.length > 0;

  const empMap = useMemo(() => {
    const map = new Map<number, EmployeeItem>();
    for (const e of allEmployees) map.set(e.id, e);
    return map;
  }, [allEmployees]);

  const currentCompany = companies.find((c) => String(c.id) === effectiveCompanyId);

  const allowedRoleOptions = useMemo(() => {
    if (isOwner || isAdmin) {
      return [
        { value: "ceo", label: "CEO" },
        { value: "manager", label: "COO / Executive Manager" },
        { value: "department_head", label: "Department Head" },
        { value: "sub_head", label: "Department Sub-Head" },
        { value: "employee", label: "Employee" },
      ];
    }
    if (isCEO) {
      return [
        { value: "manager", label: "COO / Executive Manager" },
        { value: "department_head", label: "Department Head" },
        { value: "sub_head", label: "Department Sub-Head" },
        { value: "employee", label: "Employee" },
      ];
    }
    // COO / Manager rank 70: roles below COO
    return [
      { value: "department_head", label: "Department Head" },
      { value: "sub_head", label: "Department Sub-Head" },
      { value: "employee", label: "Employee" },
    ];
  }, [isOwner, isAdmin, isCEO]);

  return (
    <>
      <PageHeader
        title="Organization Hierarchy"
        subtitle={
          isManager
            ? "COO & Management can structure department roles and reporting lines here before inviting people."
            : "Founder, CEO, and COO can set up the organization hierarchy before inviting team members."
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {can("department.manage") && (
              <Link
                to="/departments"
                className="inline-flex items-center gap-2 rounded-lg border border-hairline bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
              >
                <Building2 size={15} /> Departments
              </Link>
            )}
            {canInvite && (
              <Link
                to={cidNum ? `/role-invites?company_id=${cidNum}` : "/role-invites"}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 transition-colors"
              >
                <UserPlus size={15} /> Invite People
              </Link>
            )}
          </div>
        }
      />

      {/* Stepper */}
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-hairline bg-[#fafbfc] p-3.5 text-xs">
        <div className="flex flex-wrap items-center gap-2.5">
          <span className="rounded-md bg-indigo-600 px-2 py-0.5 font-semibold text-white text-[11px] uppercase tracking-wide">
            Pre-Invite Setup
          </span>
          <span className="font-medium text-slate-700">
            Design reporting positions (including COO, Heads, Sub-Heads, and Team) before sending invites — everyone is wired automatically when they join.
          </span>
        </div>
        <div className="flex items-center gap-3 font-medium">
          <Link to="/departments" className="text-slate-600 hover:text-slate-900">
            Departments
          </Link>
          <span className="text-slate-300">→</span>
          <span className="font-semibold text-indigo-700">Hierarchy</span>
          <span className="text-slate-300">→</span>
          <Link to="/role-invites" className="text-slate-600 hover:text-indigo-700">
            Invite Team
          </Link>
        </div>
      </div>

      {/* Company & View Controls */}
      <Card className="mb-5 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            {companies.length > 1 && (
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Company:</span>
                <Select
                  value={effectiveCompanyId}
                  onChange={(e) => setSelectedCompanyId(e.target.value)}
                  className="w-full sm:w-52 font-medium text-slate-800"
                >
                  {companies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code.toUpperCase()})
                    </option>
                  ))}
                </Select>
              </div>
            )}
            {currentCompany && <Badge tone="indigo">{currentCompany.name}</Badge>}
            <span className="text-xs text-slate-500">
              <b>{positions.length}</b> planned role{positions.length === 1 ? "" : "s"} · <b>{allEmployees.length}</b> joined
            </span>
          </div>

          <div className="inline-flex flex-wrap rounded-lg border border-hairline bg-[#fafbfc] p-1">
            <button
              type="button"
              onClick={() => setActiveTab("blueprint")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer ${
                activeTab === "blueprint" ? "bg-white text-indigo-700 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <GitFork size={14} /> Hierarchy Blueprint
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("tree")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer ${
                activeTab === "tree" ? "bg-white text-indigo-700 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Network size={14} /> Live Org Chart
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("table")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer ${
                activeTab === "table" ? "bg-white text-indigo-700 shadow-xs" : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Layers size={14} /> Reporting Directory
            </button>
          </div>
        </div>
      </Card>

      {companiesQuery.isLoading ? (
        <Card className="flex items-center justify-center p-12"><Spinner /></Card>
      ) : !cidNum ? (
        <Card className="p-8 text-center text-sm text-slate-500">
          Create a company first on the <Link to="/companies" className="font-semibold text-indigo-600 underline">Companies</Link> page to start configuring its hierarchy.
        </Card>
      ) : activeTab === "blueprint" ? (
        <OrgBlueprintSection
          companyId={cidNum}
          companyName={currentCompany?.name || "Company"}
          positions={positions}
          loading={positionsQuery.isLoading}
          departments={customDepts}
          hasDepartments={hasDepartments}
          activeEmployees={allEmployees}
          allowedRoles={allowedRoleOptions}
          canManage={canManageHierarchy}
          canInvite={canInvite}
          canManageDepartments={can("department.manage")}
        />
      ) : activeTab === "tree" ? (
        <Card className="p-5">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-brand-ink">Interactive Organization Chart</h2>
            <p className="text-xs text-slate-500">
              Drag any joined employee onto another member to change their active reporting manager.
            </p>
          </div>
          <OrgHierarchyTree companyId={cidNum} canManage={canManageHierarchy} showControls={true} />
        </Card>
      ) : (
        <Card className="overflow-x-auto p-4">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold text-brand-ink">Reporting Lines Directory</h2>
            <div className="relative w-full sm:w-auto">
              <Search size={14} className="absolute left-2.5 top-2.5 text-slate-400" />
              <Input
                placeholder="Search person or title..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="w-full sm:w-56 pl-8 text-xs py-1.5"
              />
            </div>
          </div>

          {employeesQuery.isLoading ? (
            <div className="flex justify-center p-8"><Spinner /></div>
          ) : allEmployees.length === 0 ? (
            <EmptyState
              icon={<GitFork size={24} className="text-slate-400" />}
              title="No employees have joined yet"
              hint="Use the Hierarchy Blueprint tab to plan positions before sending invitations."
            />
          ) : (
            <table className="w-full text-left text-sm">
              <thead>
                <tr>
                  <th className="p-3">Designation &amp; Role</th>
                  <th className="p-3">Person</th>
                  <th className="p-3">Department</th>
                  <th className="p-3">Reports To</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {allEmployees
                  .filter(
                    (emp) =>
                      !search ||
                      emp.full_name.toLowerCase().includes(search.toLowerCase()) ||
                      emp.employee_code.toLowerCase().includes(search.toLowerCase()) ||
                      (emp.job_title && emp.job_title.toLowerCase().includes(search.toLowerCase())),
                  )
                  .map((emp) => {
                    const manager = emp.reports_to_id ? empMap.get(emp.reports_to_id) : null;
                    const title = emp.job_title?.trim() || "Team Member";
                    return (
                      <tr key={emp.id} className="hover:bg-slate-50/80">
                        <td className="p-3">
                          <div className="font-semibold text-brand-ink">{title}</div>
                          <div className="mt-1 flex flex-wrap gap-1">
                            {emp.roles.map((r) => (
                              <Badge key={r} tone={ROLE_TONES[r] ?? "grey"}>
                                {r === "owner" ? "Founder" : r === "manager" ? "COO / Manager" : r.replace("_", " ")}
                              </Badge>
                            ))}
                          </div>
                        </td>
                        <td className="p-3">
                          <div className="flex items-center gap-2">
                            <span className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-700">
                              {initials(emp.full_name)}
                            </span>
                            <div>
                              <div className="text-xs font-medium text-slate-800">{emp.full_name}</div>
                              <div className="text-[11px] text-slate-400 font-mono">{emp.employee_code}</div>
                            </div>
                          </div>
                        </td>
                        <td className="p-3 text-xs text-slate-600">
                          {rawTree.find((n) => n.id === emp.id)?.department_name || "General"}
                        </td>
                        <td className="p-3 text-xs">
                          {manager ? (
                            <span className="font-medium text-slate-800">
                              {manager.full_name} {manager.job_title ? `(${manager.job_title})` : ""}
                            </span>
                          ) : (
                            <span className="italic text-slate-400">Top level</span>
                          )}
                        </td>
                        <td className="p-3 text-right">
                          {canManageHierarchy && (
                            <Button
                              variant="outline"
                              className="px-2.5 py-1 text-xs"
                              onClick={() =>
                                setEditingEmployee({
                                  id: emp.id,
                                  full_name: emp.full_name,
                                  current_manager_id: emp.reports_to_id,
                                })
                              }
                            >
                              Change Manager
                            </Button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
              </tbody>
            </table>
          )}
        </Card>
      )}

      {editingEmployee && (
        <ChangeManagerModal
          employee={editingEmployee}
          companyEmployees={allEmployees}
          tree={rawTree}
          onClose={() => setEditingEmployee(null)}
          onSaved={() => {
            setEditingEmployee(null);
            employeesQuery.refetch();
            treeQuery.refetch();
          }}
        />
      )}
    </>
  );
}

function OrgBlueprintSection({
  companyId,
  companyName,
  positions,
  loading,
  departments,
  activeEmployees,
  allowedRoles,
  canManage,
  canInvite,
  canManageDepartments,
}: {
  companyId: number;
  companyName: string;
  positions: OrgPosition[];
  loading: boolean;
  departments: DepartmentItem[];
  hasDepartments: boolean;
  activeEmployees: EmployeeItem[];
  allowedRoles: { value: string; label: string }[];
  canManage: boolean;
  canInvite: boolean;
  canManageDepartments: boolean;
}) {
  const qc = useQueryClient();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<OrgPosition | null>(null);
  const [form, setForm] = useState({
    title: "",
    role_code: allowedRoles[0]?.value ?? "department_head",
    department_id: "",
    parent_position_id: "",
    reports_to_employee_id: "",
  });
  const [newDeptName, setNewDeptName] = useState("");
  const [showNewDept, setShowNewDept] = useState(false);
  const [inviteSlotId, setInviteSlotId] = useState<number | null>(null);
  const [inviteEmail, setInviteEmail] = useState("");

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: ["hierarchy-positions"] });
    qc.invalidateQueries({ queryKey: ["role-invites"] });
    qc.invalidateQueries({ queryKey: ["departments"] });
    qc.invalidateQueries({ queryKey: ["employees"] });
    qc.invalidateQueries({ queryKey: ["hierarchy-tree"] });
  };

  const quickDept = useMutation({
    mutationFn: () =>
      api<DepartmentItem>("/departments", {
        body: { name: newDeptName.trim(), company_id: companyId, self_service: true },
      }),
    onSuccess: (dept) => {
      setNewDeptName("");
      setShowNewDept(false);
      setForm((prev) => ({ ...prev, department_id: String(dept.id) }));
      qc.invalidateQueries({ queryKey: ["departments"] });
    },
  });

  const savePos = useMutation({
    mutationFn: () => {
      const payload = {
        company_id: companyId,
        title: form.title.trim(),
        role_code: form.role_code,
        department_id: form.department_id ? Number(form.department_id) : null,
        parent_position_id: form.parent_position_id ? Number(form.parent_position_id) : null,
        reports_to_employee_id: form.reports_to_employee_id ? Number(form.reports_to_employee_id) : null,
      };
      if (editing) {
        return api<OrgPosition>(`/hierarchy/positions/${editing.id}`, { method: "PATCH", body: payload });
      }
      return api<OrgPosition>("/hierarchy/positions", { body: payload });
    },
    onSuccess: () => {
      setFormOpen(false);
      setEditing(null);
      refreshAll();
    },
  });

  const removePos = useMutation({
    mutationFn: (id: number) => api(`/hierarchy/positions/${id}`, { method: "DELETE" }),
    onSuccess: refreshAll,
  });

  const sendSlotInvite = useMutation({
    mutationFn: ({ pos }: { pos: OrgPosition }) =>
      api("/role-invites", {
        body: {
          email: inviteEmail.trim(),
          role_code: pos.role_code,
          company_id: pos.company_id,
          department_id: pos.department_id,
          post_name: pos.title,
          position_id: pos.id,
        },
      }),
    onSuccess: () => {
      setInviteSlotId(null);
      setInviteEmail("");
      refreshAll();
    },
  });

  const openCreate = (opts?: { presetRole?: string; presetTitle?: string; parentPosId?: number | null }) => {
    setEditing(null);
    setForm({
      title: opts?.presetTitle ?? "",
      role_code: opts?.presetRole ?? (allowedRoles[0]?.value ?? "department_head"),
      department_id: "",
      parent_position_id: opts?.parentPosId ? String(opts.parentPosId) : "",
      reports_to_employee_id: "",
    });
    setFormOpen(true);
  };

  const openEdit = (pos: OrgPosition) => {
    setEditing(pos);
    setForm({
      title: pos.title,
      role_code: pos.role_code,
      department_id: pos.department_id ? String(pos.department_id) : "",
      parent_position_id: pos.parent_position_id ? String(pos.parent_position_id) : "",
      reports_to_employee_id: pos.reports_to_employee_id ? String(pos.reports_to_employee_id) : "",
    });
    setFormOpen(true);
  };

  const childrenMap = useMemo(() => {
    const map = new Map<number | null, OrgPosition[]>();
    for (const p of positions) {
      const key = p.parent_position_id ?? null;
      const arr = map.get(key) ?? [];
      arr.push(p);
      map.set(key, arr);
    }
    return map;
  }, [positions]);

  const roots = childrenMap.get(null) ?? [];
  const hasCooPreset = allowedRoles.some((r) => r.value === "manager");

  const renderBranch = (node: OrgPosition, depth: number) => {
    const kids = childrenMap.get(node.id) ?? [];
    const canAddUnder =
      canManage &&
      node.role_code !== "employee";
    const isInvitingThis = inviteSlotId === node.id;

    return (
      <div key={node.id} className={depth > 0 ? "mt-2.5 ml-4 border-l-2 border-slate-200 pl-4 sm:ml-6 sm:pl-5" : "mt-3"}>
        <div className="rounded-xl border border-hairline bg-white p-3.5 shadow-card">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-brand-ink">{node.title}</span>
                <Badge tone={ROLE_TONES[node.role_code] ?? "grey"}>{ROLE_LABELS[node.role_code] ?? node.role_code}</Badge>
                {node.department_name && <Badge tone="grey">{node.department_name}</Badge>}
              </div>

              <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs">
                {node.assigned_employee ? (
                  <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                    <Check size={13} /> Joined: {node.assigned_employee.full_name}
                  </span>
                ) : node.invite ? (
                  <span className="inline-flex items-center gap-1 font-medium text-amber-700">
                    <Mail size={12} /> Invited: {node.invite.email}
                  </span>
                ) : (
                  <span className="text-slate-400">Open seat — ready to invite</span>
                )}

                {node.reports_to_employee && (
                  <span className="text-slate-400">
                    · Reports to {node.reports_to_employee.full_name}
                  </span>
                )}
              </div>
            </div>

            {canManage && (
              <div className="flex flex-wrap items-center gap-1.5">
                {canAddUnder && (
                  <button
                    type="button"
                    onClick={() =>
                      openCreate({
                        parentPosId: node.id,
                        presetRole:
                          node.role_code === "ceo"
                            ? "manager"
                            : node.role_code === "manager"
                            ? "department_head"
                            : node.role_code === "department_head"
                            ? "sub_head"
                            : "employee",
                      })
                    }
                    className="inline-flex min-h-[32px] items-center gap-1 rounded-lg border border-hairline bg-[#fafbfc] px-2.5 py-1 text-xs font-medium text-brand-ink hover:bg-slate-100 cursor-pointer"
                  >
                    <Plus size={12} /> Add report
                  </button>
                )}

                {canInvite && !node.assigned_employee && !node.invite && (
                  <button
                    type="button"
                    onClick={() => {
                      setInviteSlotId(isInvitingThis ? null : node.id);
                      setInviteEmail("");
                    }}
                    className="inline-flex min-h-[32px] items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 cursor-pointer"
                  >
                    <Send size={12} /> Invite
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => openEdit(node)}
                  title="Edit position"
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 cursor-pointer"
                >
                  <Pencil size={13} />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (confirm(`Remove planned position “${node.title}”? Child roles will move up automatically.`)) {
                      removePos.mutate(node.id);
                    }
                  }}
                  title="Delete position"
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 cursor-pointer"
                >
                  <Trash2 size={13} />
                </button>
              </div>
            )}
          </div>

          {isInvitingThis && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                sendSlotInvite.mutate({ pos: node });
              }}
              className="mt-3 flex flex-col gap-2 border-t border-slate-100 pt-3 sm:flex-row sm:items-center"
            >
              <Input
                type="email"
                required
                placeholder={`Email for ${node.title} (e.g. name@company.com)`}
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                className="flex-1"
              />
              <div className="flex items-center gap-2">
                <Button type="submit" disabled={sendSlotInvite.isPending}>
                  <Send size={13} /> {sendSlotInvite.isPending ? "Sending…" : "Send Invite"}
                </Button>
                <Button type="button" variant="ghost" onClick={() => setInviteSlotId(null)}>
                  Cancel
                </Button>
              </div>
              {sendSlotInvite.error ? <ErrorNote error={sendSlotInvite.error} /> : null}
            </form>
          )}
        </div>

        {kids.map((child) => renderBranch(child, depth + 1))}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      <Card className="p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-brand-ink">
              {companyName} Hierarchy Blueprint
            </h2>
            <p className="text-xs text-slate-500">
              Set up positions and reporting lines before sending invites. Anyone invited into a position joins directly into that branch.
            </p>
          </div>
          {canManage && (
            <div className="flex flex-wrap items-center gap-2">
              {hasCooPreset && (
                <Button
                  type="button"
                  variant="outline"
                  className="text-xs"
                  onClick={() => openCreate({ presetRole: "manager", presetTitle: "COO" })}
                >
                  <Plus size={14} /> Add COO
                </Button>
              )}
              <Button type="button" onClick={() => openCreate()} className="text-xs">
                <Plus size={14} /> Add Position
              </Button>
            </div>
          )}
        </div>

        {formOpen && (
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              savePos.mutate();
            }}
            className="mt-4 rounded-xl border border-hairline bg-[#fafbfc] p-4 space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                {editing ? `Edit Position · ${editing.title}` : "New Hierarchy Position"}
              </h3>
              <button
                type="button"
                onClick={() => {
                  setFormOpen(false);
                  setEditing(null);
                }}
                className="text-slate-400 hover:text-slate-700 cursor-pointer"
              >
                <X size={15} />
              </button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Role level">
                <Select
                  value={form.role_code}
                  onChange={(e) => {
                    const rc = e.target.value;
                    setForm((prev) => ({
                      ...prev,
                      role_code: rc,
                      title: !prev.title && rc === "manager" ? "COO" : prev.title,
                    }));
                  }}
                >
                  {allowedRoles.map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.label}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Position / Post title *">
                <Input
                  required
                  minLength={2}
                  placeholder="e.g. COO, Engineering Head, QA Lead"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                />
              </Field>

              <div>
                <div className="mb-1 flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-slate-700">Department (optional)</span>
                  {canManageDepartments && (
                    <button
                      type="button"
                      onClick={() => setShowNewDept((v) => !v)}
                      className="text-[11px] font-semibold text-indigo-600 hover:underline cursor-pointer"
                    >
                      {showNewDept ? "Cancel new dept" : "+ New department"}
                    </button>
                  )}
                </div>
                {showNewDept ? (
                  <div className="flex gap-2">
                    <Input
                      placeholder="Department name (e.g. Sales)"
                      value={newDeptName}
                      onChange={(e) => setNewDeptName(e.target.value)}
                      className="bg-white"
                    />
                    <Button
                      type="button"
                      disabled={quickDept.isPending || newDeptName.trim().length < 2}
                      onClick={() => quickDept.mutate()}
                    >
                      Add
                    </Button>
                  </div>
                ) : (
                  <Select
                    value={form.department_id}
                    onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                  >
                    <option value="">Executive / Company-wide</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                  </Select>
                )}
              </div>

              <Field label="Reports to (Planned Role)">
                <Select
                  value={form.parent_position_id}
                  onChange={(e) => setForm({ ...form, parent_position_id: e.target.value })}
                >
                  <option value="">Top-level (Company Leadership / CEO)</option>
                  {positions
                    .filter((p) => !editing || p.id !== editing.id)
                    .map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title} ({ROLE_LABELS[p.role_code] ?? p.role_code})
                      </option>
                    ))}
                </Select>
              </Field>

              {activeEmployees.length > 0 && !form.parent_position_id && (
                <div className="sm:col-span-2">
                  <Field label="Or reports directly to an already-joined leader (optional)">
                    <Select
                      value={form.reports_to_employee_id}
                      onChange={(e) => setForm({ ...form, reports_to_employee_id: e.target.value })}
                    >
                      <option value="">Auto / None</option>
                      {activeEmployees.map((e) => (
                        <option key={e.id} value={e.id}>
                          {e.full_name} {e.job_title ? `· ${e.job_title}` : ""}
                        </option>
                      ))}
                    </Select>
                  </Field>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              <Button type="submit" disabled={savePos.isPending}>
                {savePos.isPending ? "Saving…" : editing ? "Update position" : "Save position"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                onClick={() => {
                  setFormOpen(false);
                  setEditing(null);
                }}
              >
                Cancel
              </Button>
            </div>
            <ErrorNote error={savePos.error ?? quickDept.error} />
          </form>
        )}

        {loading ? (
          <div className="flex justify-center p-8"><Spinner /></div>
        ) : roots.length === 0 ? (
          <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-[#fafbfc] p-6 text-center">
            <p className="text-sm font-semibold text-brand-ink">No hierarchy positions planned yet</p>
            <p className="mt-1 text-xs text-slate-500">
              Start by adding executive roles like COO, or add Department Heads and team seats before sending invites.
            </p>
            {canManage && (
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {hasCooPreset && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => openCreate({ presetRole: "manager", presetTitle: "COO" })}
                  >
                    <Plus size={14} /> Add COO seat
                  </Button>
                )}
                <Button
                  type="button"
                  onClick={() => openCreate({ presetRole: "department_head", presetTitle: "Department Head" })}
                >
                  <Plus size={14} /> Add Department Head
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className="mt-3">
            {roots.map((root) => renderBranch(root, 0))}
          </div>
        )}
      </Card>
    </div>
  );
}
