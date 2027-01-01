"use client";

import { useEffect, useRef, useState, WheelEvent } from "react";
import { createPortal } from "react-dom";

import { Source } from "@/lib/api";
import { formatLocation } from "@/lib/documents";
import { useUi } from "@/lib/ui";

const CARD_WIDTH = 380;
const CARD_MAX_HEIGHT = 300;
const MARGIN = 8;
const LINE_HEIGHT = 16; // Some browsers report the mouse wheel in lines
const CLOSE_DELAY_MS = 150; // Enough time to move the mouse from the number to the card

type Position = { left: number; top?: number; bottom?: number };

/** A small number in an answer. Pointing at it shows the passage it refers to. */
export default function Citation({ source }: { source: Source }) {
  const { t } = useUi();
  const [position, setPosition] = useState<Position | null>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const textRef = useRef<HTMLParagraphElement>(null);
  const closeTimer = useRef<number | undefined>(undefined);
  const isOpen = position !== null;

  const open = () => {
    window.clearTimeout(closeTimer.current);
    if (isOpen || !buttonRef.current) return;
    const button = buttonRef.current.getBoundingClientRect();
    const maxLeft = window.innerWidth - CARD_WIDTH - MARGIN;
    const left = Math.max(MARGIN, Math.min(button.left - CARD_WIDTH / 2, maxLeft));
    const fitsAbove = button.top > CARD_MAX_HEIGHT + 2 * MARGIN;
    setPosition(
      fitsAbove
        ? { left, bottom: window.innerHeight - button.top + MARGIN }
        : { left, top: button.bottom + MARGIN },
    );
  };

  const closeSoon = () => {
    window.clearTimeout(closeTimer.current);
    closeTimer.current = window.setTimeout(() => setPosition(null), CLOSE_DELAY_MS);
  };

  /** The card is not inside the chat, so the chat would not move while the mouse is on the card. */
  const scrollChat = (event: WheelEvent) => {
    const text = textRef.current;
    if (!text) return;
    const hasMore =
      event.deltaY > 0
        ? text.scrollTop + text.clientHeight < text.scrollHeight - 1
        : text.scrollTop > 0;
    if (hasMore && text.contains(event.target as Node)) return; // Read the passage first
    const pixels = event.deltaMode === 1 ? event.deltaY * LINE_HEIGHT : event.deltaY;
    buttonRef.current?.closest("[data-chat-scroll]")?.scrollBy({ top: pixels });
  };

  useEffect(() => () => window.clearTimeout(closeTimer.current), []);

  useEffect(() => {
    if (!isOpen) return;
    const close = () => setPosition(null);
    // The card does not move with the chat, but its own text can be scrolled.
    const handleScroll = (event: Event) => {
      if (!cardRef.current?.contains(event.target as Node)) close();
    };
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    };
    window.addEventListener("scroll", handleScroll, true);
    window.addEventListener("resize", close);
    window.addEventListener("keydown", handleKey);
    return () => {
      window.removeEventListener("scroll", handleScroll, true);
      window.removeEventListener("resize", close);
      window.removeEventListener("keydown", handleKey);
    };
  }, [isOpen]);

  return (
    <span onMouseEnter={open} onMouseLeave={closeSoon}>
      <button
        ref={buttonRef}
        type="button"
        onClick={open}
        onFocus={open}
        onBlur={closeSoon}
        aria-label={`${t("citation")} ${source.number}: ${source.filename}`}
        className={`${CITATION_STYLE} cursor-pointer transition-colors hover:bg-slate-200 hover:text-slate-800 dark:hover:bg-slate-600 dark:hover:text-white`}
      >
        {source.number}
      </button>
      {position &&
        // Outside the chat, because the chat would cut it off at its edges.
        createPortal(
          <div
            ref={cardRef}
            role="tooltip"
            onWheel={scrollChat}
            style={{ ...position, width: CARD_WIDTH, maxHeight: CARD_MAX_HEIGHT }}
            className="fixed z-50 flex max-w-[calc(100vw-16px)] flex-col rounded-2xl border border-outline-variant/20 bg-white p-4 text-left shadow-2xl animate-fadeIn dark:border-slate-700 dark:bg-slate-900"
          >
            <p className="break-words text-sm font-semibold text-on-surface dark:text-slate-100">{source.filename}</p>
            <p className="mt-0.5 text-[11px] font-medium text-primary dark:text-indigo-300">
              {formatLocation(source, t)}
            </p>
            <p ref={textRef} className="mt-2 min-h-0 overflow-y-auto whitespace-pre-wrap break-words text-xs leading-relaxed text-on-surface-variant dark:text-slate-300">
              {source.content}
            </p>
          </div>,
          document.body,
        )}
    </span>
  );
}

export const CITATION_STYLE =
  "mx-0.5 inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-slate-100 px-1.5 align-middle text-[10px] font-semibold leading-none text-slate-500 dark:bg-slate-700 dark:text-slate-300";
