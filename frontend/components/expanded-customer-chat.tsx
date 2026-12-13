"use client"

import type React from "react"

import { useState, useRef, useEffect } from "react"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import {
  Brain,
  Send,
  Paperclip,
  Smile,
  ChevronDown,
  ChevronUp,
  Search,
  Clock,
  FileText,
  HelpCircle,
  MessageSquare,
  Mail,
} from "lucide-react"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command"

type Message = {
  id: string
  role: "user" | "assistant"
  content: string
  timestamp: Date
}

export default function ExpandedCustomerChat() {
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
  const [showSuggestions, setShowSuggestions] = useState(true)
  const [activeCategory, setActiveCategory] = useState("general")
  const [searchQuery, setSearchQuery] = useState("")
  const [selectedTopic, setSelectedTopic] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Expanded suggestions with 100+ options across categories
  const suggestions = {
    general: [
      "What services does Company offer?",
      "How can I get a status update on my project?",
      "I'd like to request a new feature",
      "Connect me with a consultant",
      "What are your office hours?",
      "How can I schedule a meeting?",
      "Do you offer virtual consultations?",
      "What is your response time for inquiries?",
      "How do I become a client?",
      "What industries do you specialize in?",
      "Can you provide client references?",
      "What is your company history?",
      "How many employees does Company have?",
      "Where are your offices located?",
      "What makes Company different from competitors?",
      "Do you have any case studies I can review?",
      "What certifications do your consultants have?",
      "How do you ensure quality of service?",
      "What is your client retention rate?",
      "How do you handle confidential information?",
    ],
    tax: [
      "Tell me about your tax services",
      "How can you help with my tax return?",
      "What's your approach to international tax?",
      "Do you offer VAT advisory services?",
      "Can you help with tax compliance?",
      "What tax planning strategies do you recommend?",
      "How do you handle tax audits?",
      "What's your experience with transfer pricing?",
      "Can you help with tax dispute resolution?",
      "Do you offer tax technology solutions?",
      "How do you stay current with tax law changes?",
      "What tax credits and incentives should I know about?",
      "Can you help with expatriate tax issues?",
      "What's your approach to estate tax planning?",
      "Do you offer tax services for startups?",
      "How do you handle cross-border tax issues?",
      "Can you help with indirect tax compliance?",
      "What's your experience with tax due diligence?",
      "Do you offer tax training for our team?",
      "How do you approach tax risk management?",
    ],
    trade: [
      "What international trade services do you offer?",
      "How can you help with export controls?",
      "Tell me about customs compliance",
      "Do you offer supply chain optimization?",
      "Can you help with trade agreements?",
      "How do you handle customs valuation issues?",
      "What's your approach to origin determination?",
      "Can you help with tariff classification?",
      "Do you offer trade data analytics?",
      "How do you handle trade compliance audits?",
      "Can you help with free trade agreement qualification?",
      "What's your experience with customs special procedures?",
      "Do you offer trade compliance training?",
      "How do you stay current with trade regulations?",
      "Can you help with import/export documentation?",
      "What's your approach to trade risk management?",
      "Do you offer duty drawback services?",
      "Can you help with trade sanctions compliance?",
      "What technology solutions do you offer for trade?",
      "How do you handle trade disputes?",
    ],
    sustainability: [
      "What ESG services do you provide?",
      "How can you help with CSRD compliance?",
      "Tell me about carbon footprint calculation",
      "What's your approach to sustainability reporting?",
      "Can you help with ESG strategy development?",
      "How do you handle double materiality assessments?",
      "What's your experience with SFDR compliance?",
      "Can you help with climate transition planning?",
      "Do you offer ESG due diligence services?",
      "How do you approach biodiversity impact assessment?",
      "Can you help with sustainable supply chain management?",
      "What's your experience with green finance?",
      "Do you offer ESG training programs?",
      "How do you stay current with ESG regulations?",
      "Can you help with ESG data management?",
      "What's your approach to ESG risk management?",
      "Do you offer circular economy consulting?",
      "Can you help with sustainability certifications?",
      "What technology solutions do you offer for ESG?",
      "How do you handle ESG assurance?",
    ],
    digital: [
      "What digital transformation services do you offer?",
      "How can you help with ERP implementation?",
      "Tell me about your data analytics capabilities",
      "What's your approach to cybersecurity?",
      "Can you help with cloud migration?",
      "How do you handle IT strategy development?",
      "What's your experience with RPA implementation?",
      "Can you help with digital process optimization?",
      "Do you offer CRM implementation services?",
      "How do you approach IT due diligence?",
      "Can you help with technology selection?",
      "What's your experience with AI implementation?",
      "Do you offer digital training programs?",
      "How do you stay current with technology trends?",
      "Can you help with IT governance?",
      "What's your approach to digital risk management?",
      "Do you offer managed IT services?",
      "Can you help with IT compliance?",
      "What technology partnerships do you have?",
      "How do you handle digital project management?",
    ],
    risk: [
      "What risk advisory services do you offer?",
      "How can you help with internal audit?",
      "Tell me about your compliance services",
      "What's your approach to enterprise risk management?",
      "Can you help with fraud investigation?",
      "How do you handle regulatory compliance?",
      "What's your experience with SOX compliance?",
      "Can you help with third-party risk management?",
      "Do you offer business continuity planning?",
      "How do you approach risk assessments?",
      "Can you help with crisis management?",
      "What's your experience with operational risk?",
      "Do you offer risk training programs?",
      "How do you stay current with risk regulations?",
      "Can you help with data privacy compliance?",
      "What's your approach to financial risk management?",
      "Do you offer forensic accounting services?",
      "Can you help with anti-money laundering compliance?",
      "What technology solutions do you offer for risk?",
      "How do you handle risk reporting?",
    ],
  }

  // All suggestions flattened for search
  const allSuggestions = Object.values(suggestions).flat()

  // Filtered suggestions based on search query
  const filteredSuggestions = searchQuery
    ? allSuggestions.filter((suggestion) => suggestion.toLowerCase().includes(searchQuery.toLowerCase()))
    : []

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
          "Company offers a wide range of services including Tax Advisory, International Trade & Customs, Sustainability & ESG, Transfer Pricing, VAT Compliance, Digital Transformation, Risk Advisory, and Management Consulting. Would you like more information about any specific service?"
      }
      // Status updates
      else if (lowerInput.includes("status") || lowerInput.includes("update") || lowerInput.includes("progress")) {
        response =
          "I can help you get a status update on your project. To provide you with accurate information, could you please share your project ID or company name? Alternatively, I can connect you with your project manager."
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
          "Our Tax Advisory services include corporate tax planning, tax compliance, international tax structuring, and personal tax advice. Our experts can help optimize your tax position while ensuring full compliance with all relevant regulations. Would you like to speak with one of our tax advisors?"
      }
      // International trade related
      else if (
        lowerInput.includes("trade") ||
        lowerInput.includes("export") ||
        lowerInput.includes("import") ||
        lowerInput.includes("customs")
      ) {
        response =
          "Our International Trade & Customs team can help with customs compliance, export controls, trade agreements, supply chain optimization, and more. We help businesses navigate complex international regulations and optimize their global operations. Would you like more specific information about any of these areas?"
      }
      // Sustainability/ESG related
      else if (
        lowerInput.includes("esg") ||
        lowerInput.includes("sustainability") ||
        lowerInput.includes("csrd") ||
        lowerInput.includes("carbon")
      ) {
        response =
          "Our Sustainability & ESG services include CSRD compliance, carbon footprint calculation, sustainability strategy development, and ESG reporting. We help organizations meet regulatory requirements while creating long-term sustainable value. Would you like to learn more about how we can support your sustainability journey?"
      }
      // Digital transformation related
      else if (
        lowerInput.includes("digital") ||
        lowerInput.includes("technology") ||
        lowerInput.includes("transformation") ||
        lowerInput.includes("it")
      ) {
        response =
          "Our Digital Transformation services include IT strategy, ERP implementation, data analytics, cybersecurity, cloud migration, and more. We help organizations leverage technology to drive efficiency, innovation, and growth. Would you like to learn more about our digital capabilities?"
      }
      // Risk advisory related
      else if (
        lowerInput.includes("risk") ||
        lowerInput.includes("compliance") ||
        lowerInput.includes("audit") ||
        lowerInput.includes("governance")
      ) {
        response =
          "Our Risk Advisory services include enterprise risk management, internal audit, compliance, fraud investigation, and more. We help organizations identify, assess, and mitigate risks while strengthening governance and controls. Would you like to learn more about our risk management approach?"
      }
      // Connect with consultant
      else if (
        lowerInput.includes("consultant") ||
        lowerInput.includes("speak") ||
        lowerInput.includes("talk") ||
        lowerInput.includes("connect")
      ) {
        response =
          "I'd be happy to connect you with one of our consultants. Could you please specify which service area you're interested in (Tax, International Trade, Sustainability, etc.)? I'll arrange for the right expert to contact you. You can also reach our PMO support team at user@example.com"
      }
      // Default response
      else {
        response =
          "Thank you for your question. I'd be happy to help with that. Could you provide a bit more context or specify which of our services you're interested in? I can provide information on Tax Advisory, International Trade & Customs, Sustainability & ESG, Digital Transformation, Risk Advisory, and more."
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

  const handleTopicSelect = (topic: string) => {
    setSelectedTopic(topic)
    setInput(`Tell me about ${topic}`)
    setShowSuggestions(false)
  }

  return (
    <Card className="w-full h-[calc(100vh-12rem)]">
      <CardHeader>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <CardTitle>Company Customer Support</CardTitle>
            <CardDescription>Ask questions about our services, request updates, or share feedback</CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm">
              <Clock className="mr-2 h-4 w-4" />
              Chat History
            </Button>
            <Button variant="outline" size="sm">
              <Mail className="mr-2 h-4 w-4" />
              Contact PMO
            </Button>
            <Button size="sm">
              <MessageSquare className="mr-2 h-4 w-4" />
              New Chat
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex-1 overflow-hidden">
        <div className="h-[calc(100vh-24rem)] overflow-y-auto pr-4">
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
      <CardFooter className="flex flex-col space-y-4">
        {showSuggestions && (
          <div className="w-full">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-medium">Suggested questions</span>
              <div className="flex items-center gap-2">
                <div className="relative w-[200px]">
                  <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                  <Input
                    type="search"
                    placeholder="Search suggestions..."
                    className="pl-8 h-9"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                </div>
                <Button variant="ghost" size="sm" onClick={() => setShowSuggestions(!showSuggestions)}>
                  {showSuggestions ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </Button>
              </div>
            </div>

            {searchQuery ? (
              <div className="mb-2">
                <h4 className="text-xs font-medium mb-2">Search Results</h4>
                <div className="flex flex-wrap gap-2 mt-0">
                  {filteredSuggestions.slice(0, 10).map((suggestion, index) => (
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
                  {filteredSuggestions.length === 0 && (
                    <p className="text-xs text-muted-foreground">No suggestions found. Try a different search term.</p>
                  )}
                </div>
              </div>
            ) : (
              <Tabs defaultValue="general" onValueChange={setActiveCategory}>
                <TabsList className="mb-2">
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
                  <TabsTrigger value="digital" className="text-xs">
                    Digital
                  </TabsTrigger>
                  <TabsTrigger value="risk" className="text-xs">
                    Risk
                  </TabsTrigger>
                </TabsList>
                <TabsContent value="general" className="flex flex-wrap gap-2 mt-0">
                  {suggestions.general.slice(0, 10).map((suggestion, index) => (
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
                  {suggestions.general.length > 10 && (
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button variant="outline" size="sm" className="text-xs">
                          +{suggestions.general.length - 10} more
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-[300px] p-0" align="start">
                        <Command>
                          <CommandInput placeholder="Search suggestions..." />
                          <CommandList>
                            <CommandEmpty>No suggestions found.</CommandEmpty>
                            <CommandGroup>
                              {suggestions.general.slice(10).map((suggestion, index) => (
                                <CommandItem
                                  key={index}
                                  onSelect={() => handleSuggestionClick(suggestion)}
                                  className="text-xs"
                                >
                                  {suggestion}
                                </CommandItem>
                              ))}
                            </CommandGroup>
                          </CommandList>
                        </Command>
                      </PopoverContent>
                    </Popover>
                  )}
                </TabsContent>
                <TabsContent value="tax" className="flex flex-wrap gap-2 mt-0">
                  {suggestions.tax.slice(0, 10).map((suggestion, index) => (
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
                  {suggestions.tax.length > 10 && (
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button variant="outline" size="sm" className="text-xs">
                          +{suggestions.tax.length - 10} more
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-[300px] p-0" align="start">
                        <Command>
                          <CommandInput placeholder="Search suggestions..." />
                          <CommandList>
                            <CommandEmpty>No suggestions found.</CommandEmpty>
                            <CommandGroup>
                              {suggestions.tax.slice(10).map((suggestion, index) => (
                                <CommandItem
                                  key={index}
                                  onSelect={() => handleSuggestionClick(suggestion)}
                                  className="text-xs"
                                >
                                  {suggestion}
                                </CommandItem>
                              ))}
                            </CommandGroup>
                          </CommandList>
                        </Command>
                      </PopoverContent>
                    </Popover>
                  )}
                </TabsContent>
                <TabsContent value="trade" className="flex flex-wrap gap-2 mt-0">
                  {suggestions.trade.slice(0, 10).map((suggestion, index) => (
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
                  {suggestions.trade.length > 10 && (
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button variant="outline" size="sm" className="text-xs">
                          +{suggestions.trade.length - 10} more
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-[300px] p-0" align="start">
                        <Command>
                          <CommandInput placeholder="Search suggestions..." />
                          <CommandList>
                            <CommandEmpty>No suggestions found.</CommandEmpty>
                            <CommandGroup>
                              {suggestions.trade.slice(10).map((suggestion, index) => (
                                <CommandItem
                                  key={index}
                                  onSelect={() => handleSuggestionClick(suggestion)}
                                  className="text-xs"
                                >
                                  {suggestion}
                                </CommandItem>
                              ))}
                            </CommandGroup>
                          </CommandList>
                        </Command>
                      </PopoverContent>
                    </Popover>
                  )}
                </TabsContent>
                <TabsContent value="sustainability" className="flex flex-wrap gap-2 mt-0">
                  {suggestions.sustainability.slice(0, 10).map((suggestion, index) => (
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
                  {suggestions.sustainability.length > 10 && (
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button variant="outline" size="sm" className="text-xs">
                          +{suggestions.sustainability.length - 10} more
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-[300px] p-0" align="start">
                        <Command>
                          <CommandInput placeholder="Search suggestions..." />
                          <CommandList>
                            <CommandEmpty>No suggestions found.</CommandEmpty>
                            <CommandGroup>
                              {suggestions.sustainability.slice(10).map((suggestion, index) => (
                                <CommandItem
                                  key={index}
                                  onSelect={() => handleSuggestionClick(suggestion)}
                                  className="text-xs"
                                >
                                  {suggestion}
                                </CommandItem>
                              ))}
                            </CommandGroup>
                          </CommandList>
                        </Command>
                      </PopoverContent>
                    </Popover>
                  )}
                </TabsContent>
                <TabsContent value="digital" className="flex flex-wrap gap-2 mt-0">
                  {suggestions.digital.slice(0, 10).map((suggestion, index) => (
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
                  {suggestions.digital.length > 10 && (
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button variant="outline" size="sm" className="text-xs">
                          +{suggestions.digital.length - 10} more
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-[300px] p-0" align="start">
                        <Command>
                          <CommandInput placeholder="Search suggestions..." />
                          <CommandList>
                            <CommandEmpty>No suggestions found.</CommandEmpty>
                            <CommandGroup>
                              {suggestions.digital.slice(10).map((suggestion, index) => (
                                <CommandItem
                                  key={index}
                                  onSelect={() => handleSuggestionClick(suggestion)}
                                  className="text-xs"
                                >
                                  {suggestion}
                                </CommandItem>
                              ))}
                            </CommandGroup>
                          </CommandList>
                        </Command>
                      </PopoverContent>
                    </Popover>
                  )}
                </TabsContent>
                <TabsContent value="risk" className="flex flex-wrap gap-2 mt-0">
                  {suggestions.risk.slice(0, 10).map((suggestion, index) => (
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
                  {suggestions.risk.length > 10 && (
                    <Popover>
                      <PopoverTrigger asChild>
                        <Button variant="outline" size="sm" className="text-xs">
                          +{suggestions.risk.length - 10} more
                        </Button>
                      </PopoverTrigger>
                      <PopoverContent className="w-[300px] p-0" align="start">
                        <Command>
                          <CommandInput placeholder="Search suggestions..." />
                          <CommandList>
                            <CommandEmpty>No suggestions found.</CommandEmpty>
                            <CommandGroup>
                              {suggestions.risk.slice(10).map((suggestion, index) => (
                                <CommandItem
                                  key={index}
                                  onSelect={() => handleSuggestionClick(suggestion)}
                                  className="text-xs"
                                >
                                  {suggestion}
                                </CommandItem>
                              ))}
                            </CommandGroup>
                          </CommandList>
                        </Command>
                      </PopoverContent>
                    </Popover>
                  )}
                </TabsContent>
              </Tabs>
            )}

            <div className="mt-4">
              <h4 className="text-xs font-medium mb-2">Popular Topics</h4>
              <div className="flex flex-wrap gap-2">
                <Badge
                  variant="outline"
                  className={`cursor-pointer hover:bg-primary/10 ${selectedTopic === "CSRD compliance" ? "bg-primary/10" : ""}`}
                  onClick={() => handleTopicSelect("CSRD compliance")}
                >
                  CSRD compliance
                </Badge>
                <Badge
                  variant="outline"
                  className={`cursor-pointer hover:bg-primary/10 ${selectedTopic === "Export controls" ? "bg-primary/10" : ""}`}
                  onClick={() => handleTopicSelect("Export controls")}
                >
                  Export controls
                </Badge>
                <Badge
                  variant="outline"
                  className={`cursor-pointer hover:bg-primary/10 ${selectedTopic === "Tax planning" ? "bg-primary/10" : ""}`}
                  onClick={() => handleTopicSelect("Tax planning")}
                >
                  Tax planning
                </Badge>
                <Badge
                  variant="outline"
                  className={`cursor-pointer hover:bg-primary/10 ${selectedTopic === "Digital transformation" ? "bg-primary/10" : ""}`}
                  onClick={() => handleTopicSelect("Digital transformation")}
                >
                  Digital transformation
                </Badge>
                <Badge
                  variant="outline"
                  className={`cursor-pointer hover:bg-primary/10 ${selectedTopic === "Risk management" ? "bg-primary/10" : ""}`}
                  onClick={() => handleTopicSelect("Risk management")}
                >
                  Risk management
                </Badge>
              </div>
            </div>
          </div>
        )}
        <div className="flex w-full items-end gap-2">
          <Textarea
            placeholder="Type your message..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            className="min-h-[80px]"
          />
          <div className="flex flex-col gap-2">
            <Button variant="outline" size="icon" disabled={isLoading}>
              <Paperclip className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="icon" disabled={isLoading}>
              <Smile className="h-4 w-4" />
            </Button>
            <Button size="icon" onClick={handleSend} disabled={isLoading || !input.trim()}>
              <Send className="h-4 w-4" />
            </Button>
          </div>
        </div>
        <div className="flex items-center justify-between text-xs text-muted-foreground mt-2">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-3 w-3" />
            <span>
              Need help? Contact{" "}
              <a href="mailto:user@example.com" className="underline">
                user@example.com
              </a>
            </span>
          </div>
          <div className="flex items-center gap-2">
            <FileText className="h-3 w-3" />
            <a href="#" className="underline">
              View chat history
            </a>
          </div>
        </div>
      </CardFooter>
    </Card>
  )
}

