"use client";

import Image from "next/image";
import Link from "next/link";
import { FormEvent, useState } from "react";

import AuthIntro from "@/components/AuthIntro";
import DisplayControls from "@/components/DisplayControls";
import { ApiError, login, register } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useUi } from "@/lib/ui";

const MIN_PASSWORD_LENGTH = 12; // Same as the API

const INPUT_CLASS =
  "h-12 w-full rounded-xl border border-outline bg-well pl-11 text-base text-on-surface outline-none transition-colors focus:border-primary focus:ring-2 focus:ring-primary/15";
const ICON_CLASS =
  "material-symbols-outlined pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[20px] text-on-surface-variant";

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const { t } = useUi();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isPasswordVisible, setIsPasswordVisible] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const isLogin = mode === "login";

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
    <div className="grid min-h-full lg:grid-cols-[54fr_46fr]">
      <AuthIntro />

      <section className="flex flex-col bg-surface-container-lowest p-5 sm:p-8">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 font-headline text-lg font-bold">
            <Image src="/notebooklm.png" alt="" width={28} height={28} className="rounded" priority />
            {t("appTitle")}
          </div>
          <DisplayControls />
        </div>

        <form onSubmit={handleSubmit} className="m-auto flex w-full max-w-sm flex-col gap-5 py-10 animate-rise">
          <div>
            <h1 className="font-headline text-3xl font-extrabold tracking-tight">
              {t(isLogin ? "loginTitle" : "registerTitle")}
            </h1>
            <p className="mt-2 text-on-surface-variant">{t(isLogin ? "loginText" : "registerText")}</p>
          </div>

          <div>
            <label htmlFor="email" className="text-sm font-semibold">
              Email
            </label>
            <div className="relative mt-1.5">
              <span className={ICON_CLASS}>mail</span>
              <input
                id="email"
                type="email"
                name="email"
                autoComplete="email"
                required
                autoFocus
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className={`${INPUT_CLASS} pr-4`}
              />
            </div>
          </div>

          <div>
            <label htmlFor="password" className="text-sm font-semibold">
              {t("password")}
            </label>
            <div className="relative mt-1.5">
              <span className={ICON_CLASS}>lock</span>
              <input
                id="password"
                type={isPasswordVisible ? "text" : "password"}
                name="password"
                autoComplete={isLogin ? "current-password" : "new-password"}
                required
                minLength={isLogin ? undefined : MIN_PASSWORD_LENGTH}
                maxLength={128}
                aria-describedby={isLogin ? undefined : "password-hint"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={`${INPUT_CLASS} pr-12`}
              />
              <button
                type="button"
                onClick={() => setIsPasswordVisible(!isPasswordVisible)}
                className="absolute right-1 top-1 flex h-10 w-10 overflow-hidden items-center justify-center rounded-lg text-on-surface-variant outline-none transition-colors hover:text-primary focus-visible:ring-2 focus-visible:ring-primary"
                aria-label={t(isPasswordVisible ? "hidePassword" : "showPassword")}
              >
                <span className="material-symbols-outlined text-[20px]">
                  {isPasswordVisible ? "visibility_off" : "visibility"}
                </span>
              </button>
            </div>
            {!isLogin && (
              <p id="password-hint" className="mt-2 text-sm text-on-surface-variant">
                {t("passwordHint")}
              </p>
            )}
          </div>

          {error && (
            <p role="alert" className="text-sm font-medium text-error">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="flex h-12 items-center justify-center gap-2.5 rounded-xl bg-primary font-bold text-on-primary outline-none transition-colors hover:bg-primary-dim focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface-container-lowest disabled:opacity-70"
          >
            {isSubmitting && (
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-on-primary/40 border-t-on-primary" />
            )}
            {t(isLogin ? "login" : "register")}
          </button>

          <p className="text-center text-sm text-on-surface-variant">
            {t(isLogin ? "noAccount" : "haveAccount")}{" "}
            <Link href={isLogin ? "/register" : "/login"} className="font-bold text-primary hover:underline">
              {t(isLogin ? "register" : "login")}
            </Link>
          </p>
        </form>
      </section>
    </div>
  );
}
