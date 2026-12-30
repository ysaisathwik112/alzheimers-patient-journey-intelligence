import { FormEvent, useEffect, useRef, useState } from "react";

type Api = <T>(path: string, body?: unknown) => Promise<T>;
type Mode = "signin" | "signup" | "forgot";
type Session = { access_token: string; username?: string };
const TITLE = { signin: "Welcome back", signup: "Create your account", forgot: "Reset your password" };

export default function Login({ api, onSignedIn }: { api: Api; onSignedIn: (token: string, name: string) => void }) {
  const [mode, setMode] = useState<Mode>("signin"), [sent, setSent] = useState(false), [email, setEmail] = useState("");
  const [note, setNote] = useState(""), [busy, setBusy] = useState(false), [config, setConfig] = useState<{ google_client_id: string | null; email_delivery: boolean }>();
  const google = useRef<HTMLDivElement>(null);
  const go = (next: Mode) => { setMode(next); setSent(false); setNote(""); };
  useEffect(() => { api<NonNullable<typeof config>>("/auth/config").then(setConfig).catch(() => {}); }, [api]);
  useEffect(() => {
    const id = config?.google_client_id;
    if (!id || mode === "forgot") return;
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.onload = () => {
      const g = (window as any).google.accounts.id;
      g.initialize({ client_id: id, callback: async (r: { credential: string }) => {
        try { const s = await api<Session>("/auth/google", r); onSignedIn(s.access_token, s.username!); } catch (e) { setNote((e as Error).message); }
      } });
      if (google.current) g.renderButton(google.current, { theme: "filled_blue", width: 300 });
    };
    document.body.append(script);
    return () => script.remove();
  }, [config, mode]);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault(); setBusy(true); setNote("");
    const data = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    try {
      if (mode === "signin") onSignedIn((await api<Session>("/auth/token", data)).access_token, data.username);
      else if (!sent) {
        await api("/auth/code", { email }); setSent(true);
        setNote(config?.email_delivery ? "Check your inbox for a 6-digit code." : "Email sending is not set up, so no mail was sent. Your code is in the server window. To send mail, run: python run.py --email");
      } else if (mode === "signup") { const s = await api<Session>("/auth/register", { email, ...data }); onSignedIn(s.access_token, s.username!); }
      else { await api("/auth/reset", { email, ...data }); go("signin"); setNote("Password changed. Sign in with the new one."); }
    } catch (x) { setNote((x as Error).message); }
    setBusy(false);
  };
  return (
    <div className="login">
      <video autoPlay muted loop playsInline poster="/login.jpg" aria-hidden><source src="/login.webm" type="video/webm" /><source src="/login.mp4" type="video/mp4" /></video>
      <div className="login-card">
        <p className="text-center text-4xl" aria-hidden>🧠</p>
        <h1 className="text-center">Alzheimer’s Patient Journey Intelligence</h1>
        <p className="mute mb-4 text-center text-sm">{TITLE[mode]}</p>
        <form onSubmit={submit} className="flex flex-col gap-3">
          {mode === "signin" ? <>
            <input name="username" aria-label="Username" placeholder="Email or username" autoComplete="username" required />
            <input name="password" type="password" aria-label="Password" placeholder="Password" autoComplete="current-password" required />
          </> : <>
            <input aria-label="Email address" placeholder={mode === "forgot" ? "Email address or username" : "Email address"} value={email} onChange={e => { setEmail(e.target.value); setSent(false); }} required />
            {sent && <>
              <input name="code" aria-label="Verification code" placeholder="6-digit code" inputMode="numeric" pattern="\d{6}" required />
              <input name="password" type="password" aria-label="New password" placeholder="New password (12+ characters)" minLength={12} autoComplete="new-password" required />
            </>}
          </>}
          <button className="primary" disabled={busy}>{mode === "signin" ? "Sign in" : !sent ? "Send code" : mode === "signup" ? "Create account" : "Reset password"}</button>
        </form>
        {note && <p role="status" className="mt-2 text-center text-sm">{note}</p>}
        {mode !== "forgot" && config?.google_client_id && <div ref={google} className="mt-3 flex justify-center" />}
        <div className="mt-4 flex justify-between text-sm">
          {mode === "signin" ? <><button className="link" onClick={() => go("forgot")}>Forgot password?</button><button className="link" onClick={() => go("signup")}>Create account</button></>
            : <button className="link" onClick={() => go("signin")}>← Back to sign in</button>}
        </div>
      </div>
    </div>
  );
}
