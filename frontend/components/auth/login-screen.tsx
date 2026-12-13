"use client";

import Image from "next/image";
import { SignIn, useUser } from "@clerk/nextjs";
import { ChevronDown, Globe2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

type LoginScreenProps = {
  redirectSignedIn?: boolean;
};

export function LoginScreen({ redirectSignedIn = false }: LoginScreenProps) {
  const router = useRouter();
  const { isLoaded, isSignedIn } = useUser();

  useEffect(() => {
    if (redirectSignedIn && isLoaded && isSignedIn) {
      router.replace("/dashboard/modules/company-brain");
    }
  }, [isLoaded, isSignedIn, redirectSignedIn, router]);

  if (redirectSignedIn && (!isLoaded || isSignedIn)) {
    return (
      <main className="fixed inset-0 z-40 flex items-center justify-center bg-white">
        <div className="h-10 w-10 animate-spin rounded-full border-2 border-[#1f3b5c] border-t-transparent" />
      </main>
    );
  }

  return (
    <main className="fixed inset-0 z-40 grid min-h-screen bg-white text-[#071d41] lg:grid-cols-[1.18fr_0.82fr]">
      <section className="relative hidden overflow-hidden bg-[#eaf3fa] lg:block">
        <div
          className="absolute inset-0 bg-cover bg-center"
          style={{
            backgroundImage:
              "url('/login-abstract.png'), linear-gradient(135deg, #f8fbfd 0%, #e5f0f8 100%)",
          }}
        />
        <div className="absolute inset-0 bg-white/72" />

        <div className="relative z-10 flex h-full flex-col justify-between px-[7vw] py-[7vh]">
          <Image src="/company-transparent.png" alt="Company" width={170} height={120} priority className="h-auto w-[170px]" />

          <div className="mb-[8vh] max-w-[560px]">
            <h1 className="text-[clamp(2.7rem,3.6vw,4.9rem)] font-semibold leading-none tracking-normal">
              <span className="text-[#1f3b5c]">Company</span>{" "}
              <span className="text-[#4a9e5c]">TaxVelocity</span>
            </h1>
            <p className="mt-9 max-w-[470px] text-[1.08rem] leading-8 text-[#2f4260]">
              Secure AI workspace for tax research, advisory memos, PowerPoint generation, document review, and knowledge retrieval.
            </p>
            <div className="mt-8 h-1.5 w-16 rounded-full bg-[#4a9e5c]" />
          </div>

          <div className="space-y-3 pb-2 text-[#253852]">
            <p className="text-xs font-bold uppercase tracking-[0.34em]">Your trusted advisor</p>
            <p className="text-xs font-semibold uppercase tracking-[0.2em]">Research | Review | Drafting</p>
          </div>
        </div>
      </section>

      <section className="relative flex min-h-screen flex-col bg-white px-6 py-8 sm:px-10 lg:px-[5.8vw]">
        <div className="flex justify-end">
          <button
            type="button"
            className="inline-flex h-11 items-center gap-2 rounded-md border border-[#d7dce4] bg-white px-4 text-sm font-semibold text-[#111827] shadow-sm"
            aria-label="Language selector"
          >
            <Globe2 className="h-4 w-4" />
            EN
            <ChevronDown className="h-4 w-4" />
          </button>
        </div>

        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[420px]">
            <div className="mb-9">
              <h2 className="text-[1.65rem] font-bold tracking-normal text-[#071d41]">Welcome back</h2>
              <p className="mt-3 text-sm text-[#4a5872]">Sign in to access your TaxVelocity workspace.</p>
            </div>

            <SignIn
              forceRedirectUrl="/dashboard/modules/company-brain"
              appearance={{
                layout: {
                  socialButtonsPlacement: "bottom",
                  socialButtonsVariant: "blockButton",
                },
                variables: {
                  colorPrimary: "#1f3b5c",
                  colorText: "#111827",
                  colorTextSecondary: "#4a5872",
                  colorBackground: "transparent",
                  colorInputBackground: "#ffffff",
                  colorInputText: "#111827",
                  fontFamily: "inherit",
                  borderRadius: "0.35rem",
                  spacingUnit: "0.875rem",
                },
                elements: {
                  rootBox: "w-full",
                  cardBox: "w-full bg-transparent shadow-none",
                  card: "w-full border-0 bg-transparent p-0 shadow-none",
                  main: "w-full p-0",
                  header: "hidden",
                  headerTitle: "hidden",
                  headerSubtitle: "hidden",
                  form: "gap-6",
                  formField: "gap-2",
                  formFieldLabel: "text-xs font-semibold text-[#111827]",
                  formFieldInputGroup: "rounded-md border-0 shadow-none",
                  formFieldInput:
                    "h-[54px] rounded-md border border-[#d4d9e2] bg-white px-4 text-sm text-[#071d41] shadow-none transition placeholder:text-[#8a94a6] focus:border-[#1f3b5c] focus:ring-2 focus:ring-[#1f3b5c]/10",
                  formButtonPrimary:
                    "h-[48px] rounded-md bg-[#1f3b5c] text-sm font-semibold text-white shadow-sm transition hover:bg-[#001f40] normal-case",
                  formButtonPrimary__signIn: "after:ml-3 after:content-['→']",
                  dividerLine: "bg-[#dfe3ea]",
                  dividerText: "bg-white px-5 text-xs font-medium text-[#4a5872]",
                  socialButtonsBlockButton:
                    "h-11 rounded-md border border-[#d4d9e2] bg-white text-sm text-[#111827] shadow-none hover:bg-slate-50",
                  footer: "hidden",
                  footerAction: "hidden",
                  formFieldSuccessText: "text-xs",
                  formFieldErrorText: "text-xs",
                  formFieldWarningText: "text-xs",
                },
              }}
            />

            <div className="mt-10 flex items-center justify-center gap-2 text-xs text-[#111827]">
              <span>Need help? Contact</span>
              <a href="mailto:user@example.com" className="font-semibold text-[#0070f3] hover:underline">
                user@example.com
              </a>
            </div>
          </div>
        </div>

        <footer className="flex flex-col gap-4 text-xs text-[#4a5872] sm:flex-row sm:items-center sm:justify-between">
          <p>© Company&nbsp; | &nbsp;All rights reserved</p>
          <div className="flex items-center gap-5">
            <a href="#" className="hover:text-[#1f3b5c]">
              Privacy
            </a>
            <span>•</span>
            <a href="#" className="hover:text-[#1f3b5c]">
              Terms
            </a>
          </div>
        </footer>
      </section>
    </main>
  );
}
