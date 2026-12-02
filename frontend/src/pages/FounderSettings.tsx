import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { KeyRound, Mail } from "lucide-react";
import { Button, ErrorNote, Field, Input, PasswordInput } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";

function Section({ icon: Icon, title, children }: { icon: React.ElementType; title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
      <div className="flex items-center gap-2 text-slate-800 font-semibold">
        <Icon size={18} className="text-indigo-600" />
        {title}
      </div>
      {children}
    </div>
  );
}

export function FounderSettings() {
  const { me, logout } = useAuth();
  const nav = useNavigate();

  // Email change
  const [newEmail, setNewEmail] = useState("");
  const [emailError, setEmailError] = useState<unknown>(null);
  const [emailBusy, setEmailBusy] = useState(false);
  const [emailDone, setEmailDone] = useState(false);

  // Password change
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwError, setPwError] = useState<unknown>(null);
  const [pwBusy, setPwBusy] = useState(false);
  const [pwDone, setPwDone] = useState(false);

  async function submitEmail(e: FormEvent) {
    e.preventDefault();
    setEmailBusy(true);
    setEmailError(null);
    try {
      await api("/auth/me/email", { method: "PATCH", body: { new_email: newEmail } });
      setEmailDone(true);
      // Sessions revoked server-side; log out and redirect to login
      setTimeout(async () => {
        await logout();
        nav("/login", { replace: true });
      }, 2000);
    } catch (err) {
      setEmailError(err);
    } finally {
      setEmailBusy(false);
    }
  }

  async function submitPassword(e: FormEvent) {
    e.preventDefault();
    if (pw.next !== pw.confirm) {
      setPwError(new Error("New passwords do not match"));
      return;
    }
    setPwBusy(true);
    setPwError(null);
    try {
      await api("/auth/change-password", { method: "POST", body: { current_password: pw.current, new_password: pw.next } });
      setPwDone(true);
      setPw({ current: "", next: "", confirm: "" });
    } catch (err) {
      setPwError(err);
    } finally {
      setPwBusy(false);
    }
  }

  return (
    <div className="space-y-6 max-w-lg">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Account Settings</h1>
        <p className="text-sm text-slate-500 mt-1">Manage your Founder login credentials.</p>
      </div>

      {/* Current info */}
      <div className="rounded-xl border border-slate-100 bg-slate-50 px-4 py-3 text-sm text-slate-700">
        Signed in as <span className="font-semibold text-slate-900">{me?.user.email}</span>
      </div>

      {/* Change email */}
      <Section icon={Mail} title="Change Email">
        {emailDone ? (
          <p className="text-sm text-green-700 font-medium">Email updated. Signing you out…</p>
        ) : (
          <form onSubmit={submitEmail} className="space-y-3">
            <Field label="New email address">
              <Input
                type="email"
                required
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                placeholder="new@company.com"
              />
            </Field>
            <ErrorNote error={emailError} />
            <p className="text-xs text-slate-500">You will be signed out and must log in again with the new email.</p>
            <Button type="submit" disabled={emailBusy} className="w-full">
              {emailBusy ? "Updating…" : "Update Email"}
            </Button>
          </form>
        )}
      </Section>

      {/* Change password */}
      <Section icon={KeyRound} title="Change Password">
        {pwDone ? (
          <p className="text-sm text-green-700 font-medium">Password changed successfully.</p>
        ) : (
          <form onSubmit={submitPassword} className="space-y-3">
            <Field label="Current password">
              <PasswordInput required autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
            </Field>
            <Field label="New password (10+ chars, upper, lower, digit)">
              <PasswordInput required minLength={10} autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
            </Field>
            <Field label="Confirm new password">
              <PasswordInput required minLength={10} autoComplete="new-password" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
            </Field>
            <ErrorNote error={pwError} />
            <Button type="submit" disabled={pwBusy} className="w-full">
              {pwBusy ? "Updating…" : "Change Password"}
            </Button>
          </form>
        )}
      </Section>
    </div>
  );
}
