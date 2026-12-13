"use client"

import { useAuth } from "@/contexts/auth-context"
import { useRouter } from "next/navigation"
import { useEffect, type ReactNode } from "react"

type ProtectedRouteProps = {
  children: ReactNode
  requiredSubscription?: "basic" | "professional" | "enterprise"
  requiredRole?: "admin" | "manager" | "analyst" | "viewer"
}

export default function ProtectedRoute({ children, requiredSubscription, requiredRole }: ProtectedRouteProps) {
  const { user, company, isLoading } = useAuth()
  const router = useRouter()

  useEffect(() => {
    if (!isLoading) {
      // Check if user is logged in
      if (!user || !company) {
        router.push("/login")
        return
      }

      // Check subscription level if required
      if (requiredSubscription) {
        const subscriptionLevels = ["basic", "professional", "enterprise"]
        const requiredLevel = subscriptionLevels.indexOf(requiredSubscription)
        const currentLevel = subscriptionLevels.indexOf(company.subscription)

        if (currentLevel < requiredLevel) {
          router.push("/subscription")
          return
        }
      }

      // Check user role if required
      if (requiredRole) {
        const roleLevels = ["viewer", "analyst", "manager", "admin"]
        const requiredRoleLevel = roleLevels.indexOf(requiredRole)
        const currentRoleLevel = roleLevels.indexOf(user.role)

        if (currentRoleLevel < requiredRoleLevel) {
          router.push("/dashboard")
          return
        }
      }
    }
  }, [user, company, isLoading, router, requiredSubscription, requiredRole])

  // Show loading or nothing while checking authentication
  if (isLoading || !user || !company) {
    return <div className="flex items-center justify-center min-h-screen">Loading...</div>
  }

  return <>{children}</>
}

