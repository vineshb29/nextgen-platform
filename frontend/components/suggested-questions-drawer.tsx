"use client"

import { useState } from "react"
import { motion, AnimatePresence } from "framer-motion"
import { ChevronUp, ChevronDown } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"

type SuggestionsMap = Record<string, string[]>

interface Props {
  suggestions: SuggestionsMap
  handleSuggestionClick: (q: string) => void
}

export default function SuggestedQuestionsDrawer({ suggestions, handleSuggestionClick }: Props) {
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [activeCategory, setActiveCategory] = useState<"all" | "tax" | "trade" | "esg" | "sector">("all")

  return (
    <div className="relative">
      {/* Slide-up drawer */}
      <AnimatePresence>
        {showSuggestions && (
          <motion.div
            initial={{ y: 200, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 200, opacity: 0 }}
            transition={{ duration: 0.35, ease: "easeInOut" }}
            className="fixed bottom-0 left-0 w-full z-40 border-t bg-background/95 backdrop-blur-xl shadow-lg"
          >
            <div className="max-w-5xl mx-auto px-6 pt-4 pb-6">
              <div className="flex justify-center mb-3">
                <div className="w-16 h-1.5 rounded-full bg-muted" />
              </div>

              <p className="text-xs font-semibold text-muted-foreground text-center mb-2 uppercase tracking-wide">
                Suggested questions
              </p>

              <Tabs defaultValue="all" onValueChange={(v) => setActiveCategory(v as typeof activeCategory)}>
                <TabsList className="mb-3 w-full justify-start overflow-x-auto rounded-full bg-background/60 p-1 shadow-sm">
                  <TabsTrigger value="all" className="text-xs">All</TabsTrigger>
                  <TabsTrigger value="tax" className="text-xs">Tax</TabsTrigger>
                  <TabsTrigger value="trade" className="text-xs">Trade</TabsTrigger>
                  <TabsTrigger value="esg" className="text-xs">ESG</TabsTrigger>
                  <TabsTrigger value="sector" className="text-xs">Sector</TabsTrigger>
                </TabsList>

                {Object.entries(suggestions).map(([key, list]) => (
                  <TabsContent
                    key={key}
                    value={key}
                    className="mt-0 flex flex-wrap gap-2 justify-center"
                  >
                    {list.map((suggestion, index) => (
                      <Button
                        key={index}
                        variant="secondary"
                        size="sm"
                        className="text-xs shadow-sm whitespace-normal max-w-[95%]"
                        onClick={() => handleSuggestionClick(suggestion)}
                      >
                        {suggestion}
                      </Button>
                    ))}
                  </TabsContent>
                ))}
              </Tabs>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
