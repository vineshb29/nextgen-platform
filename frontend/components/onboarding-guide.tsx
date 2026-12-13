"use client";

import { useMemo, useState } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { ArrowRight, CheckCircle2, Compass, Sparkles, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type GuideStep = {
  title: string;
  description: string;
  bullets: string[];
};

const steps: GuideStep[] = [
  {
    title: "Welcome to Company TaxVelocity",
    description: "A short guide to help you move faster and stay review-ready.",
    bullets: [
      "Use Modules to choose the right tax work product",
      "Tax Chat supports exploration and follow-up questions",
      "Knowledge Hub keeps indexed tax sources available for retrieval",
    ],
  },
  {
    title: "Knowledge first",
    description: "Upload documents once and reuse them across tax chat, memo, DOCX, and presentation workflows.",
    bullets: [
      "Knowledge Hub stores source files with tax metadata",
      "Tax Chat retrieves indexed context for exploration",
      "Builder modules can use prior memos, client documents, and regulatory sources",
    ],
  },
  {
    title: "Generate work product",
    description: "Use dedicated builder pages after the relevant facts, assumptions, and sources are in context.",
    bullets: [
      "Generate tax memos from structured intake",
      "Create DOCX and PPTX deliverables through separate modules",
      "Run the quality gate before export",
    ],
  },
  {
    title: "Review before use",
    description: "AI drafts; Company professionals review, decide, and document.",
    bullets: [
      "Check missing facts, assumptions, sources, and uncertainty",
      "Use Reviewer Agent for tax technical quality checks",
      "Treat outputs as reviewable drafts, not final advice",
    ],
  },
];

const pageTips: Array<{
  match: (path: string, tab: string) => boolean;
  title: string;
  tips: string[];
}> = [
  {
    match: (path) => path.startsWith("/dashboard/modules/fixed-prompts"),
    title: "Prompt Library",
    tips: ["Filter by category before searching", "Preview first, then execute in Company Brain"],
  },
  {
    match: (path) => path.startsWith("/dashboard/modules"),
    title: "Modules",
    tips: ["Start with the tool that matches your task", "Use the guide icon for contextual help"],
  },
  {
    match: (path) => path.startsWith("/dashboard"),
    title: "Dashboard",
    tips: ["Use the sidebar to navigate quickly", "Open Company Brain for complex requests"],
  },
];

export default function OnboardingGuide({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const [index, setIndex] = useState(0);
  const pathname = usePathname() ?? "";
  const searchParams = useSearchParams();
  const tab = (searchParams?.get("tab") ?? "").toLowerCase();
  const current = useMemo(() => steps[index], [index]);
  const tip = useMemo(
    () => pageTips.find((entry) => entry.match(pathname, tab)),
    [pathname, tab],
  );

  if (!open) return null;

  const isLast = index === steps.length - 1;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 px-4 py-10 backdrop-blur-sm">
      <Card className="w-full max-w-3xl overflow-hidden border border-slate-200/60 shadow-2xl">
        <CardHeader className="relative space-y-4 bg-gradient-to-r from-slate-950 via-slate-900 to-slate-800 text-white">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-slate-300">
              <Compass className="h-4 w-4 text-emerald-300" />
              TaxVelocity guide
            </div>
            <div className="flex items-center gap-2">
              <Badge variant="secondary" className="bg-white/90 text-slate-900">
                Step {index + 1} of {steps.length}
              </Badge>
              <Button
                variant="ghost"
                size="icon"
                onClick={onClose}
                className="text-slate-200 hover:bg-white/10 hover:text-white"
                aria-label="Close guide"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <CardTitle className="text-3xl text-white">{current.title}</CardTitle>
          <CardDescription className="max-w-2xl text-slate-200">
            {current.description}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-6 p-6 md:grid-cols-[0.9fr,1.1fr]">
          <div className="space-y-4 rounded-2xl border border-slate-200/70 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
              Journey
            </div>
            <div className="space-y-3">
              {steps.map((step, stepIndex) => (
                <div
                  key={step.title}
                  className={`rounded-xl border px-3 py-2 text-sm ${
                    stepIndex === index
                      ? "border-sky-200 bg-white text-slate-900 shadow-sm"
                      : "border-transparent text-slate-500"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{step.title}</span>
                    <span className="text-xs text-slate-400">
                      {stepIndex + 1}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400">{step.description}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-200/70 bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-700">
                <Sparkles className="h-4 w-4 text-sky-600" />
                What this enables
              </div>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                {current.bullets.map((bullet) => (
                  <li key={bullet} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-500" />
                    <span>{bullet}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-2xl border border-slate-200/70 bg-white p-4">
              <div className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
                Quick tips {tip?.title ? `· ${tip.title}` : ""}
              </div>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                {(tip?.tips ?? ["Use the sidebar to navigate modules", "Open the guide any time for help"]).map(
                  (item) => (
                    <li key={item} className="flex items-start gap-2">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 text-sky-500" />
                      <span>{item}</span>
                    </li>
                  ),
                )}
              </ul>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <Button variant="outline" onClick={onClose}>
                Skip for now
              </Button>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  onClick={() => setIndex((prev) => Math.max(0, prev - 1))}
                  disabled={index === 0}
                >
                  Back
                </Button>
                <Button
                  className="bg-sky-600 text-white hover:bg-sky-700"
                  onClick={() => {
                    if (isLast) {
                      onClose();
                      return;
                    }
                    setIndex((prev) => Math.min(steps.length - 1, prev + 1));
                  }}
                >
                  {isLast ? "Finish" : "Next"}
                  <ArrowRight className="ml-2 h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
