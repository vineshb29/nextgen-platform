"use client"

import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid } from "recharts"

type ClientSummary = {
  monthlyRevenue: number
  totalSimulations: number
}

interface ClientMetricsChartProps {
  clients: ClientSummary[]
}

const currencyFormatter = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
  maximumFractionDigits: 0,
})

const formatCurrency = (value: number) => currencyFormatter.format(value)

export function ClientMetricsChart({ clients }: ClientMetricsChartProps) {
  const generateMonthlyData = () => {
    const months = []
    const currentDate = new Date()

    for (let i = 5; i >= 0; i--) {
      const date = new Date(currentDate.getFullYear(), currentDate.getMonth() - i, 1)
      const monthName = date.toLocaleDateString("en-GB", { month: "short" })

      const baseRevenue = clients.reduce((sum, client) => sum + client.monthlyRevenue, 0)
      const monthlyRevenue = Math.round(baseRevenue * (0.7 + (5 - i) * 0.06))
      const simulations = Math.round(
        clients.reduce((sum, client) => sum + client.totalSimulations, 0) * (0.1 + (5 - i) * 0.15),
      )
      const newClients = Math.floor(Math.random() * 3) + 1

      months.push({
        month: monthName,
        revenue: monthlyRevenue,
        simulations,
        newClients,
      })
    }

    return months
  }

  const data = generateMonthlyData()
  const latest = data[data.length - 1] ?? { revenue: 0, simulations: 0, newClients: 0 }

  return (
    <div className="space-y-6">
      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
            <XAxis dataKey="month" className="text-xs" />
            <YAxis className="text-xs" />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  const revenueValue = Number(payload.find((entry) => entry.dataKey === "revenue")?.value ?? 0)
                  const simulationsValue = payload.find((entry) => entry.dataKey === "simulations")?.value
                  const newClientsValue = payload.find((entry) => entry.dataKey === "newClients")?.value
                  return (
                    <div className="bg-card border rounded-lg p-3 shadow-lg">
                      <p className="font-medium">{label}</p>
                      <p className="text-sm text-accent">Revenue: {formatCurrency(revenueValue)}</p>
                      <p className="text-sm text-green-600">Simulations: {simulationsValue}</p>
                      <p className="text-sm text-blue-600">New Clients: {newClientsValue}</p>
                    </div>
                  )
                }
                return null
              }}
            />
            <Bar dataKey="revenue" fill="hsl(var(--accent))" radius={[4, 4, 0, 0]} />
            <Bar dataKey="simulations" fill="hsl(142 76% 36%)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="newClients" fill="hsl(217 91% 60%)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-3 gap-4 text-center">
        <div>
          <div className="text-lg font-bold text-accent">{formatCurrency(latest.revenue)}</div>
          <div className="text-xs text-muted-foreground">Current Month Revenue</div>
        </div>
        <div>
          <div className="text-lg font-bold text-green-600">{latest.simulations}</div>
          <div className="text-xs text-muted-foreground">Monthly Simulations</div>
        </div>
        <div>
          <div className="text-lg font-bold text-blue-600">{latest.newClients}</div>
          <div className="text-xs text-muted-foreground">New Clients</div>
        </div>
      </div>
    </div>
  )
}
