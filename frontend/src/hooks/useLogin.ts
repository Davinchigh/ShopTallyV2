/** Sign-in and create-shop form state. */

import { type FormEvent, useRef, useState } from "react";
import { api, token } from "../api";

/** Two-step sign-in: email first, then password (and shop name when creating). */
export function useLogin(onDone: () => void) {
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
        : mode === "login"
          ? await api.login(email, password)
          : await api.register(shop, email, password);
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

  return {
    mode,
    step,
    setStep,
    shop,
    setShop,
    email,
    setEmail,
    password,
    setPassword,
    error,
    busy,
    emailRef,
    enter,
    submit,
    switchMode,
  };
}
