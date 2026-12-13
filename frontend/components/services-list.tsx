import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"

export default function ServicesList() {
  // Generate an array of 20 services
  const services = Array.from({ length: 20 }, (_, i) => ({
    id: i + 1,
    name: `useService${i + 1}`,
    status: "ready",
    description: `This is mock data from useService${i + 1}`,
  }))

  // Add the two special services
  const allServices = [
    {
      id: "esg",
      name: "useESGData",
      status: "success",
      description: "Fetches ESG data for companies",
    },
    {
      id: "energy",
      name: "useEnergyPrices",
      status: "success",
      description: "Fetches current energy prices",
    },
    ...services,
  ]

  return (
    <div className="space-y-4">
      {allServices.map((service) => (
        <Card key={service.id} className="overflow-hidden">
          <CardHeader className="bg-gray-50 dark:bg-gray-800 p-4 flex flex-row items-center justify-between">
            <CardTitle className="text-lg">{service.name}</CardTitle>
            <Badge variant={service.status === "ready" || service.status === "success" ? "default" : "destructive"}>
              {service.status}
            </Badge>
          </CardHeader>
          <CardContent className="p-4">
            <p className="text-sm text-gray-500 dark:text-gray-400">{service.description}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

