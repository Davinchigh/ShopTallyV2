import { type FormEvent, useEffect, useRef, useState } from "react";
import { api, token } from "../api";
import { Logo } from "../ui";
import "../login.css";

/* The shelf behind the door: three slow rows of real stock, so the first thing you see is a shop. */
const ROWS = [
  ["milo", "indomie", "geisha", "blueband", "nido", "kalyppo", "rice"],
  ["cerelac", "heinz", "alvaro", "ideal", "tombrown", "pepsodent", "oil"],
  ["belaqua", "starkist", "cocoa", "digestive", "nivea", "ginny", "bread"],
];
/** Drawn heights, so a tin stands shorter than a bottle, as on a real shelf. */
const HEIGHT: Record<string, number> = {milo: 0.9, heinz: 0.66, starkist: 0.43, geisha: 0.69, ideal: 0.57, cerelac: 0.94, cocoa: 1.01, blueband: 0.52, indomie: 0.54, nido: 0.59, belaqua: 0.95, alvaro: 0.9, nivea: 0.91, kalyppo: 0.8, digestive: 0.77, pepsodent: 0.27, tombrown: 0.73, ginny: 0.72, rice: 0.79, oil: 1.0, bread: 0.75};

const PACKS = ROWS.length * ROWS[0].length * 4;

function Shelf() {
  // The shelves start moving only once every pack has loaded: a pack arriving late would widen the row mid-slide and make it jump.
  const [loaded, setLoaded] = useState(0);
  const seen = () => setLoaded((n) => n + 1);
  useEffect(() => { const late = setTimeout(() => setLoaded(PACKS), 2500); return () => clearTimeout(late); }, []);
  return (
    <div className="shelf" aria-hidden="true" data-ready={loaded >= PACKS || undefined}>
      {ROWS.map((row, r) => (
        <div className="shelf-row" key={r} style={{ ["--d" as string]: `${34 + r * 8}s` }} data-way={r % 2 ? "right" : "left"}>
          <div className="shelf-track">
            {[...row, ...row, ...row, ...row].map((p, i) => <img key={i} src={`/art/${p}.svg`} alt="" draggable={false} onLoad={seen} onError={seen} style={{ ["--h" as string]: HEIGHT[p] }} />)}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [step, setStep] = useState<"email" | "rest">("email");
  const [shop, setShop] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<"" | "demo" | "you">("");
  const emailRef = useRef<HTMLInputElement>(null);

  async function enter(demo: boolean) {
    setBusy(demo ? "demo" : "you");
    setError("");
    try {
      const res = demo
        ? await api.login("demo@shoptally.app", "demo-pass-123")
        : mode === "login" ? await api.login(email, password) : await api.register(shop, email, password);
      token.set(res.access_token);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy("");
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    if (step === "email") setStep("rest");
    else enter(false);
  }

  function switchMode() {
    setMode(mode === "login" ? "register" : "login");
    setStep(email ? "rest" : "email");
    setError("");
  }

  return (
    <div className="door">
      <Shelf />
      <main className="door-card">
        <Logo />
        <h1>Know what you sold, and that every MoMo payment came in.</h1>

        <button className="walk-in" disabled={!!busy} onClick={() => enter(true)}>
          <span>{busy === "demo" ? "Opening the demo shop" : "Walk into the demo shop"}</span>
          <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6" /></svg>
        </button>
        <p className="door-note">Made-up products and sales, so you can try everything. No sign-up.</p>

        <form className="door-form" onSubmit={submit} noValidate={step === "email"}>
          <h2>{mode === "login" ? "Or sign in to your shop" : "Set up your own shop"}</h2>
          {step === "email" ? (
            <div className="one-line">
              <label className="visually-hidden" htmlFor="door-email">Email</label>
              <input id="door-email" ref={emailRef} type="email" placeholder="Your email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" autoCapitalize="none" autoCorrect="off" />
              <button disabled={!email.includes("@")}>Continue</button>
            </div>
          ) : (
            <div className="rest">
              <button type="button" className="who" onClick={() => { setStep("email"); setTimeout(() => emailRef.current?.focus()); }}><span className="mail">{email}</span><span className="swap">Change</span></button>
              {mode === "register" && <label>Shop name<input value={shop} onChange={(e) => setShop(e.target.value)} required minLength={2} autoComplete="organization" autoFocus /></label>}
              <label>Password
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} autoFocus={mode === "login"} autoComplete={mode === "login" ? "current-password" : "new-password"} />
              </label>
              <button className="sign" disabled={!!busy}>{busy === "you" ? "Signing in" : mode === "login" ? "Sign in" : "Create shop"}</button>
            </div>
          )}
          {error && <p className="door-error" role="alert">{error}</p>}
        </form>

        <p className="door-foot">
          <span>{mode === "login" ? "New here?" : "Have an account?"} <button onClick={switchMode}>{mode === "login" ? "Create a shop" : "Sign in"}</button></span>
          <a href="#privacy">Your data</a>
        </p>
      </main>
    </div>
  );
}
