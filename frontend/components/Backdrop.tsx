"use client";

import { usePathname } from "next/navigation";

import { PUBLIC_PATHS } from "@/lib/auth";

/** The soft colors behind every page. Only the home page shows them at full strength. */
export default function Backdrop() {
  const pathname = usePathname();
  const strength = pathname === "/" ? "opacity-100" : "opacity-50";
  // On the login page, the form covers the right side.
  const width = PUBLIC_PATHS.includes(pathname) ? "lg:right-[46%]" : "";

  return (
    <div
      aria-hidden="true"
      className={`soft-glow pointer-events-none absolute inset-x-0 top-0 h-[600px] max-h-full transition-opacity duration-500 ${strength} ${width}`}
    />
  );
}
