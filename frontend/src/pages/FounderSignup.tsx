import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Crown } from "lucide-react";
import { AuthLayout } from "@/components/AuthLayout";
import { Button, ErrorNote, Field, Input, PasswordInput } from "@/components/ui";
import { OtpStep } from "@/components/OtpStep";
import { useAuth, type OtpChallenge } from "@/lib/auth";
import { api } from "@/lib/api";

export function FounderSignup() {
  const { status, login } = useAuth();
  const nav = useNavigate();
  const [otp, setOtp] = useState<OtpChallenge | null>(null);
  const [f, setF] = useState({ full_name: "", email: "", password: "" });
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  if (status === "authed") return <Navigate to="/" replace />;

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ otp_required?: true; challenge?: string; email_hint?: string; expires_in?: number; resend_after?: number; message?: string }>(
        "/auth/founder-signup",
        { body: { full_name: f.full_name, email: f.email, password: f.password } },
      );
      if (res && "otp_required" in res && res.otp_required) {
        setOtp(res as OtpChallenge);
      } else {
        // OTP disabled: auto-login
        const ch = await login(f.email, f.password);
        if (ch) setOtp(ch);
        else nav("/", { replace: true });
      }
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout
      title={otp ? "Check your email" : "Register as Founder"}
      subtitle={
        otp
          ? "Enter the code we emailed to verify your address."
          : "Create your Founder account to set up your organisation."
      }
    >
      {otp ? (
        <OtpStep first={otp} onBack={() => setOtp(null)} onDone={() => nav("/", { replace: true })} />
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
            <Crown size={16} className="shrink-0 text-amber-500" />
            <span>You will be registered as the <strong>Founder</strong> of your organisation.</span>
          </div>
          <Field label="Full name">
            <Input required autoFocus autoComplete="name" value={f.full_name} onChange={set("full_name")} />
          </Field>
          <Field label="Email address">
            <Input type="email" required autoComplete="username" value={f.email} onChange={set("email")} placeholder="you@company.com" />
          </Field>
          <Field label="Password (10+ chars, upper, lower, digit)">
            <PasswordInput required minLength={10} autoComplete="new-password" value={f.password} onChange={set("password")} />
          </Field>
          <ErrorNote error={error} />
          <Button type="submit" className="w-full py-2.5 bg-amber-500 hover:bg-amber-600 text-white" disabled={busy}>
            {busy ? "Creating account…" : "Create Founder Account"}
          </Button>
          <div className="text-center text-sm text-slate-500">
            Already have an account?{" "}
            <Link to="/login" className="font-medium text-indigo-600 hover:underline">Sign in</Link>
          </div>
        </form>
      )}
    </AuthLayout>
  );
}
