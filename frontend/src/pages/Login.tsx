/** Sign in, create a shop, or walk into the demo. */

import { Logo } from "../components/ui";
import { Shelf } from "../components/login/Shelf";
import { useLogin } from "../hooks/useLogin";
import "../login.css";

/** The sign-in screen. */
export default function Login({ onDone }: { onDone: () => void }) {
  const login = useLogin(onDone);

  return (
    <div className="door">
      <Shelf />
      <main className="door-card">
        <Logo />
        <h1>Know what you sold, and that every MoMo payment came in.</h1>

        <button className="walk-in" disabled={!!login.busy} onClick={() => login.enter(true)}>
          <span>{login.busy === "demo" ? "Opening the demo shop" : "Walk into the demo shop"}</span>
          <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M5 12h14m-6-6 6 6-6 6" />
          </svg>
        </button>
        <p className="door-note">Made-up products and sales, so you can try everything. No sign-up.</p>

        <form className="door-form" onSubmit={login.submit} noValidate={login.step === "email"}>
          <h2>{login.mode === "login" ? "Or sign in to your shop" : "Set up your own shop"}</h2>
          {login.step === "email" ? (
            <div className="one-line">
              <label className="visually-hidden" htmlFor="door-email">
                Email
              </label>
              <input
                id="door-email"
                ref={login.emailRef}
                type="email"
                placeholder="Your email"
                value={login.email}
                onChange={(e) => login.setEmail(e.target.value)}
                required
                autoComplete="email"
                autoCapitalize="none"
                autoCorrect="off"
              />
              <button disabled={!login.email.includes("@")}>Continue</button>
            </div>
          ) : (
            <div className="rest">
              <button
                type="button"
                className="who"
                onClick={() => {
                  login.setStep("email");
                  setTimeout(() => login.emailRef.current?.focus());
                }}
              >
                <span className="mail">{login.email}</span>
                <span className="swap">Change</span>
              </button>
              {login.mode === "register" && (
                <label>
                  Shop name
                  <input value={login.shop} onChange={(e) => login.setShop(e.target.value)} required minLength={2} autoComplete="organization" autoFocus />
                </label>
              )}
              <label>
                Password
                <input
                  type="password"
                  value={login.password}
                  onChange={(e) => login.setPassword(e.target.value)}
                  required
                  minLength={8}
                  autoFocus={login.mode === "login"}
                  autoComplete={login.mode === "login" ? "current-password" : "new-password"}
                />
              </label>
              <button className="sign" disabled={!!login.busy}>
                {login.busy === "you" ? "Signing in" : login.mode === "login" ? "Sign in" : "Create shop"}
              </button>
            </div>
          )}
          {login.error && (
            <p className="door-error" role="alert">
              {login.error}
            </p>
          )}
        </form>

        <p className="door-foot">
          <span>
            {login.mode === "login" ? "New here?" : "Have an account?"}{" "}
            <button onClick={login.switchMode}>{login.mode === "login" ? "Create a shop" : "Sign in"}</button>
          </span>
          <a href="#privacy">Your data</a>
        </p>
      </main>
    </div>
  );
}
