import { AlertTriangle, BarChart3, Clock, ScrollText, Bell, CalendarClock, OctagonAlert, BellRing, Building2, FolderKanban, FolderPlus, Gauge, KeyRound, LayoutDashboard, ListChecks, LogOut, Menu, Network, Pause, PlusCircle, ShieldCheck, Square, UserPlus, Users, X, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { cn } from "@/lib/utils";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import { fmtClock, type ActiveTimer } from "@/components/task-ui";
import { NotificationBell } from "@/components/NotificationBell";

type Item = { to: string; label: string; icon: LucideIcon };

// The org structure (departments, hierarchy, roles) is fixed company setup, not a day-to-day screen:
// it lives in an "Administration" section that only users holding management permissions see.
// Navigation is a UI convenience; the API enforces access on every call.
function useNav() {
  const { me, can } = useAuth();
  const isOwner = Boolean(me?.roles.includes("owner"));
  const isCEO = Boolean(me?.roles.includes("ceo"));
  const isManager = Boolean(me?.roles.includes("manager") && !isOwner && !isCEO);
  const isLeadership = isOwner || isCEO || isManager;
  const main: Item[] = [];

  // Dashboard is ALWAYS on top for Owner, CEO, Manager (COO), and all users
  const panelLabel = isOwner
    ? "Founder"
    : isCEO
    ? "CEO Panel"
    : isManager
    ? (me?.employee?.job_title?.toUpperCase().includes("COO") ? "COO Panel" : "Manager Panel")
    : "Dashboard";

  main.push({
    to: "/",
    label: panelLabel,
    icon: LayoutDashboard,
  });

  if (isLeadership) {
    main.push(
      { to: "/tasks/new", label: "Assign Task", icon: PlusCircle },
      { to: "/projects?new=1", label: "Assign Project", icon: FolderPlus },
    );
  }
  main.push({ to: "/notifications", label: "Notifications", icon: Bell });
  if ((me?.rank ?? 0) > 10 && (me?.reminder_types?.length ?? 0) > 0) {
    main.push({ to: "/reminders", label: "Reminders", icon: CalendarClock });
  }
  // Work screens: everyone who can see tasks; people who assign work also get the workload view.
  if (can("task.view")) {
    main.push({ to: "/tasks", label: me?.permissions["task.view"] === "self" ? "My Tasks" : "Tasks", icon: ListChecks });
  }
  if (can("blocker.view") && me?.permissions["blocker.view"] !== "self") {
    main.push({ to: "/blockers", label: "Blockers", icon: OctagonAlert });
  }
  if (can("delay.review")) {
    main.push({ to: "/delays", label: "Delays & Extensions", icon: AlertTriangle });
  }
  if (can("task.assign")) {
    main.push({ to: "/workload", label: "Team Workload", icon: Gauge });
  }
  if (can("task.view")) {
    main.push({ to: "/projects", label: "Projects", icon: FolderKanban }); // everyone sees the projects they are part of
  }
  if (can("time.view")) {
    main.push({ to: "/time", label: "Daily Hours", icon: Clock });
  }
  if (can("report.view")) {
    main.push({ to: "/reports", label: "Reports", icon: BarChart3 });
  }

  const admin: Item[] = [];
  if (isOwner) {
    admin.push({ to: "/admin", label: "System Control", icon: LayoutDashboard });
  }
  if (isOwner || isCEO) {
    admin.push({ to: "/companies", label: "Companies", icon: Building2 });
  }
  if (can("employee.manage")) {
    admin.push({ to: "/employees", label: "Employees", icon: Users });
  }
  if (can("hierarchy.manage")) admin.push({ to: "/hierarchy", label: "Hierarchy", icon: Network });
  if (can("employee.manage")) admin.push({ to: "/role-emails", label: "Invite Employees", icon: UserPlus });
  if (can("department.manage")) admin.push({ to: "/departments", label: "Departments", icon: Building2 });
  if (can("role.manage")) admin.push({ to: "/roles", label: "Roles & Permissions", icon: ShieldCheck });
  if (can("notification.rules.manage")) admin.push({ to: "/admin/notifications", label: "Notifications & Jobs", icon: BellRing });
  if (can("audit.view")) admin.push({ to: "/audit", label: "Audit log", icon: ScrollText }); // always the last Administration tab
  if (isOwner) admin.push({ to: "/account-settings", label: "Account Settings", icon: KeyRound });

  // Managers / department heads get a read-only list of the people they work with (e.g. to assign tasks).
  const scope = me?.permissions["employee.view"];
  if (!can("employee.manage") && (scope === "team" || scope === "department")) {
    main.push({ to: "/employees", label: scope === "department" ? "My Department" : "My Team", icon: Users });
  }
  return { main, admin };
}

const link = ({ isActive }: { isActive: boolean }) =>
  cn(
    "group relative flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-all duration-150",
    isActive
      ? "bg-indigo-50/90 text-indigo-700 font-semibold shadow-xs before:absolute before:-left-3 before:top-1.5 before:bottom-1.5 before:w-[3px] before:rounded-r-full before:bg-indigo-600"
      : "text-slate-600 hover:bg-slate-100/70 hover:text-slate-900",
  );

function Section({ title, items }: { title?: string; items: Item[] }) {
  if (items.length === 0) return null;
  return (
    <div className="space-y-0.5">
      {title && <div className="px-3 pb-1.5 pt-5 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">{title}</div>}
      {items.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} end={to === "/"} className={link}>
          <Icon size={17} strokeWidth={1.8} aria-hidden className="shrink-0 opacity-80 group-hover:opacity-100 transition-opacity" /> {label}
        </NavLink>
      ))}
    </div>
  );
}

