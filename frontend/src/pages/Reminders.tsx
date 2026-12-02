import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Calendar,
  CalendarClock,
  CheckCircle2,
  Clock,
  Edit2,
  Gift,
  Pause,
  Play,
  Plus,
  Search,
  Sparkles,
  Tag,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Badge, Button, Card, EmptyState, ErrorNote, Field, Input, PageHeader, Select, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type DepartmentReminder = {
  id: number;
  company_id: number;
  company_name: string | null;
  department_id: number;
  department_name: string | null;
  department_code: string | null;
  department_type: string;
  category: string;
  custom_category: string | null;
  category_label: string;
  title: string;
  description: string | null;
  amount: number | null;
  target_date: string;
  target_time: string;
  recurrence: string;
  advance_notice_days: number[];
  target_employee_id: number | null;
  target_employee_name: string | null;
  last_fired_date: string | null;
  next_due_date: string;
  days_left: number;
  is_active: boolean;
  created_by_user_id: number;
  created_at: string;
};

type HREmployee = {
  id: number;
  full_name: string;
  employee_code: string;
  job_title: string | null;
  department_id: number;
  department_name: string | null;
  company_id: number | null;
  company_name: string | null;
  date_of_birth: string | null;
  joined_on: string | null;
  next_birthday: string | null;
  days_to_birthday: number | null;
  turning_age: number | null;
  next_anniversary: string | null;
  days_to_anniversary: number | null;
  years_completed: number | null;
};

type Department = { id: number; name: string; code: string; company_id?: number };
type Company = { id: number; name: string; code: string };

const CATEGORIES_BY_DEPT: Record<string, { value: string; label: string }[]> = {
  account: [
    { value: "insurance", label: "Insurance Policy Renewal" },
    { value: "tax_compliance", label: "Tax & Compliance Filing (GST / TDS / Audit)" },
    { value: "financial_audit", label: "Financial Audit Deadline" },
    { value: "other", label: "Other (Please specify)" },
  ],
  sales: [
    { value: "client_contract_sla", label: "Client Contract & SLA Renewal" },
    { value: "lead_followup", label: "Stale / Inactive Lead Follow-up" },
    { value: "quota_target", label: "Monthly / Quarterly Quota Target" },
    { value: "client_pitch", label: "High-Value Client Pitch & Demo" },
    { value: "other", label: "Other (Please specify)" },
  ],
  digital_marketing: [
    { value: "ad_budget_recharge", label: "Ad Account Budget Recharge" },
    { value: "campaign_deadline", label: "Campaign Launch & Expiry Deadline" },
    { value: "social_media_schedule", label: "Social Media Publishing Schedule" },
    { value: "seo_audit", label: "Domain SEO Health & Audit Milestone" },
    { value: "other", label: "Other (Please specify)" },
  ],
};

const ADVANCE_DAYS_OPTIONS = [
  { value: 30, label: "30 days before" },
  { value: 15, label: "15 days before" },
  { value: 7, label: "7 days before" },
  { value: 3, label: "3 days before" },
  { value: 2, label: "2 days before (48h)" },
  { value: 1, label: "1 day before" },
  { value: 0, label: "On the due date" },
];

type ReminderDeptType = "account" | "hr" | "sales" | "digital_marketing";

const REMINDER_TABS: { key: ReminderDeptType; icon: string; label: string; activeCls: string }[] = [
  { key: "account", icon: "💰", label: "Accounts (Insurance & Taxes)", activeCls: "border-emerald-600 text-emerald-700 bg-emerald-50/50" },
  { key: "hr", icon: "🎂", label: "HR Celebrations (Birthdays & Anniversaries)", activeCls: "border-pink-600 text-pink-700 bg-pink-50/50" },
  { key: "sales", icon: "💼", label: "Sales (SLA & Leads)", activeCls: "border-blue-600 text-blue-700 bg-blue-50/50" },
  { key: "digital_marketing", icon: "📈", label: "Digital Marketing (Budget & Campaigns)", activeCls: "border-purple-600 text-purple-700 bg-purple-50/50" },
];

