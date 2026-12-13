"use client"

import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid } from "recharts"

interface SimulationInputs {
  taxableIncome: number
  currentTaxRate: number
}

interface SimulationChartProps {
  scenario: string
  inputs: SimulationInputs
}

const currencyFormatter = new Intl.NumberFormat("en-GB", {
  style: "currency",
  currency: "GBP",
  maximumFractionDigits: 0,
})

const formatCurrency = (value: number) => currencyFormatter.format(value)

export function SimulationChart({ scenario, inputs }: SimulationChartProps) {
  const generateProjectionData = () => {
    const baseYear = new Date().getFullYear()
    const data = []

    for (let i = 0; i < 5; i++) {
      const year = baseYear + i
      let taxLiability = inputs.taxableIncome * (inputs.currentTaxRate / 100)
      let effectiveRate = inputs.currentTaxRate

      if (scenario.includes("Conservative")) {
        taxLiability *= 0.96 - i * 0.005
        effectiveRate = effectiveRate * (0.96 - i * 0.005)
      } else if (scenario.includes("Balanced")) {
        taxLiability *= 0.92 - i * 0.01
        effectiveRate = effectiveRate * (0.92 - i * 0.01)
      } else if (scenario.includes("Proactive")) {
        taxLiability *= 0.85 - i * 0.015
        effectiveRate = effectiveRate * (0.85 - i * 0.015)
      }

      const baseline = inputs.taxableIncome * (inputs.currentTaxRate / 100)

      data.push({
        year: year.toString(),
        taxLiability: Math.round(taxLiability),
        effectiveRate: Math.round(effectiveRate * 10) / 10,
        savings: Math.round(baseline - taxLiability),
      })
    }

    return data
  }

  const data = generateProjectionData()
  const yearFive = data[4] ?? { taxLiability: 0, savings: 0, effectiveRate: 0 }

  return (
    <div className="space-y-4">
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
            <XAxis dataKey="year" className="text-xs" />
            <YAxis className="text-xs" />
            <Tooltip
              content={({ active, payload, label }) => {
                if (active && payload && payload.length) {
                  const taxValue = Number(payload.find((entry) => entry.dataKey === "taxLiability")?.value ?? 0)
                  const savingsValue = Number(payload.find((entry) => entry.dataKey === "savings")?.value ?? 0)
                  const rateValue = payload.find((entry) => entry.dataKey === "effectiveRate")?.value
                  return (
                    <div className="bg-card border rounded-lg p-3 shadow-lg">
                      <p className="font-medium">{label}</p>
                      <p className="text-sm text-accent">Tax Liability: {formatCurrency(taxValue)}</p>
                      <p className="text-sm text-green-600">Savings: {formatCurrency(savingsValue)}</p>
                      <p className="text-sm text-muted-foreground">Effective Rate: {rateValue}%</p>
                    </div>
                  )
                }
                return null
              }}
            />
            <Line
              type="monotone"
              dataKey="taxLiability"
              stroke="hsl(var(--accent))"
              strokeWidth={2}
              dot={{ fill: "hsl(var(--accent))", strokeWidth: 2, r: 4 }}
            />
            <Line
              type="monotone"
              dataKey="savings"
              stroke="hsl(142 76% 36%)"
              strokeWidth={2}
              dot={{ fill: "hsl(142 76% 36%)", strokeWidth: 2, r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-3 gap-4 text-center">
        <div>
          <div className="text-lg font-bold text-accent">{formatCurrency(yearFive.taxLiability)}</div>
          <div className="text-xs text-muted-foreground">Year 5 Tax Liability</div>
        </div>
        <div>
          <div className="text-lg font-bold text-green-600">{formatCurrency(yearFive.savings)}</div>
          <div className="text-xs text-muted-foreground">Year 5 Savings</div>
        </div>
        <div>
          <div className="text-lg font-bold">{yearFive.effectiveRate}%</div>
          <div className="text-xs text-muted-foreground">Year 5 Rate</div>
        </div>
      </div>
    </div>
  )
}
