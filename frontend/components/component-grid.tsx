import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

export default function ComponentGrid() {
  // Generate an array of 50 components
  const components = Array.from({ length: 50 }, (_, i) => ({
    id: i + 1,
    name: `Component${i + 1}`,
    description: `This is the Component${i + 1} module.`,
  }))

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {components.map((component) => (
        <Card key={component.id} className="overflow-hidden">
          <CardHeader className="bg-gray-50 dark:bg-gray-800 p-4">
            <CardTitle className="text-lg">{component.name}</CardTitle>
          </CardHeader>
          <CardContent className="p-4">
            <p className="text-sm text-gray-500 dark:text-gray-400">{component.description}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