export function Reminders() {
  const qc = useQueryClient();
  const { me } = useAuth();

  const allowedTypes = useMemo<ReminderDeptType[]>(() => {
    const types = me?.reminder_types;
    if (types && types.length > 0) return types;
    if (me?.roles?.some((r) => ["owner", "ceo", "admin"].includes(r))) {
      return ["account", "hr", "sales", "digital_marketing"];
    }
    return [];
  }, [me]);

  const visibleTabs = useMemo(
    () => REMINDER_TABS.filter((t) => allowedTypes.includes(t.key)),
    [allowedTypes],
  );

  const [activeTab, setActiveTab] = useState<ReminderDeptType>(() => allowedTypes[0] ?? "account");

  useEffect(() => {
    if (allowedTypes.length > 0 && !allowedTypes.includes(activeTab)) {
      setActiveTab(allowedTypes[0]);
    }
  }, [allowedTypes, activeTab]);

  const [hrSubView, setHrSubView] = useState<"upcoming" | "roster">("upcoming");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "paused">("all");

  // Modals state
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingReminder, setEditingReminder] = useState<DepartmentReminder | null>(null);
  const [hrModalEmployee, setHrModalEmployee] = useState<HREmployee | null>(null);

  // Queries
  const deptsQuery = useQuery({ queryKey: ["departments"], queryFn: () => api<Department[]>("/departments") });
  const companiesQuery = useQuery({ queryKey: ["companies"], queryFn: () => api<Company[]>("/companies") });
  const remindersQuery = useQuery({
    queryKey: ["department-reminders"],
    queryFn: () => api<DepartmentReminder[]>("/department-reminders"),
    enabled: allowedTypes.length > 0,
  });
  const hrEmployeesQuery = useQuery({
    queryKey: ["hr-employees"],
    queryFn: () => api<HREmployee[]>("/department-reminders/hr/employees"),
    enabled: allowedTypes.includes("hr"),
  });

  const allDepts = deptsQuery.data || [];
  const allCompanies = companiesQuery.data || [];
  const allReminders = remindersQuery.data || [];
  const hrEmployees = hrEmployeesQuery.data || [];

  // Identify target department for each tab
  const tabDept = useMemo(() => {
    return allDepts.find((d) => {
      const c = (d.code || "").toUpperCase();
      const n = (d.name || "").toLowerCase();
      if (activeTab === "account") return c.startsWith("ACC") || n.includes("account");
      if (activeTab === "hr") return c === "HR" || n.includes("human resource");
      if (activeTab === "sales") return c.startsWith("SALES") || n.includes("sale");
      if (activeTab === "digital_marketing") return c.startsWith("DM") || n.includes("marketing");
      return false;
    });
  }, [allDepts, activeTab]);

  // Filter reminders for current tab
  const filteredReminders = useMemo(() => {
    return allReminders.filter((r) => {
      if (r.department_type !== activeTab) return false;
      if (statusFilter === "active" && !r.is_active) return false;
      if (statusFilter === "paused" && r.is_active) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        const matchTitle = r.title.toLowerCase().includes(q);
        const matchDesc = r.description?.toLowerCase().includes(q);
        const matchCat = r.category_label.toLowerCase().includes(q);
        return matchTitle || matchDesc || matchCat;
      }
      return true;
    });
  }, [allReminders, activeTab, statusFilter, search]);

  // Statistics
  const stats = useMemo(() => {
    const list = allReminders.filter((r) => r.department_type === activeTab);
    const active = list.filter((r) => r.is_active);
    const dueSoon = active.filter((r) => r.days_left >= 0 && r.days_left <= 7);
    const overdue = active.filter((r) => r.days_left < 0);
    return { total: list.length, active: active.length, dueSoon: dueSoon.length, overdue: overdue.length };
  }, [allReminders, activeTab]);

  // Form State for Reminder Modal
  const [form, setForm] = useState({
    title: "",
    category: "insurance",
    custom_category: "",
    description: "",
    amount: "",
    target_date: "",
    target_time: "09:00",
    recurrence: "yearly",
    advance_notice_days: [7, 1, 0] as number[],
    company_id: "",
  });

  const openCreateModal = () => {
    setEditingReminder(null);
    const defaultCat = activeTab === "account" ? "insurance" : activeTab === "sales" ? "client_contract_sla" : "ad_budget_recharge";
    const defaultRec = activeTab === "account" ? "yearly" : activeTab === "sales" ? "monthly" : "weekly";
    const defaultDays = activeTab === "sales" ? [7] : activeTab === "digital_marketing" ? [3] : [15, 7, 1, 0];

    setForm({
      title: "",
      category: defaultCat,
      custom_category: "",
      description: "",
      amount: "",
      target_date: new Date().toISOString().split("T")[0],
      target_time: "09:00",
      recurrence: defaultRec,
      advance_notice_days: defaultDays,
      company_id: allCompanies.length > 0 ? String(allCompanies[0].id) : "1",
    });
    setIsModalOpen(true);
  };

  const openEditModal = (rem: DepartmentReminder) => {
    setEditingReminder(rem);
    setForm({
      title: rem.title,
      category: rem.category,
      custom_category: rem.custom_category || "",
      description: rem.description || "",
      amount: rem.amount ? String(rem.amount) : "",
      target_date: rem.target_date,
      target_time: rem.target_time || "09:00",
      recurrence: rem.recurrence,
      advance_notice_days: rem.advance_notice_days || [0],
      company_id: String(rem.company_id || "1"),
    });
    setIsModalOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: (body: any) => {
      if (editingReminder) {
        return api(`/department-reminders/${editingReminder.id}`, { method: "PATCH", body });
      }
      return api("/department-reminders", { method: "POST", body });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["department-reminders"] });
      setIsModalOpen(false);
    },
  });

  const toggleMutation = useMutation({
    mutationFn: (id: number) => api(`/department-reminders/${id}/toggle`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["department-reminders"] }),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api(`/department-reminders/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["department-reminders"] }),
  });

  // HR Dates Form State
  const [hrForm, setHrForm] = useState({ date_of_birth: "", joined_on: "" });
  const openHrModal = (emp: HREmployee) => {
    setHrModalEmployee(emp);
    setHrForm({
      date_of_birth: emp.date_of_birth || "",
      joined_on: emp.joined_on || "",
    });
  };

  const saveHrDatesMutation = useMutation({
    mutationFn: (body: any) => api(`/department-reminders/hr/employees/${hrModalEmployee?.id}`, { method: "PUT", body }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["hr-employees"] });
      qc.invalidateQueries({ queryKey: ["department-reminders"] });
      setHrModalEmployee(null);
    },
  });

  const handleReminderSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!tabDept) return;

    saveMutation.mutate({
      department_id: tabDept.id,
      company_id: form.company_id ? Number(form.company_id) : undefined,
      category: form.category,
      custom_category: form.category === "other" ? form.custom_category.trim() : null,
      title: form.title.trim(),
      description: form.description.trim() || null,
      amount: form.amount ? Number(form.amount) : null,
      target_date: form.target_date,
      target_time: form.target_time,
      recurrence: form.recurrence,
      advance_notice_days: form.advance_notice_days,
    });
  };

  const handleHrSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!hrModalEmployee) return;
    saveHrDatesMutation.mutate({
      date_of_birth: hrForm.date_of_birth || null,
      joined_on: hrForm.joined_on || null,
    });
  };

  const toggleAdvanceDay = (day: number) => {
    setForm((prev) => {
      const exists = prev.advance_notice_days.includes(day);
      const updated = exists ? prev.advance_notice_days.filter((d) => d !== day) : [...prev.advance_notice_days, day];
      return { ...prev, advance_notice_days: updated };
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Department Recurring Reminders"
        subtitle="Track policy renewals, tax deadlines, team celebrations, client SLAs, and ad budget milestones."
        actions={
          activeTab !== "hr" && (
            <Button onClick={openCreateModal} className="bg-indigo-600 hover:bg-indigo-700 text-white gap-2 shadow-sm">
              <Plus size={16} /> New Reminder
            </Button>
          )
        }
      />

      {/* Department Tabs (scoped to the user's department, or all for CEO & Founder) */}
      <div className="flex border-b border-slate-200 gap-2 overflow-x-auto">
        {visibleTabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key)}
            className={`flex items-center gap-2 px-4 py-2.5 text-sm font-semibold border-b-2 transition-all cursor-pointer ${
              activeTab === t.key
                ? t.activeCls
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            <span>{t.icon}</span> {t.label}
          </button>
        ))}
      </div>

      {/* Summary KPI Cards (for non-HR tabs) */}
      {activeTab !== "hr" && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <Card className="p-4 flex items-center gap-3 border-slate-200">
            <div className="p-2.5 rounded-xl bg-slate-100 text-slate-700"><CalendarClock size={20} /></div>
            <div>
              <div className="text-xl font-bold text-slate-900">{stats.total}</div>
              <div className="text-xs text-slate-500 font-medium">Total Reminders</div>
            </div>
          </Card>
          <Card className="p-4 flex items-center gap-3 border-emerald-100 bg-emerald-50/20">
            <div className="p-2.5 rounded-xl bg-emerald-100 text-emerald-700"><CheckCircle2 size={20} /></div>
            <div>
              <div className="text-xl font-bold text-emerald-950">{stats.active}</div>
              <div className="text-xs text-emerald-700 font-medium">Active Recurring</div>
            </div>
          </Card>
          <Card className="p-4 flex items-center gap-3 border-amber-100 bg-amber-50/30">
            <div className="p-2.5 rounded-xl bg-amber-100 text-amber-700"><Clock size={20} /></div>
            <div>
              <div className="text-xl font-bold text-amber-950">{stats.dueSoon}</div>
              <div className="text-xs text-amber-700 font-medium">Due in 7 Days</div>
            </div>
          </Card>
          <Card className="p-4 flex items-center gap-3 border-rose-100 bg-rose-50/20">
            <div className="p-2.5 rounded-xl bg-rose-100 text-rose-700"><Bell size={20} /></div>
            <div>
              <div className="text-xl font-bold text-rose-950">{stats.overdue}</div>
              <div className="text-xs text-rose-700 font-medium">Overdue / Needs Action</div>
            </div>
          </Card>
        </div>
      )}

      {/* Non-HR Tabs Table View */}
      {activeTab !== "hr" && (
        <Card className="overflow-hidden">
          <div className="p-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-3 bg-slate-50/50">
            <div className="relative w-full sm:w-72">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                placeholder="Search reminders by title, category..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9 bg-white"
              />
            </div>
            <div className="flex w-full items-center gap-2 sm:w-auto">
              <Select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as any)}
                className="w-full sm:w-36 bg-white"
              >
                <option value="all">All Status</option>
                <option value="active">Active Only</option>
                <option value="paused">Paused Only</option>
              </Select>
            </div>
          </div>

          {remindersQuery.isLoading ? (
            <Spinner />
          ) : filteredReminders.length === 0 ? (
            <EmptyState
              icon={<CalendarClock size={24} />}
              title="No reminders found"
              hint="Click '+ New Reminder' above to create recurring insurance, tax, contract, or custom reminders."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/75 text-xs uppercase tracking-wider text-slate-500 font-semibold">
                    <th className="p-3">Title & Purpose</th>
                    <th className="p-3">Category</th>
                    <th className="p-3">Recurrence</th>
                    <th className="p-3">Next Due Date</th>
                    <th className="p-3">Timing Status</th>
                    <th className="p-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredReminders.map((r) => {
                    const days = r.days_left;
                    let dueBadge = <Badge tone="blue">In {days} days</Badge>;
                    if (days < 0) dueBadge = <Badge tone="red">Overdue ({Math.abs(days)}d ago)</Badge>;
                    else if (days === 0) dueBadge = <Badge tone="orange">Due Today!</Badge>;
                    else if (days === 1) dueBadge = <Badge tone="orange">Due Tomorrow</Badge>;
                    else if (days <= 7) dueBadge = <Badge tone="purple">In {days} days</Badge>;

                    return (
                      <tr key={r.id} className={`hover:bg-slate-50/80 transition-colors ${!r.is_active ? "opacity-60 bg-slate-50/30" : ""}`}>
                        <td className="p-3">
                          <div className="font-semibold text-slate-900 flex items-center gap-2">
                            {r.title}
                            {!r.is_active && <span className="text-[10px] uppercase font-bold text-slate-400 bg-slate-200 px-1.5 py-0.5 rounded">Paused</span>}
                          </div>
                          {r.description && <div className="text-xs text-slate-500 line-clamp-1">{r.description}</div>}
                          {r.amount !== null && (
                            <div className="text-xs font-semibold text-emerald-700 mt-0.5 flex items-center gap-1">
                              ₹{r.amount.toLocaleString()}
                            </div>
                          )}
                        </td>
                        <td className="p-3">
                          <span className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 border border-indigo-100">
                            <Tag size={11} /> {r.category_label}
                          </span>
                        </td>
                        <td className="p-3 text-xs text-slate-600 font-medium capitalize">
                          {r.recurrence === "none" ? "One-Time" : r.recurrence}
                        </td>
                        <td className="p-3 text-xs font-medium text-slate-800">
                          {new Date(r.next_due_date).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}
                        </td>
                        <td className="p-3">{dueBadge}</td>
                        <td className="p-3 text-right">
                          <div className="inline-flex items-center gap-1 justify-end">
                            <Button
                              variant="ghost"
                              className="p-1.5 h-8 w-8 text-slate-500 hover:text-slate-800"
                              title={r.is_active ? "Pause reminder" : "Resume reminder"}
                              onClick={() => toggleMutation.mutate(r.id)}
                            >
                              {r.is_active ? <Pause size={14} /> : <Play size={14} className="text-emerald-600" />}
                            </Button>
                            <Button
                              variant="ghost"
                              className="p-1.5 h-8 w-8 text-indigo-600 hover:text-indigo-800"
                              title="Edit reminder"
                              onClick={() => openEditModal(r)}
                            >
                              <Edit2 size={14} />
                            </Button>
                            <Button
                              variant="ghost"
                              className="p-1.5 h-8 w-8 text-rose-500 hover:text-rose-700"
                              title="Delete reminder"
                              onClick={() => confirm(`Delete reminder "${r.title}"?`) && deleteMutation.mutate(r.id)}
                            >
                              <Trash2 size={14} />
                            </Button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* HR Celebrations Tab */}
      {activeTab === "hr" && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div className="inline-flex rounded-xl bg-slate-100 p-1 border border-slate-200">
              <button
                type="button"
                onClick={() => setHrSubView("upcoming")}
                className={`flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                  hrSubView === "upcoming" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <span>🎉</span> Upcoming Celebrations
              </button>
              <button
                type="button"
                onClick={() => setHrSubView("roster")}
                className={`flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                  hrSubView === "roster" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <span>👥</span> Employee Dates Roster ({hrEmployees.length})
              </button>
            </div>
            <div className="text-xs text-slate-500 italic">
              HR strictly manages employee Birthdays and Work Anniversaries. Yearly reminders are auto-synced.
            </div>
          </div>

          {hrSubView === "upcoming" ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Upcoming Birthdays Card */}
              <Card className="p-5 border-pink-100 bg-pink-50/20">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-sm font-bold text-pink-950 flex items-center gap-2">
                    <Gift size={16} className="text-pink-600" /> Upcoming Birthdays
                  </h3>
                  <Badge tone="purple">Yearly Auto-Reminder</Badge>
                </div>
                <div className="space-y-3">
                  {hrEmployees
                    .filter((e) => e.next_birthday && e.days_to_birthday !== null)
                    .sort((a, b) => (a.days_to_birthday ?? 999) - (b.days_to_birthday ?? 999))
                    .slice(0, 5)
                    .map((e) => (
                      <div key={`bday-${e.id}`} className="flex items-center justify-between p-3 rounded-xl bg-white border border-pink-100 shadow-xs">
                        <div>
                          <div className="font-semibold text-slate-900 text-sm">{e.full_name}</div>
                          <div className="text-xs text-slate-500">
                            {e.job_title || "Team Member"} • {new Date(e.next_birthday!).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                            {e.turning_age && ` (Turning ${e.turning_age})`}
                          </div>
                        </div>
                        <Badge tone={e.days_to_birthday === 0 ? "orange" : e.days_to_birthday! <= 7 ? "purple" : "blue"}>
                          {e.days_to_birthday === 0 ? "Today! 🎂" : e.days_to_birthday === 1 ? "Tomorrow" : `In ${e.days_to_birthday} days`}
                        </Badge>
                      </div>
                    ))}
                  {hrEmployees.filter((e) => e.date_of_birth).length === 0 && (
                    <EmptyState title="No birthdays recorded" hint="Switch to the Roster tab to set birthdates for team members." />
                  )}
                </div>
              </Card>

              {/* Upcoming Work Anniversaries Card */}
              <Card className="p-5 border-indigo-100 bg-indigo-50/20">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-sm font-bold text-indigo-950 flex items-center gap-2">
                    <Sparkles size={16} className="text-indigo-600" /> Upcoming Work Anniversaries
                  </h3>
                  <Badge tone="indigo">Milestones</Badge>
                </div>
                <div className="space-y-3">
                  {hrEmployees
                    .filter((e) => e.next_anniversary && e.days_to_anniversary !== null)
                    .sort((a, b) => (a.days_to_anniversary ?? 999) - (b.days_to_anniversary ?? 999))
                    .slice(0, 5)
                    .map((e) => (
                      <div key={`anniv-${e.id}`} className="flex items-center justify-between p-3 rounded-xl bg-white border border-indigo-100 shadow-xs">
                        <div>
                          <div className="font-semibold text-slate-900 text-sm">{e.full_name}</div>
                          <div className="text-xs text-slate-500">
                            {e.job_title || "Team Member"} • {new Date(e.next_anniversary!).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                            {e.years_completed ? ` (Completing ${e.years_completed} Year${e.years_completed > 1 ? "s" : ""})` : ""}
                          </div>
                        </div>
                        <Badge tone={e.days_to_anniversary === 0 ? "orange" : e.days_to_anniversary! <= 7 ? "purple" : "blue"}>
                          {e.days_to_anniversary === 0 ? "Today! 🎉" : e.days_to_anniversary === 1 ? "Tomorrow" : `In ${e.days_to_anniversary} days`}
                        </Badge>
                      </div>
                    ))}
                  {hrEmployees.filter((e) => e.joined_on).length === 0 && (
                    <EmptyState title="No anniversary dates recorded" hint="Switch to the Roster tab to set joined dates for employees." />
                  )}
                </div>
              </Card>
            </div>
          ) : (
            /* Employee Roster Tab */
            <Card className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/75 text-xs uppercase tracking-wider text-slate-500 font-semibold">
                      <th className="p-3">Employee</th>
                      <th className="p-3">Department</th>
                      <th className="p-3">Date of Birth</th>
                      <th className="p-3">Next Birthday</th>
                      <th className="p-3">Joining Date</th>
                      <th className="p-3">Next Anniversary</th>
                      <th className="p-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {hrEmployees.map((e) => (
                      <tr key={e.id} className="hover:bg-slate-50/80 transition-colors">
                        <td className="p-3">
                          <div className="font-semibold text-slate-900">{e.full_name}</div>
                          <div className="text-xs text-slate-500">{e.employee_code} • {e.job_title || "Staff"}</div>
                        </td>
                        <td className="p-3 text-xs text-slate-600">{e.department_name || "—"}</td>
                        <td className="p-3 text-xs text-slate-700">
                          {e.date_of_birth ? new Date(e.date_of_birth).toLocaleDateString() : <span className="text-slate-400 italic">Not set</span>}
                        </td>
                        <td className="p-3 text-xs">
                          {e.next_birthday ? (
                            <span className="font-medium text-pink-700">
                              {new Date(e.next_birthday).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                              {e.days_to_birthday !== null && ` (${e.days_to_birthday}d)`}
                            </span>
                          ) : "—"}
                        </td>
                        <td className="p-3 text-xs text-slate-700">
                          {e.joined_on ? new Date(e.joined_on).toLocaleDateString() : <span className="text-slate-400 italic">Not set</span>}
                        </td>
                        <td className="p-3 text-xs">
                          {e.next_anniversary ? (
                            <span className="font-medium text-indigo-700">
                              {new Date(e.next_anniversary).toLocaleDateString(undefined, { month: "short", day: "numeric" })}
                              {e.days_to_anniversary !== null && ` (${e.days_to_anniversary}d)`}
                            </span>
                          ) : "—"}
                        </td>
                        <td className="p-3 text-right">
                          <Button
                            variant="outline"
                            className="text-xs py-1 px-2.5 gap-1.5"
                            onClick={() => openHrModal(e)}
                          >
                            <Calendar size={13} /> Set Dates
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Reminder Create/Edit Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <Card className="w-full max-w-lg p-6 bg-white shadow-2xl space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h2 className="text-base font-bold text-slate-900">
                {editingReminder ? "Edit Reminder" : `New ${activeTab.replace("_", " ").toUpperCase()} Reminder`}
              </h2>
              <button
                type="button"
                onClick={() => setIsModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleReminderSubmit} className="space-y-4">
              <Field label="Reminder Category">
                <Select
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                  required
                >
                  {(CATEGORIES_BY_DEPT[activeTab] || []).map((cat) => (
                    <option key={cat.value} value={cat.value}>{cat.label}</option>
                  ))}
                </Select>
              </Field>

              {/* Mandatory specify field when Category is 'other' */}
              {form.category === "other" && (
                <Field label="Specify Category *">
                  <Input
                    required
                    placeholder="e.g. Office Rent, Domain Renewal, Govt License..."
                    value={form.custom_category}
                    onChange={(e) => setForm({ ...form, custom_category: e.target.value })}
                    autoFocus
                  />
                  <p className="text-[11px] text-slate-500 mt-0.5">Please name the custom category so teammates understand the alert.</p>
                </Field>
              )}

              <Field label="Reminder Title *">
                <Input
                  required
                  placeholder="e.g. Star Health Cyber Policy Renewal"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                />
              </Field>

              <Field label="Description / Policy & Reference Details">
                <textarea
                  className="block w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm shadow-card transition-[border-color,box-shadow] placeholder:text-slate-400 hover:border-slate-300 focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-100"
                  rows={2}
                  placeholder="Policy numbers, payment portal link, broker contacts, or instructions..."
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                />
              </Field>

              <div className="grid grid-cols-2 gap-3">
                <Field label="Amount (₹ optional)">
                  <Input
                    type="number"
                    step="0.01"
                    placeholder="e.g. 150000"
                    value={form.amount}
                    onChange={(e) => setForm({ ...form, amount: e.target.value })}
                  />
                </Field>
                <Field label="Recurrence Interval">
                  <Select
                    value={form.recurrence}
                    onChange={(e) => setForm({ ...form, recurrence: e.target.value })}
                  >
                    <option value="none">One-Time (No repeat)</option>
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                    <option value="monthly">Monthly</option>
                    <option value="quarterly">Quarterly</option>
                    <option value="yearly">Yearly</option>
                  </Select>
                </Field>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <Field label="Due / Target Date *">
                  <Input
                    type="date"
                    required
                    value={form.target_date}
                    onChange={(e) => setForm({ ...form, target_date: e.target.value })}
                  />
                </Field>
                <Field label="Alert Time">
                  <Input
                    type="time"
                    value={form.target_time}
                    onChange={(e) => setForm({ ...form, target_time: e.target.value })}
                  />
                </Field>
              </div>

              {/* Advance notice checkboxes */}
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-2">Advance Warning Alerts</label>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {ADVANCE_DAYS_OPTIONS.map((opt) => (
                    <label key={opt.value} className="flex items-center gap-2 text-xs text-slate-700 p-2 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={form.advance_notice_days.includes(opt.value)}
                        onChange={() => toggleAdvanceDay(opt.value)}
                        className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span>{opt.label}</span>
                    </label>
                  ))}
                </div>
              </div>

              <ErrorNote error={saveMutation.error} />

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <Button type="button" variant="outline" onClick={() => setIsModalOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={saveMutation.isPending} className="bg-indigo-600 hover:bg-indigo-700 text-white">
                  {saveMutation.isPending ? "Saving..." : editingReminder ? "Update Reminder" : "Create Reminder"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* HR Set Employee Dates Modal */}
      {hrModalEmployee && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <Card className="w-full max-w-md p-6 bg-white shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">Set Dates for {hrModalEmployee.full_name}</h2>
                <p className="text-xs text-slate-500">{hrModalEmployee.job_title || "Staff"} • {hrModalEmployee.department_name}</p>
              </div>
              <button
                type="button"
                onClick={() => setHrModalEmployee(null)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleHrSubmit} className="space-y-4">
              <Field label="Date of Birth">
                <Input
                  type="date"
                  value={hrForm.date_of_birth}
                  onChange={(e) => setHrForm({ ...hrForm, date_of_birth: e.target.value })}
                />
              </Field>

              <Field label="Joining Date (Work Anniversary)">
                <Input
                  type="date"
                  value={hrForm.joined_on}
                  onChange={(e) => setHrForm({ ...hrForm, joined_on: e.target.value })}
                />
              </Field>

              <div className="p-3 rounded-lg bg-pink-50/60 border border-pink-100 text-xs text-pink-900 space-y-1">
                <div className="font-semibold flex items-center gap-1.5"><Sparkles size={13} /> Automatic Yearly Sync</div>
                <p>Saving these dates automatically registers yearly recurring birthday & anniversary notifications for Founder, CEO, and HR.</p>
              </div>

              <ErrorNote error={saveHrDatesMutation.error} />

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <Button type="button" variant="outline" onClick={() => setHrModalEmployee(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={saveHrDatesMutation.isPending} className="bg-pink-600 hover:bg-pink-700 text-white">
                  {saveHrDatesMutation.isPending ? "Syncing..." : "Save & Sync Reminders"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