function initials(name?: string | null) {
  const parts = (name ?? "?").split(/[\s@.]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "?") + (parts.length > 1 ? parts[1][0] : "")).toUpperCase();
}

// Copies each column heading onto its cells (data-label) so the phone card layout (index.css) can show it.
function useStackedTables(root: React.RefObject<HTMLElement | null>) {
  useEffect(() => {
    const el = root.current;
    if (!el) return;
    const label = () => {
      el.querySelectorAll("table").forEach((t) => {
        const heads = Array.from(t.querySelectorAll("thead th")).map((h) => h.textContent?.trim() ?? "");
        if (!heads.length) return;
        t.querySelectorAll("tbody tr").forEach((tr) => {
          let i = 0;
          Array.from(tr.children).forEach((c) => {
            const td = c as HTMLElement;
            if (td.tagName === "TD" && !td.hasAttribute("data-label")) td.setAttribute("data-label", heads[i] ?? "");
            i += (td as HTMLTableCellElement).colSpan || 1;
          });
        });
      });
    };
    label();
    const mo = new MutationObserver(label);
    mo.observe(el, { childList: true, subtree: true });
    return () => mo.disconnect();
  }, [root]);
}

export function AppShell() {
  const { me, logout } = useAuth();
  const qc = useQueryClient();
  const isOwner = Boolean(me?.roles.includes("owner"));
  const { main, admin } = useNav();
  // Tab title shows who is signed in, so several roles open at once are easy to tell apart.
  useEffect(() => {
    const who = me?.employee?.full_name ?? me?.user.email;
    document.title = who ? `${who} · SeaWind` : "SeaWind Task Management";
  }, [me]);

  const mainRef = useRef<HTMLElement>(null);
  useStackedTables(mainRef);
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => setMenuOpen(false), [pathname]); // close the phone menu after choosing a page
  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  const showTimerBar = Boolean(me?.employee);
  const activeTimerQ = useQuery({
    queryKey: ["time", "active"],
    queryFn: () => api<ActiveTimer>("/time/active"),
    enabled: showTimerBar,
    refetchInterval: 60_000,
    refetchIntervalInBackground: false,
  });
  const activeTimer = activeTimerQ.data?.active ?? null;
  const [timerTick, setTimerTick] = useState(0);
  useEffect(() => {
    setTimerTick(0);
    if (!activeTimer) return;
    const tId = window.setInterval(() => setTimerTick((n) => n + 1), 1000);
    const hbId = window.setInterval(() => {
      if (document.hidden) return;
      void api("/time/heartbeat", { method: "POST", body: {} }).catch(() => {});
    }, 120_000);
    return () => {
      window.clearInterval(tId);
      window.clearInterval(hbId);
    };
  }, [activeTimer?.time_log_id]);

  const stopTimer = useMutation({
    mutationFn: (action: "pause" | "stop") => {
      if (!activeTimer) throw new Error("No active timer");
      return api(activeTimer.task ? `/tasks/${activeTimer.task.id}/${action}` : `/projects/${activeTimer.project!.id}/${action}`, { body: {} });
    },
    onSuccess: () => {
      for (const k of ["time", "task", "tasks", "project", "projects"]) void qc.invalidateQueries({ queryKey: [k] });
    },
  });

  const sidebar = (
    <>
      <nav className="flex-1 overflow-y-auto px-3 pb-4" aria-label="Main">
        <Section items={main} />
        <Section title="Administration" items={admin} />
      </nav>
      <div className="border-t border-hairline p-3">
        <div className="flex items-center gap-3 rounded-xl border border-slate-200/80 bg-slate-50/60 p-2.5 shadow-xs">
          <div aria-hidden className="relative grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-indigo-600 to-indigo-800 text-xs font-bold text-white shadow-xs">
            {initials(me?.employee?.full_name ?? me?.user.email)}
            {isOwner && (
              <span className="absolute -bottom-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-400 text-[9px] shadow-xs" title="Founder">
                👑
              </span>
            )}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-semibold text-slate-900">
              {isOwner && (!me?.employee?.full_name || me.employee.full_name === "Administrator")
                ? "Founder"
                : me?.employee?.full_name ?? me?.user.email}
            </div>
            <div className="truncate text-[11px] font-medium text-slate-500">
              {isOwner
                ? "Founder"
                : me?.roles.map((r) => (r === "owner" ? "Founder" : r.replace("_", " "))).join(" · ")}
            </div>
          </div>
        </div>
        <button onClick={logout} className="mt-1.5 flex w-full items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900">
          <LogOut size={14} strokeWidth={1.8} aria-hidden /> Sign out
        </button>
      </div>
    </>
  );

  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-hairline bg-white md:flex">
        <div className="px-5 pt-5 pb-3">
          <Link to="/" className="inline-block transition-opacity hover:opacity-90">
            <img src="/seawind-logo.png" alt="SeaWind" className="w-40 h-auto object-contain" />
          </Link>
        </div>
        {sidebar}
      </aside>
      {menuOpen && (
        <div className="fixed inset-0 z-50 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setMenuOpen(false)} />
          <aside className="safe-top safe-bottom absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-white shadow-xl">
            <div className="flex items-center justify-between px-5 pb-3 pt-4">
              <Link to="/" onClick={() => setMenuOpen(false)}>
                <img src="/seawind-logo.png" alt="SeaWind" className="w-36 h-auto object-contain" />
              </Link>
              <button onClick={() => setMenuOpen(false)} aria-label="Close menu" className="grid h-10 w-10 place-items-center rounded-lg text-slate-600 hover:bg-slate-100"><X size={20} /></button>
            </div>
            {sidebar}
          </aside>
        </div>
      )}
      <main ref={mainRef} className="min-w-0 flex-1 overflow-y-auto">
        <div className="safe-top sticky top-0 z-30 bg-white/80 backdrop-blur-md">
          <div className="flex items-center justify-between gap-2 border-b border-hairline bg-white/80 px-3 py-1.5 backdrop-blur-md sm:px-4 md:justify-end md:px-8">
            <button onClick={() => setMenuOpen(true)} aria-label="Open menu" aria-expanded={menuOpen} className="grid h-10 w-10 shrink-0 place-items-center rounded-lg text-slate-700 hover:bg-slate-100 md:hidden"><Menu size={22} /></button>
            <img src="/seawind-logo.png" alt="SeaWind" className={cn("h-7 shrink-0 md:hidden", activeTimer && "hidden sm:block")} />
            {activeTimer && (
              <div className="mr-auto flex min-w-0 items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs text-emerald-900 sm:gap-2 sm:px-3">
                <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-600 animate-pulse" />
                <Link
                  to={activeTimer.task ? `/tasks/${activeTimer.task.id}` : activeTimer.project ? `/projects/${activeTimer.project.id}` : "/time"}
                  className="truncate max-w-[9.5rem] sm:max-w-[14rem] font-semibold hover:underline"
                >
                  {activeTimer.task ? `${activeTimer.task.task_no}` : activeTimer.project?.name} · {fmtClock(activeTimer.elapsed_seconds + timerTick)}
                </Link>
                <button
                  type="button"
                  disabled={stopTimer.isPending}
                  onClick={() => stopTimer.mutate("pause")}
                  title="Pause timer"
                  className="shrink-0 rounded p-0.5 text-emerald-800 hover:bg-emerald-200/70 cursor-pointer"
                >
                  <Pause size={12} />
                </button>
                <button
                  type="button"
                  disabled={stopTimer.isPending}
                  onClick={() => stopTimer.mutate("stop")}
                  title="End timer"
                  className="shrink-0 rounded p-0.5 text-red-700 hover:bg-red-100 cursor-pointer"
                >
                  <Square size={12} />
                </button>
              </div>
            )}
            <div className="shrink-0">
              <NotificationBell />
            </div>
          </div>
        </div>
        <div className="safe-bottom mx-auto max-w-6xl p-3.5 pb-10 sm:p-5 md:p-8 md:pb-16">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
