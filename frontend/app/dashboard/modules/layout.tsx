"use client";

import type React from "react";
import { useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";

import ModulesBanner, {
  type BannerAction,
  shouldRenderModulesBanner,
} from "@/components/modules-banner";

const normalizeLabel = (value: string) => value.replace(/\s+/g, " ").trim();
const shouldHideBannerActionLabel = (label: string) =>
  /^(prompt library|prompt builder)$/i.test(normalizeLabel(label));

const isActionElement = (node: HTMLElement) => {
  if (node.matches("input, select, textarea")) return false;
  const label = normalizeLabel(node.textContent || "");
  if (!label) return false;
  if (node.closest("h1, h2, h3, h4, h5, h6")) return false;
  return true;
};

const isElementDisabled = (node: HTMLElement) => {
  if (node instanceof HTMLButtonElement) return node.disabled;
  if (node instanceof HTMLAnchorElement) {
    return (
      node.getAttribute("aria-disabled") === "true" ||
      node.classList.contains("pointer-events-none")
    );
  }
  return (
    node.getAttribute("disabled") !== null ||
    node.getAttribute("aria-disabled") === "true"
  );
};

const inferActionEmphasis = (label: string): "primary" | "secondary" => {
  return /(export|download|generate|start|run|submit|create|save)/i.test(label)
    ? "primary"
    : "secondary";
};

export default function ModulesLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname() ?? "";
  const router = useRouter();
  const showBanner = shouldRenderModulesBanner(pathname);
  const isCompanyBrainRoute = pathname.startsWith("/dashboard/modules/company-brain");
  const [bannerActions, setBannerActions] = useState<BannerAction[]>([]);

  const contentRef = useRef<HTMLDivElement>(null);
  const actionNodesRef = useRef<Map<string, HTMLElement>>(new Map());
  const observerRef = useRef<MutationObserver | null>(null);
  const hiddenNodesRef = useRef<Set<HTMLElement>>(new Set());
  const actionSignatureRef = useRef("");
  const actionSourceRef = useRef<HTMLElement | null>(null);

  const restoreHiddenNodes = () => {
    hiddenNodesRef.current.forEach((node) => {
      if (node.dataset.modulesBannerHidden !== "true") return;
      node.style.display = node.dataset.modulesBannerPrevDisplay || "";
      delete node.dataset.modulesBannerPrevDisplay;
      delete node.dataset.modulesBannerHidden;
    });
    hiddenNodesRef.current.clear();
  };

  const hideNode = (node: HTMLElement) => {
    if (node.dataset.modulesBannerHidden !== "true") {
      node.dataset.modulesBannerPrevDisplay = node.style.display || "";
      node.dataset.modulesBannerHidden = "true";
    }
    node.style.display = "none";
    hiddenNodesRef.current.add(node);
  };

  const reapplyHiddenNodes = () => {
    hiddenNodesRef.current.forEach((node) => {
      if (!node.isConnected) return;
      hideNode(node);
    });
  };

  useEffect(() => {
    const root = contentRef.current;
    observerRef.current?.disconnect();
    observerRef.current = null;
    actionNodesRef.current.clear();
    actionSourceRef.current = null;
    actionSignatureRef.current = "";
    restoreHiddenNodes();

    if (!showBanner || !root) {
      setBannerActions([]);
      return;
    }

    const buildActionsFromElements = (elements: HTMLElement[]) => {
      actionNodesRef.current.clear();
      const seen = new Set<string>();
      const actions: BannerAction[] = [];

      elements.forEach((node, index) => {
        const label = normalizeLabel(node.textContent || "");
        if (shouldHideBannerActionLabel(label)) return;
        const dedupeKey = label.toLowerCase();
        if (!label || seen.has(dedupeKey)) return;
        seen.add(dedupeKey);

        const key = `${index}-${dedupeKey}`;
        actionNodesRef.current.set(key, node);

        actions.push({
          key,
          label,
          disabled: isElementDisabled(node),
          emphasis: inferActionEmphasis(label),
          onClick: () => {
            const target = actionNodesRef.current.get(key);
            if (!target || isElementDisabled(target)) return;
            target.click();
          },
        });
      });

      const signature = actions
        .map((action) => `${action.key}:${action.label}:${Boolean(action.disabled)}`)
        .join("|");

      if (!actions.length) {
        if (actionSignatureRef.current === "fallback") return;
        actionSignatureRef.current = "fallback";
        actions.push({
          key: "back-to-modules",
          label: "Back to Applications",
          emphasis: "secondary",
          onClick: () => router.push("/dashboard/modules"),
        });
        setBannerActions(actions);
        return;
      }

      if (actionSignatureRef.current === signature) return;
      actionSignatureRef.current = signature;
      setBannerActions(actions);
    };

    const getActionSource = () => {
      const firstHeader = root.querySelector<HTMLElement>("header");
      if (firstHeader) return firstHeader;

      const firstHeading = root.querySelector<HTMLElement>("h1");
      if (!firstHeading) return null;

      return (
        firstHeading.closest<HTMLElement>("section") ||
        firstHeading.closest<HTMLElement>("article") ||
        firstHeading.closest<HTMLElement>("div") ||
        firstHeading.parentElement
      );
    };

    const hideLegacyChrome = () => {
      root.querySelectorAll<HTMLElement>("header").forEach((node) => hideNode(node));

      if (pathname.startsWith("/dashboard/modules/company-brain")) {
        const companySection = root.querySelector<HTMLElement>("section");
        if (companySection) hideNode(companySection);
      }

      const firstHeading = root.querySelector<HTMLElement>("h1");
      if (!firstHeading || firstHeading.closest("header")) {
        return;
      }

      hideNode(firstHeading);
      const headingSubtitle = firstHeading.parentElement?.querySelector<HTMLElement>("p");
      if (headingSubtitle) {
        hideNode(headingSubtitle);
      }
    };

    const syncBannerBridge = () => {
      const source = getActionSource();
      if (source && actionSourceRef.current !== source) {
        actionSourceRef.current = source;
      }

      if (actionSourceRef.current) {
        const candidates = Array.from(
          actionSourceRef.current.querySelectorAll<HTMLElement>("button, a[href]"),
        ).filter(isActionElement);
        buildActionsFromElements(candidates);
      } else {
        buildActionsFromElements([]);
      }

      hideLegacyChrome();
      reapplyHiddenNodes();
    };

    syncBannerBridge();

    const observer = new MutationObserver(() => {
      syncBannerBridge();
    });
    observer.observe(root, {
      attributes: true,
      childList: true,
      subtree: true,
    });
    observerRef.current = observer;

    return () => {
      observerRef.current?.disconnect();
      observerRef.current = null;
    };
  }, [pathname, router, showBanner]);

  useEffect(() => {
    return () => {
      observerRef.current?.disconnect();
      observerRef.current = null;
      restoreHiddenNodes();
    };
  }, []);

  return (
    <div className="space-y-4">
      {showBanner ? (
        <div className={isCompanyBrainRoute ? "px-3 md:px-4" : ""}>
          <ModulesBanner pathname={pathname} actions={bannerActions} />
        </div>
      ) : null}
      <div ref={contentRef}>{children}</div>
    </div>
  );
}
