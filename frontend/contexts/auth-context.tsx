"use client"

import { createContext, useContext, useState, useEffect, type ReactNode } from "react"

export type Company = {
  id: string
  name: string
  logo?: string
  industry: string
  size: "small" | "medium" | "large" | "enterprise"
  subscription: "basic" | "professional" | "enterprise"
}

// Update the User type to include more roles
type User = {
  id: string
  name: string
  email: string
  role: "admin" | "manager" | "partner" | "consultant" | "client" | "viewer"
  companyId: string
  isSuperManager?: boolean // For the super manager's special access
}

type AuthContextType = {
  user: User | null
  company: Company | null
  isLoading: boolean
  isAuthenticating: boolean
  login: (email: string, password: string) => Promise<void | boolean>
  logout: () => void
  error: string | null
  updateSubscription: (plan: string) => void
  isSubscriptionActive: () => boolean
  hasAccess: (resource: string) => boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [company, setCompany] = useState<Company | null>(null)
  const [isCheckingSession, setIsCheckingSession] = useState(true)
  const [isAuthenticating, setIsAuthenticating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Check for existing session on mount
  useEffect(() => {
    const checkSession = async () => {
      try {
        // In a real app, this would be an API call to validate the session
        const storedUser = localStorage.getItem("user")
        const storedCompany = localStorage.getItem("company")

        if (storedUser && storedCompany) {
          setUser(JSON.parse(storedUser))
          setCompany(JSON.parse(storedCompany))
        }
      } catch (err) {
        console.error("Session validation error:", err)
      } finally {
        setIsCheckingSession(false)
      }
    }

    checkSession()
  }, [])

  const login = async (email: string, password: string) => {
    setIsAuthenticating(true)
    setError(null)

    try {
      // In a real app, this would be an API call to authenticate
      // For demo purposes, we'll simulate a successful login with mock data

      // Simulate API delay
      await new Promise((resolve) => setTimeout(resolve, 500))

      if (email === "user@example.com" && password === "password") {
        const mockUser: User = {
          id: "1",
          name: "Demo User",
          email: "user@example.com",
          role: "admin",
          companyId: "1",
          isSuperManager: true,
        }

        const mockCompany: Company = {
          id: "1",
          name: "Company",
          industry: "Consulting",
          size: "enterprise",
          subscription: "enterprise",
        }

        // Store in localStorage first
        localStorage.setItem("user", JSON.stringify(mockUser))
        localStorage.setItem("company", JSON.stringify(mockCompany))

        // Then update state
        setUser(mockUser)
        setCompany(mockCompany)

        return true
      } else {
        throw new Error("Invalid credentials. Use user@example.com / password")
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "An unknown error occurred")
      return false
    } finally {
      setIsAuthenticating(false)
    }
  }

  const logout = () => {
    setUser(null)
    setCompany(null)
    localStorage.removeItem("user")
    localStorage.removeItem("company")
  }

  const updateSubscription = (plan: string) => {
    if (!company) return

    const updatedCompany = {
      ...company,
      subscription: plan as "basic" | "professional" | "enterprise",
    }

    setCompany(updatedCompany)
    localStorage.setItem("company", JSON.stringify(updatedCompany))
  }

  const isSubscriptionActive = () => {
    return !!company && ["basic", "professional", "enterprise"].includes(company.subscription)
  }

  // Add the hasAccess function to the AuthProvider
  const hasAccess = (resource: string) => {
    if (!user) return false

    // The super manager and partners have access to everything
    if (user.role === "partner" || !!user.isSuperManager) return true

    // Role-based access control
    switch (resource) {
      case "all-clients":
        return !!user.isSuperManager
      case "assigned-clients":
        return ["manager", "consultant"].includes(user.role)
      case "approve-content":
        return ["manager"].includes(user.role)
      case "brain-logs":
        return true // Everyone has access to their own brain logs
      case "knowledge-uploads":
        return ["manager", "consultant"].includes(user.role)
      case "strategic-radar":
        return !!user.isSuperManager
      case "assign-tasks":
        return ["manager"].includes(user.role)
      case "global-performance":
        return !!user.isSuperManager
      default:
        return false
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        company,
        isLoading: isCheckingSession,
        isAuthenticating,
        login,
        logout,
        error,
        updateSubscription,
        isSubscriptionActive,
        hasAccess,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider")
  }
  return context
}

