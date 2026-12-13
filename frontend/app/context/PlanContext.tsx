"use client"

import React, { createContext, useContext, useState } from "react"
import type { SkyworkStylePlan } from "@/lib/ppt-service"

interface PlanContextType {
  currentPlan: SkyworkStylePlan | null
  setCurrentPlan: (plan: SkyworkStylePlan | null) => void
}

const PlanContext = createContext<PlanContextType | undefined>(undefined)

export function PlanProvider({ children }: { children: React.ReactNode }) {
  const [currentPlan, setCurrentPlan] = useState<SkyworkStylePlan | null>(null)

  return (
    <PlanContext.Provider value={{ currentPlan, setCurrentPlan }}>
      {children}
    </PlanContext.Provider>
  )
}

export function usePlan() {
  const ctx = useContext(PlanContext)
  if (!ctx) throw new Error("usePlan must be used within a PlanProvider")
  return ctx
}
