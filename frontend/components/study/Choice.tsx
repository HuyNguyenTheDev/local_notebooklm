"use client";

import { useId } from "react";

import SlidingPill from "@/components/SlidingPill";
import { FOCUS, SectionTitle } from "@/components/study/DocumentPicker";

type ChoiceProps<T> = {
  /** Shown above the options, or only read aloud if there is no icon. */
  title: string;
  icon?: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
};

/** One of a few options next to each other. */
export default function Choice<T extends string | number>({ title, icon, options, value, onChange }: ChoiceProps<T>) {
  const id = useId();
  return (
    <div role="radiogroup" aria-label={icon ? undefined : title} aria-labelledby={icon ? id : undefined}>
      {icon && (
        <SectionTitle id={id} icon={icon}>
          {title}
        </SectionTitle>
      )}
      <div
        className="relative grid rounded-xl bg-surface-container p-1 dark:bg-well"
        style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}
      >
        <SlidingPill index={options.findIndex((option) => option.value === value)} count={options.length} />
        {options.map((option) => (
          <label
            key={option.value}
            className={`relative flex min-h-10 cursor-pointer items-center justify-center rounded-lg px-1 text-center text-sm transition-colors ${FOCUS} ${
              option.value === value ? "font-bold text-primary" : "font-medium text-on-surface-variant hover:text-on-surface"
            }`}
          >
            <input
              type="radio"
              name={id}
              checked={option.value === value}
              onChange={() => onChange(option.value)}
              className="sr-only"
            />
            {option.label}
          </label>
        ))}
      </div>
    </div>
  );
}
