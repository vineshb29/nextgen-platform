"use client"

import type React from "react"

import { useState, useRef, useEffect } from "react"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { Brain, Send, Paperclip, Smile, ChevronDown, ChevronUp, FileText, Download } from "lucide-react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  generateTaxMemo,
  extractClientNameFromConversation,
  extractSubjectFromConversation,
  extractJurisdictionsFromConversation,
  downloadMemoAsFile,
} from "@/lib/tax-memo-service"
import { toast } from "@/hooks/use-toast"

type Message = {
  id: string
  role: "user" | "assistant"
  content: string
  timestamp: Date
}

export default function CustomerChat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "1",
      role: "assistant",
      content:
        "Hello! I'm your Company AI Assistant. I can help you with questions about our services, status updates, product wishes, and more. How can I assist you today?",
      timestamp: new Date(),
    },
  ])
  const [input, setInput] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [isGeneratingMemo, setIsGeneratingMemo] = useState(false)
  const [showSuggestions, setShowSuggestions] = useState(true)
  const [activeCategory, setActiveCategory] = useState("general")
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const suggestions = {
    general: [
      "What services does Company offer?",
      "How can I get a status update on my project?",
      "I'd like to request a proposal",
      "Connect me with a consultant",
    ],
    tax: [
      "Tell me about your tax services",
      "How can you help with my tax return?",
      "What's your approach to international tax?",
      "Do you offer VAT advisory services?",
    ],
    trade: [
      "What international trade services do you offer?",
      "How can you help with export controls?",
      "Tell me about customs compliance",
      "Do you offer supply chain optimization?",
    ],
    sustainability: [
      "What ESG services do you provide?",
      "How can you help with CSRD compliance?",
      "Tell me about carbon footprint calculation",
      "What's your approach to sustainability reporting?",
    ],
    compliance: [
      "What compliance services do you offer?",
      "How can you help with regulatory compliance?",
      "Tell me about your compliance tracker",
      "Do you offer compliance training?",
    ],
    digital: [
      "What digital transformation services do you offer?",
      "How can you help modernize our systems?",
      "Tell me about your technology consulting",
      "Do you offer data analytics services?",
    ],
  }

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }

  const handleSend = () => {
    if (!input.trim()) return

    // Add user message
    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: input,
      timestamp: new Date(),
    }
    setMessages((prev) => [...prev, userMessage])
    setInput("")
    setIsLoading(true)

    // Simulate AI response
    setTimeout(() => {
      let response = ""

      // Pattern matching for different types of inquiries
      const lowerInput = input.toLowerCase()

      // Service inquiries
      if (lowerInput.includes("service") || lowerInput.includes("offer")) {
        response =
          "Company offers a comprehensive range of services including Tax Advisory, International Trade & Customs, Sustainability & ESG, Transfer Pricing, VAT Compliance, Digital Transformation, Risk Advisory, Audit & Assurance, and Management Consulting. Would you like more information about any specific service?"
      }
      // Status updates
      else if (lowerInput.includes("status") || lowerInput.includes("update") || lowerInput.includes("progress")) {
        response =
          "I can help you get a status update on your project. To provide you with accurate information, could you please share your project ID or company name? Alternatively, I can connect you with your project manager."
      }
      // Proposal requests
      else if (lowerInput.includes("proposal") || lowerInput.includes("quote") || lowerInput.includes("estimate")) {
        response =
          "I'd be happy to help you request a proposal. You can visit our proposal request page at /services/request-proposal to submit your requirements, or I can collect some basic information now to get the process started. Would you like to proceed with either option?"
      }
      // Product wishes/feature requests
      else if (
        lowerInput.includes("feature") ||
        lowerInput.includes("wish") ||
        lowerInput.includes("request") ||
        lowerInput.includes("new")
      ) {
        response =
          "We value your input! I'd be happy to record your feature request or product wish. Please provide details about what you'd like to see, and I'll make sure it reaches our product team. You can also submit formal requests through the 'Feedback' section in your dashboard."
      }
      // Tax related
      else if (lowerInput.includes("tax") || lowerInput.includes("belasting")) {
        response =
          "Our Tax Advisory services include corporate tax planning, tax compliance, international tax structuring, and personal tax advice. Our experts can help optimize your tax position while ensuring full compliance with all relevant regulations. We also offer specialized services through our Tax Navigator module. Would you like to speak with one of our tax advisors?"
      }
      // International trade related
      else if (
        lowerInput.includes("trade") ||
        lowerInput.includes("export") ||
        lowerInput.includes("import") ||
        lowerInput.includes("customs")
      ) {
        response =
          "Our International Trade & Customs team can help with customs compliance, export controls, trade agreements, supply chain optimization, and more. We help businesses navigate complex international regulations and optimize their global operations. Our Trade Sanctions module provides real-time guidance on compliance issues. Would you like more specific information about any of these areas?"
      }
      // Sustainability/ESG related
      else if (
        lowerInput.includes("esg") ||
        lowerInput.includes("sustainability") ||
        lowerInput.includes("csrd") ||
        lowerInput.includes("carbon")
      ) {
        response =
          "Our Sustainability & ESG services include CSRD compliance, carbon footprint calculation, sustainability strategy development, and ESG reporting. We help organizations meet regulatory requirements while creating long-term sustainable value. Our ESG Navigator module provides comprehensive guidance and tools. Would you like to learn more about how we can support your sustainability journey?"
      }
      // Compliance related
      else if (
        lowerInput.includes("compliance") ||
        lowerInput.includes("regulation") ||
        lowerInput.includes("regulatory")
      ) {
        response =
          "Our Compliance services help organizations navigate complex regulatory requirements across various jurisdictions. We offer compliance assessments, program development, monitoring tools, and training. Our Compliance Tracker module provides real-time monitoring and reporting capabilities. Would you like to learn more about our compliance solutions?"
      }
      // Digital transformation related
      else if (
        lowerInput.includes("digital") ||
        lowerInput.includes("technology") ||
        lowerInput.includes("transformation") ||
        lowerInput.includes("analytics")
      ) {
        response =
          "Our Digital Transformation services help organizations leverage technology to improve operations, enhance customer experiences, and drive growth. We offer technology strategy, system implementation, data analytics, and process automation solutions. Would you like to learn more about how we can support your digital journey?"
      }
      // Connect with consultant
      else if (
        lowerInput.includes("consultant") ||
        lowerInput.includes("speak") ||
        lowerInput.includes("talk") ||
        lowerInput.includes("connect")
      ) {
        response =
          "I'd be happy to connect you with one of our consultants. Could you please specify which service area you're interested in (Tax, International Trade, Sustainability, Digital Transformation, etc.)? I'll arrange for the right expert to contact you."
      }
      // Default response
      else {
        response =
          "Thank you for your question. I'd be happy to help with that. Could you provide a bit more context or specify which of our services you're interested in? I can provide information on Tax Advisory, International Trade & Customs, Sustainability & ESG, Transfer Pricing, VAT Compliance, Digital Transformation, Risk Advisory, Audit & Assurance, and Management Consulting."
      }

      const assistantMessage: Message = {
        id: Date.now().toString(),
        role: "assistant",
        content: response,
        timestamp: new Date(),
      }
      setMessages((prev) => [...prev, assistantMessage])
      setIsLoading(false)
    }, 1500)
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSuggestionClick = (suggestion: string) => {
    setInput(suggestion)
    setShowSuggestions(false)
  }

  const handleGenerateTaxMemo = async () => {
    if (messages.length < 2) {
      toast({
        title: "Not enough conversation",
        description: "Please have a conversation before generating a tax memo.",
        variant: "destructive",
      })
      return
    }

    setIsGeneratingMemo(true)
    
    try {
      // Convert messages to API format
      const conversationHistory = messages
        .filter(m => m.role === "user" || m.role === "assistant")
        .map(m => ({
          role: m.role,
          content: m.content,
        }))

      // Extract context from conversation
      const clientName = extractClientNameFromConversation(conversationHistory)
      const subjectLine = extractSubjectFromConversation(conversationHistory)
      const jurisdictions = extractJurisdictionsFromConversation(conversationHistory)

      toast({
        title: "Generating Tax Memo",
        description: `Creating memo for ${clientName}...`,
      })

      // Call API to generate memo
      const response = await generateTaxMemo({
        conversation_history: conversationHistory,
        client_name: clientName,
        subject_line: subjectLine,
        focus_jurisdictions: jurisdictions,
      })

      if (response.success && response.memo_content) {
        // Add memo to chat as a message
        const memoMessage: Message = {
          id: Date.now().toString(),
          role: "assistant",
          content: `**Tax Memorandum Generated Successfully**\n\n📄 **Subject:** ${subjectLine}\n🏢 **Client:** ${clientName}\n🌍 **Jurisdictions:** ${jurisdictions.join(", ") || "N/A"}\n\n[Click "Download Memo" to save the full document]\n\n---\n\n**Preview:**\n\n${response.memo_content.substring(0, 500)}...\n\n*[Full memo available for download]*`,
          timestamp: new Date(),
        }
        
        setMessages(prev => [...prev, memoMessage])

        // Offer download
        toast({
          title: "✅ Tax Memo Generated!",
          description: "Scroll down to see preview. Click Download Memo button to save.",
        })

        // Auto-download after a short delay
        setTimeout(() => {
          if (response.memo_content) {
            downloadMemoAsFile(response.memo_content, clientName)
          }
        }, 1000)
      } else {
        toast({
          title: "Generation Failed",
          description: response.error || "Failed to generate tax memo",
          variant: "destructive",
        })
      }
    } catch (error) {
      console.error("Error generating memo:", error)
      toast({
        title: "Error",
        description: "An unexpected error occurred while generating the memo",
        variant: "destructive",
      })
    } finally {
      setIsGeneratingMemo(false)
    }
  }

  return (
    <Card className="w-full h-[calc(100vh-12rem)] shadow-lg border-primary/10">
      <CardHeader className="bg-muted/50 rounded-t-lg">
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Brain className="h-5 w-5 text-primary" />
              Company Customer Support
            </CardTitle>
            <CardDescription>Ask questions about our services, request updates, or share feedback</CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={handleGenerateTaxMemo}
            disabled={isGeneratingMemo || messages.length < 2}
            className="flex items-center gap-2"
          >
            {isGeneratingMemo ? (
              <>
                <FileText className="h-4 w-4 animate-pulse" />
                Generating...
              </>
            ) : (
              <>
                <FileText className="h-4 w-4" />
                Generate Tax Memo
              </>
            )}
          </Button>
        </div>
      </CardHeader>
      <CardContent className="flex-1 overflow-hidden p-4">
        <div className="h-[calc(100vh-24rem)] overflow-y-auto pr-4 scrollbar-thin">
          <div className="space-y-4">
            {messages.map((message) => (
              <div key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
                <div
                  className={`max-w-[80%] rounded-lg p-4 ${
                    message.role === "user" ? "bg-primary text-primary-foreground" : "bg-muted"
                  }`}
                >
                  {message.role === "assistant" && (
                    <div className="flex items-center gap-2 mb-2">
                      <Brain className="h-4 w-4" />
                      <span className="font-medium">Company Support</span>
                    </div>
                  )}
                  <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                  <p className="text-xs text-right mt-1 opacity-70">
                    {message.timestamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </p>
                </div>
              </div>
            ))}
            {isLoading && (
              <div className="flex justify-start">
                <div className="max-w-[80%] rounded-lg p-4 bg-muted">
                  <div className="flex items-center gap-2 mb-2">
                    <Brain className="h-4 w-4" />
                    <span className="font-medium">Company Support</span>
                  </div>
                  <p className="text-sm">Thinking...</p>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        </div>
      </CardContent>
      <CardFooter className="flex flex-col space-y-4 border-t bg-background p-4">
        {showSuggestions && (
          <div className="w-full">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium">Suggested questions</span>
              <Button variant="ghost" size="sm" onClick={() => setShowSuggestions(!showSuggestions)}>
                {showSuggestions ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </Button>
            </div>
            <Tabs defaultValue="general" onValueChange={setActiveCategory} className="w-full">
              <TabsList className="mb-2 w-full justify-start overflow-x-auto">
                <TabsTrigger value="general" className="text-xs">
                  General
                </TabsTrigger>
                <TabsTrigger value="tax" className="text-xs">
                  Tax
                </TabsTrigger>
                <TabsTrigger value="trade" className="text-xs">
                  Trade
                </TabsTrigger>
                <TabsTrigger value="sustainability" className="text-xs">
                  Sustainability
                </TabsTrigger>
                <TabsTrigger value="compliance" className="text-xs">
                  Compliance
                </TabsTrigger>
                <TabsTrigger value="digital" className="text-xs">
                  Digital
                </TabsTrigger>
              </TabsList>
              <TabsContent value="general" className="flex flex-wrap gap-2 mt-0">
                {suggestions.general.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="outline"
                    size="sm"
                    className="text-xs"
                    onClick={() => handleSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
              <TabsContent value="tax" className="flex flex-wrap gap-2 mt-0">
                {suggestions.tax.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="outline"
                    size="sm"
                    className="text-xs"
                    onClick={() => handleSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
              <TabsContent value="trade" className="flex flex-wrap gap-2 mt-0">
                {suggestions.trade.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="outline"
                    size="sm"
                    className="text-xs"
                    onClick={() => handleSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
              <TabsContent value="sustainability" className="flex flex-wrap gap-2 mt-0">
                {suggestions.sustainability.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="outline"
                    size="sm"
                    className="text-xs"
                    onClick={() => handleSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
              <TabsContent value="compliance" className="flex flex-wrap gap-2 mt-0">
                {suggestions.compliance.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="outline"
                    size="sm"
                    className="text-xs"
                    onClick={() => handleSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
              <TabsContent value="digital" className="flex flex-wrap gap-2 mt-0">
                {suggestions.digital.map((suggestion, index) => (
                  <Button
                    key={index}
                    variant="outline"
                    size="sm"
                    className="text-xs"
                    onClick={() => handleSuggestionClick(suggestion)}
                  >
                    {suggestion}
                  </Button>
                ))}
              </TabsContent>
            </Tabs>
          </div>
        )}
        <div className="flex w-full items-end gap-2">
          <Textarea
            placeholder="Type your message..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            className="min-h-[80px] border-primary/20 focus-visible:ring-primary/30"
          />
          <div className="flex flex-col gap-2">
            <Button variant="outline" size="icon" disabled={isLoading} className="border-primary/20 hover:bg-primary/5">
              <Paperclip className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="icon" disabled={isLoading} className="border-primary/20 hover:bg-primary/5">
              <Smile className="h-4 w-4" />
            </Button>
            <Button
              size="icon"
              onClick={handleSend}
              disabled={isLoading || !input.trim()}
              className="bg-primary hover:bg-primary/90"
            >
              <Send className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardFooter>
    </Card>
  )
}

