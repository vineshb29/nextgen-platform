"use client"

import { useEffect, useRef, useState } from "react"
import { Card, CardContent } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

export default function PerformanceChart() {
  const [chartData, setChartData] = useState({
    energy: [100, 120, 130, 110, 105, 115, 125],
    esg: {
      environmental: 76,
      social: 82,
      governance: 88,
    },
  })

  const chartRef = useRef<HTMLCanvasElement | null>(null)

  useEffect(() => {
    // Simulate fetching data
    const timer = setTimeout(() => {
      setChartData({
        energy: [100, 120, 130, 110, 105, 115, 125],
        esg: {
          environmental: 76,
          social: 82,
          governance: 88,
        },
      })
    }, 1000)

    return () => clearTimeout(timer)
  }, [])

  useEffect(() => {
    if (chartRef.current && chartData.energy.length) {
      // This would normally use Chart.js to render a chart
      // For this example, we'll just render a simple visualization
      const canvas = chartRef.current
      const ctx = canvas.getContext("2d")
      if (!ctx) return

      const isDark = document.documentElement.classList.contains("dark")
      const colors = {
        background: isDark ? "#0f172a" : "#f9fafb",
        grid: isDark ? "#1f2937" : "#e5e7eb",
        line: "#3b82f6",
        text: isDark ? "#cbd5f5" : "#6b7280",
      }

      // Clear canvas
      ctx.clearRect(0, 0, canvas.width, canvas.height)

      // Set dimensions
      const width = canvas.width
      const height = canvas.height
      const padding = 40
      const chartWidth = width - padding * 2
      const chartHeight = height - padding * 2

      // Draw background
      ctx.fillStyle = colors.background
      ctx.fillRect(0, 0, width, height)

      // Draw axes
      ctx.strokeStyle = colors.grid
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(padding, padding)
      ctx.lineTo(padding, height - padding)
      ctx.lineTo(width - padding, height - padding)
      ctx.stroke()

      // Draw data points
      const dataPoints = chartData.energy
      const maxValue = Math.max(...dataPoints)
      const pointSpacing = chartWidth / (dataPoints.length - 1)

      ctx.strokeStyle = colors.line
      ctx.lineWidth = 2
      ctx.beginPath()

      dataPoints.forEach((value, index) => {
        const x = padding + index * pointSpacing
        const y = height - padding - (value / maxValue) * chartHeight

        if (index === 0) {
          ctx.moveTo(x, y)
        } else {
          ctx.lineTo(x, y)
        }

        // Draw point
        ctx.fillStyle = colors.line
        ctx.beginPath()
        ctx.arc(x, y, 4, 0, Math.PI * 2)
        ctx.fill()
      })

      ctx.stroke()

      // Draw labels
      ctx.fillStyle = colors.text
      ctx.font = "10px sans-serif"
      ctx.textAlign = "center"

      const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"]
      dataPoints.forEach((_, index) => {
        const x = padding + index * pointSpacing
        const y = height - padding + 15
        ctx.fillText(months[index], x, y)
      })
    }
  }, [chartData])

  return (
    <Tabs defaultValue="chart">
      <TabsList className="grid w-full grid-cols-2">
        <TabsTrigger value="chart">Energy Prices</TabsTrigger>
        <TabsTrigger value="esg">ESG Scores</TabsTrigger>
      </TabsList>
      <TabsContent value="chart" className="mt-4">
        <div className="aspect-video w-full">
          <canvas ref={chartRef} width={800} height={400} className="w-full h-full"></canvas>
        </div>
      </TabsContent>
      <TabsContent value="esg" className="mt-4">
        <div className="grid grid-cols-3 gap-4">
          <Card>
            <CardContent className="p-6 flex flex-col items-center justify-center">
              <div className="text-3xl font-bold text-green-600">{chartData.esg.environmental}</div>
              <p className="text-sm text-gray-500 mt-2">Environmental</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-6 flex flex-col items-center justify-center">
              <div className="text-3xl font-bold text-blue-600">{chartData.esg.social}</div>
              <p className="text-sm text-gray-500 mt-2">Social</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-6 flex flex-col items-center justify-center">
              <div className="text-3xl font-bold text-purple-600">{chartData.esg.governance}</div>
              <p className="text-sm text-gray-500 mt-2">Governance</p>
            </CardContent>
          </Card>
        </div>
      </TabsContent>
    </Tabs>
  )
}

