import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { Sparkles } from "lucide-react";
import { AuthLayout } from "@/components/AuthLayout";
import { Button, ErrorNote, Field, Input, PasswordInput, Select } from "@/components/ui";
import { OtpStep } from "@/components/OtpStep";
import { useAuth, type OtpChallenge } from "@/lib/auth";
import { api } from "@/lib/api";

type PublicDepartment = { id: number; name: string; code: string };
type PublicCompany = { id: number; name: string; code: string; logo_url: string | null; departments?: PublicDepartment[] };

type InviteInfo = {
  invited: boolean;
  email?: string;
  role_code?: string;
  role_name?: string;
  company_id?: number;
  company_name?: string;
  department_id?: number | null;
  department_name?: string | null;
  is_executive?: boolean;
};

/** New employees create their own account.
 *  - If directly invited by Founder or CEO, their role, company and department are already chosen:
 *    they simply enter their name & password without having to choose company or department.
 *  - If self-registering, they select their company and department to request access for leadership approval.
 */
export function Signup() {
  const { status, signup } = useAuth();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const initialEmail = params.get("email") || "";

  const [otp, setOtp] = useState<OtpChallenge | null>(null);
  const [companies, setCompanies] = useState<PublicCompany[]>([]);
  const [f, setF] = useState({
    full_name: "",
    email: initialEmail,
    password: "",
    company_id: "",
    department_id: "",
  });
  const [invite, setInvite] = useState<InviteInfo | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignore = false;
    api<PublicCompany[]>("/companies/public")
      .then((data) => {
        if (!ignore && data && data.length > 0) {
          setCompanies(data);
          const firstComp = data[0];
          const firstDept = firstComp.departments && firstComp.departments.length > 0 ? String(firstComp.departments[0].id) : "";
          setF((prev) => ({
            ...prev,
            company_id: prev.company_id || String(firstComp.id),
            department_id: prev.department_id || firstDept,
          }));
        }
      })
      .catch((e) => console.error("Failed to load companies for signup:", e));
    return () => {
      ignore = true;
    };
  }, []);

  // Check if the current email has an active invitation
  useEffect(() => {
    const trimmed = f.email.trim().toLowerCase();
    if (!trimmed || !trimmed.includes("@")) {
      setInvite(null);
      return;
    }
    let ignore = false;
    const timer = setTimeout(() => {
      api<InviteInfo>(`/auth/invite-info?email=${encodeURIComponent(trimmed)}`)
        .then((data) => {
          if (!ignore) {
            if (data && data.invited) {
              setInvite(data);
              setF((prev) => ({
                ...prev,
                company_id: String(data.company_id || prev.company_id),
                department_id: data.department_id ? String(data.department_id) : prev.department_id,
              }));
            } else {
              setInvite(null);
            }
          }
        })
        .catch(() => {
          if (!ignore) setInvite(null);
        });
    }, 250);

    return () => {
      ignore = true;
      clearTimeout(timer);
    };
  }, [f.email]);

  const selectedCompany = companies.find((c) => String(c.id) === f.company_id) || companies[0];
  const availableDepts = selectedCompany?.departments || [];

  if (status === "authed") return <Navigate to="/" replace />;

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => {
    const val = e.target.value;
    if (k === "company_id") {
      const comp = companies.find((c) => String(c.id) === val);
      const firstDept = comp?.departments && comp.departments.length > 0 ? String(comp.departments[0].id) : "";
      setF({ ...f, company_id: val, department_id: firstDept });
    } else {
      setF({ ...f, [k]: val });
    }
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const ch = await signup({
        full_name: f.full_name,
        email: f.email,
        password: f.password,
        company_id: f.company_id ? Number(f.company_id) : undefined,
        department_id: f.department_id ? Number(f.department_id) : undefined,
      });
      if (ch) {
        setOtp(ch);
        setBusy(false);
      } else {
        nav("/", { replace: true });
      }
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  const isInvited = Boolean(invite?.invited);

  return (
    <AuthLayout
      title={otp ? "Check your email" : isInvited ? "Activate your account" : "Create your account"}
      subtitle={
        otp
          ? "Enter the code we emailed to confirm it is you."
          : isInvited
          ? "You have been invited by leadership. Enter your name and choose a password to complete sign up."
          : "Select your company and department to request access. Leadership will review and approve your account."
      }
    >
      {otp ? (
        <OtpStep first={otp} onBack={() => setOtp(null)} onDone={() => nav("/", { replace: true })} />
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {isInvited && invite && (
            <div className="rounded-xl border border-indigo-200 bg-gradient-to-r from-indigo-50/90 to-purple-50/90 p-4 space-y-1.5 shadow-sm">
              <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-indigo-700">
                <Sparkles size={14} className="text-indigo-600" />
                Direct Leadership Invitation
              </div>
              <p className="text-sm font-medium text-slate-900">
                Joining <span className="font-bold text-indigo-950">{invite.company_name || "Company"}</span> as{" "}
                <span className="inline-flex items-center rounded-md bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800">
                  {invite.role_name}
                </span>
              </p>
              {invite.is_executive ? (
                <p className="text-xs text-slate-600">
                  Executive leadership post — Company-wide authority (no department selection needed).
                </p>
              ) : invite.department_name ? (
                <p className="text-xs text-slate-600">
                  Assigned Department: <span className="font-semibold text-slate-800">{invite.department_name}</span>
                </p>
              ) : null}
            </div>
          )}

          {!isInvited && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Field label="Company to join">
                <Select
                  required
                  value={f.company_id}
                  onChange={set("company_id")}
                  className="w-full"
                >
                  <option value="" disabled>Select company…</option>
                  {companies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code.toUpperCase()})
                    </option>
                  ))}
                </Select>
              </Field>

              <Field label="Department">
                <Select
                  required
                  value={f.department_id}
                  onChange={set("department_id")}
                  className="w-full"
                  disabled={availableDepts.length === 0}
                >
                  {availableDepts.length === 0 ? (
                    <option value="">No departments available</option>
                  ) : (
                    availableDepts.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))
                  )}
                </Select>
              </Field>
            </div>
          )}

          <Field label="Full name">
            <Input required autoFocus autoComplete="name" value={f.full_name} onChange={set("full_name")} />
          </Field>
          <Field label="Work email">
            <Input
              type="email"
              required
              autoComplete="username"
              value={f.email}
              onChange={set("email")}
              placeholder="you@company.com"
            />
          </Field>
          <Field label="Password (10+ chars, upper, lower, digit)">
            <PasswordInput required minLength={10} autoComplete="new-password" value={f.password} onChange={set("password")} />
          </Field>
          <ErrorNote error={error} />
          <Button type="submit" className="w-full py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white" disabled={busy}>
            {busy
              ? "Submitting join request…"
              : isInvited
              ? "Accept Invitation & Sign Up"
              : "Request to Join Team"}
          </Button>
          <div className="text-center text-sm text-slate-500">
            Already have an account?{" "}
            <Link to="/login" className="font-medium text-indigo-600 hover:underline">
              Sign in
            </Link>
          </div>
        </form>
      )}
    </AuthLayout>
  );
}
