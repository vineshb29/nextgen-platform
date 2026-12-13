import type React from "react";
import "@/app/globals.css";
import { Inter } from "next/font/google";
import { ThemeProvider } from "@/components/theme-provider";
import { AuthProvider } from "@/contexts/auth-context";
import { PlanProvider } from "@/app/context/PlanContext";
import { SlideProvider } from "@/app/context/SlideContext";
import { AuthHeaderActions } from "@/components/auth-header-actions";
import { ClerkProvider } from "@clerk/nextjs";

const inter = Inter({ subsets: ["latin"] });

export const metadata = {
  title: "Company TaxVelocity",
  description:
    "Company TaxVelocity workspace for tax AI, review, memo, slide, and knowledge workflows",
  generator: "v0.dev",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.className} min-h-screen flex flex-col bg-background text-foreground`}>
        <ClerkProvider signInUrl="/sign-in">
          <ThemeProvider
            attribute="class"
            defaultTheme="system"
            enableSystem
            disableTransitionOnChange
          >
            <PlanProvider>
              <SlideProvider>
                <AuthProvider>
                  <header className="fixed top-0 right-0 left-0 z-30 flex justify-end items-center p-4 gap-3 h-16 bg-background border-b border-slate-200 dark:border-slate-800">
                    <AuthHeaderActions />
                  </header>

                  <div className="flex-1 flex flex-col min-h-screen pt-16">
                    {children}
                  </div>
                </AuthProvider>
              </SlideProvider>
            </PlanProvider>
          </ThemeProvider>
        </ClerkProvider>
      </body>
    </html>
  );
}
