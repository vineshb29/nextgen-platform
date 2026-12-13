"use client";

import { useEffect, useState } from "react";

const STORAGE_KEY = "ui.locale";

function applyLocale(locale: "en" | "nl") {
  if (typeof document === "undefined") return;
  document.documentElement.lang = locale;
  document.documentElement.dataset.locale = locale;
}

export function LocaleToggle() {
  const [locale, setLocale] = useState<"en" | "nl">("en");

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    const next = stored === "nl" ? "nl" : "en";
    setLocale(next);
    applyLocale(next);
  }, []);

  const toggle = () => {
    const next = locale === "en" ? "nl" : "en";
    setLocale(next);
    window.localStorage.setItem(STORAGE_KEY, next);
    applyLocale(next);
  };

  return (
    <button
      type="button"
      onClick={toggle}
      className="h-8 rounded-md border border-slate-200 bg-white px-2 text-[10px] font-semibold text-slate-700 hover:border-blue-500/60"
      title={locale === "en" ? "Switch to Dutch" : "Switch to English"}
    >
      {locale.toUpperCase()}
    </button>
  );
}
