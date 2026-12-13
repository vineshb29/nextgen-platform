"use client"

import { useState, useEffect } from "react"

export default function UserStats() {
  const [stats, setStats] = useState({
    activeUsers: 0,
    totalSessions: 0,
    avgSessionTime: 0,
  })

  useEffect(() => {
    // Simulate loading data
    const timer = setTimeout(() => {
      setStats({
        activeUsers: 42,
        totalSessions: 187,
        avgSessionTime: 12.5,
      })
    }, 800)

    return () => clearTimeout(timer)
  }, [])

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Active Users</p>
          <p className="text-2xl font-bold">{stats.activeUsers}</p>
        </div>
        <div className="h-12 w-12 rounded-full bg-green-100 dark:bg-green-900 flex items-center justify-center">
          <span className="text-green-600 dark:text-green-400 text-lg font-bold">+8%</span>
        </div>
      </div>

      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Total Sessions</p>
          <p className="text-2xl font-bold">{stats.totalSessions}</p>
        </div>
        <div className="h-12 w-12 rounded-full bg-blue-100 dark:bg-blue-900 flex items-center justify-center">
          <span className="text-blue-600 dark:text-blue-400 text-lg font-bold">+12%</span>
        </div>
      </div>

      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-gray-500 dark:text-gray-400">Avg. Session Time</p>
          <p className="text-2xl font-bold">{stats.avgSessionTime} min</p>
        </div>
        <div className="h-12 w-12 rounded-full bg-yellow-100 dark:bg-yellow-900 flex items-center justify-center">
          <span className="text-yellow-600 dark:text-yellow-400 text-lg font-bold">-2%</span>
        </div>
      </div>
    </div>
  )
}

