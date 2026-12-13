import { memo } from "react";
import { Globe, HelpCircle, Search } from "lucide-react";

import type { Message } from "@/lib/company-brain-utils";

type AssistantMessageExtrasProps = {
  message: Message;
};

const AssistantMessageExtrasComponent = ({ message }: AssistantMessageExtrasProps) => (
  <>
    {message.optimized_query &&
    message.optimized_query !== message.content ? (
      <div className="mt-3 rounded-lg bg-purple-50 dark:bg-purple-950/20 p-3 border border-purple-200 dark:border-purple-800">
        <div className="mb-1 flex items-center gap-2">
          <Search className="h-4 w-4 text-purple-600 dark:text-purple-400" />

          <span className="text-sm font-medium text-purple-900 dark:text-purple-100">
            Optimized Research Query
          </span>
        </div>

        <p className="text-sm text-purple-800 dark:text-purple-200 italic">
          "{message.optimized_query}"
        </p>
      </div>
    ) : null}

    {message.clarifying_questions && message.clarifying_questions.length > 0 ? (
      <div className="mt-3 rounded-lg bg-amber-50 dark:bg-amber-950/20 p-3 border border-amber-200 dark:border-amber-800">
        <div className="mb-2 flex items-center gap-2">
          <HelpCircle className="h-4 w-4 text-amber-600 dark:text-amber-400" />

          <span className="text-sm font-medium text-amber-900 dark:text-amber-100">
            To provide better research, please answer:
          </span>
        </div>

        <ol className="list-decimal list-inside space-y-1 text-sm text-amber-800 dark:text-amber-200">
          {message.clarifying_questions.map((question, idx) => (
            <li key={idx}>{question}</li>
          ))}
        </ol>
      </div>
    ) : null}

    {message.research_sources && message.research_sources.length > 0 ? (
      <div className="mt-3 rounded-lg bg-sky-50 dark:bg-sky-950/20 p-3 border border-sky-200 dark:border-sky-800">
        <div className="mb-2 flex items-center gap-2">
          <Globe className="h-4 w-4 text-sky-600 dark:text-sky-400" />

          <span className="text-sm font-medium text-sky-900 dark:text-sky-100">
            Research Sources ({message.research_sources.length})
          </span>
        </div>

        <div className="space-y-2">
          {message.research_sources.slice(0, 10).map((source, idx) => {
            const sourceUrl = source.url || source.source || "";
            const isClickable =
              sourceUrl && (sourceUrl.startsWith("http") || sourceUrl.startsWith("/api"));
            let displayLabel = "View source";

            if (sourceUrl && isClickable) {
              try {
                const url = new URL(sourceUrl);
                if (url.host.includes("wetten.overheid.nl")) {
                  displayLabel = "View on Dutch Law Portal";
                } else if (url.host.includes("eur-lex.europa.eu")) {
                  displayLabel = "View on EUR-Lex";
                } else if (url.host.includes("bgbl.de")) {
                  displayLabel = "View on German Law Portal";
                } else {
                  displayLabel = `View on ${url.host.replace("www.", "")}`;
                }
              } catch {
                displayLabel = "View source";
              }
            }

            return (
              <div key={idx} className="text-xs">
                <div className="font-medium text-sky-600 dark:text-sky-400">
                  {idx + 1}. {source.title || "Untitled"}
                </div>

                {isClickable ? (
                  <div className="mt-1 text-[11px]">
                    <a
                      href={sourceUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-blue-600 dark:text-blue-400 hover:underline hover:text-blue-700 dark:hover:text-blue-300 cursor-pointer font-medium inline-flex items-center gap-1"
                      title={`Open: ${sourceUrl}`}
                    >
                      Link: {displayLabel}
                      <span className="text-[10px]">-&gt;</span>
                    </a>
                  </div>
                ) : null}

                {source.snippet ? (
                  <p className="mt-1 text-gray-600 dark:text-gray-400 line-clamp-2 italic">
                    "{source.snippet}"
                  </p>
                ) : null}
              </div>
            );
          })}
          {message.research_sources.length > 10 ? (
            <div className="text-xs text-muted mt-1">
              ...and {message.research_sources.length - 10} more sources
            </div>
          ) : null}
        </div>
      </div>
    ) : null}
  </>
);

export const AssistantMessageExtras = memo(AssistantMessageExtrasComponent);
