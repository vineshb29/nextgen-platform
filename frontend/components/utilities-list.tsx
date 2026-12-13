import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

export default function UtilitiesList() {
  // Generate an array of 20 utilities
  const utilities = Array.from({ length: 20 }, (_, i) => ({
    id: i + 1,
    name: `utilFunc${i + 1}`,
    description: `Processes data with utilFunc${i + 1}`,
  }))

  // Add the PDF export utility
  const allUtilities = [
    {
      id: "pdf",
      name: "exportPDF",
      description: "Exports dashboard data to PDF format",
    },
    ...utilities,
  ]

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {allUtilities.map((utility) => (
        <Card key={utility.id} className="overflow-hidden">
          <CardHeader className="bg-gray-50 dark:bg-gray-800 p-4">
            <CardTitle className="text-lg">{utility.name}</CardTitle>
          </CardHeader>
          <CardContent className="p-4">
            <p className="text-sm text-gray-500 dark:text-gray-400">{utility.description}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

