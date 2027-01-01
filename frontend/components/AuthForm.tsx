"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { ApiError, login, register } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useUi } from "@/lib/ui";

const MIN_PASSWORD_LENGTH = 12; // Same as the API

const INPUT_CLASS =
  "w-full rounded-xl border border-outline-variant/50 bg-surface-container-low dark:!bg-slate-950/40 px-4 py-2.5 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/15 transition-all";

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const { t } = useUi();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const isLogin = mode === "login";
  const title = isLogin ? t("login") : t("register");

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      // AuthGate moves to the home page once the user is set.
      setUser(await (isLogin ? login : register)(email, password));
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      if (status === 401) setError(t("wrongCredentials"));
      else if (status === 409) setError(t("emailTaken"));
      else if (status === 422) setError(t("invalidRegistration"));
      else setError(t("serverUnavailable"));
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-full flex items-center justify-center p-6">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm flex flex-col gap-4 rounded-xxl bg-surface-container-lowest dark:bg-slate-900 border border-outline-variant/20 p-8 animate-rise"
      >
        <h1 className="text-2xl font-extrabold font-headline">{title}</h1>

        <label className="flex flex-col gap-1.5 text-xs font-semibold text-on-surface-variant">
          Email
          <input
            type="email"
            name="email"
            autoComplete="email"
            required
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={INPUT_CLASS}
          />
        </label>

        <label className="flex flex-col gap-1.5 text-xs font-semibold text-on-surface-variant">
          {t("password")}
          <input
            type="password"
            name="password"
            autoComplete={isLogin ? "current-password" : "new-password"}
            required
            minLength={isLogin ? undefined : MIN_PASSWORD_LENGTH}
            maxLength={128}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={INPUT_CLASS}
          />
          {!isLogin && <span className="font-normal">{t("passwordHint")}</span>}
        </label>

        {error && (
          <p role="alert" className="text-sm font-medium text-error">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={isSubmitting}
          className="py-2.5 bg-primary text-on-primary rounded-xl font-bold hover:bg-primary-dim transition-all text-sm disabled:opacity-60"
        >
          {title}
        </button>

        <p className="text-sm text-center text-on-surface-variant">
          {isLogin ? t("noAccount") : t("haveAccount")}{" "}
          <Link href={isLogin ? "/register" : "/login"} className="font-bold text-primary hover:underline">
            {isLogin ? t("register") : t("login")}
          </Link>
        </p>
      </form>
    </div>
  );
}
