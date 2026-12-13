"use client"

import { useMemo, useState } from "react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue
} from "@/components/ui/select"
import {
  Presentation,
  Loader2,
  CheckCircle2,
  AlertCircle,
  ListChecks,
  FlagTriangleRight,
  Hammer,
  ClipboardList,
  ClipboardCheck,
  FileText,
  Download,
  Eye
} from "lucide-react"

import { useToast } from "@/hooks/use-toast"

import {
  type PPTGenerateRequest,
  type SkyworkStylePlan,
  type PlanMilestone,
  type PlanTask,
  type PlanningResponse,
  planPowerPoint,
  downloadPowerPoint,
  downloadBlob,
} from "@/lib/ppt-service"


interface PowerPointGeneratorProps {
  defaultMessage?: string
  domain?: string
  chatHistory?: Array<{ role: string; content: string }>
}

export function PowerPointGenerator({
  defaultMessage = "",
  domain = "Tax",
  chatHistory = []
}: PowerPointGeneratorProps) {
  const [open, setOpen] = useState(false)
  const [message, setMessage] = useState(defaultMessage)
  const [title, setTitle] = useState("")
  const [subtitle, setSubtitle] = useState("")
  const [selectedDomain, setSelectedDomain] = useState(domain)

  const [isPlanning, setIsPlanning] = useState(false)
  const [status, setStatus] = useState<"idle" | "planning" | "ready" | "error">("idle")
  const [planPresentationMode, setPlanPresentationMode] = useState(false)

  const [plan, setPlan] = useState<SkyworkStylePlan | null>(null)
  const [agentTrace, setAgentTrace] = useState<PlanningResponse["agent_trace"]>([])

  const { toast } = useToast()

  console.log("[PowerPointGenerator] Render state:", { status })

  const handlePlan = async () => {
    if (!message.trim()) {
      toast({
        title: "Message required",
        description: "Please describe the presentation you want to create.",
        variant: "destructive",
      })
      return
    }

    setIsPlanning(true)
    setStatus("planning")
    try {
      const req: PPTGenerateRequest = {
        message: message.trim(),
        title: title.trim() || undefined,
        subtitle: subtitle.trim() || undefined,
        domain: selectedDomain,
        history: chatHistory,
      }
      const resp = await planPowerPoint(req)
      setPlan(resp.plan)
      setAgentTrace(resp.agent_trace || [])
      setStatus("ready")
      toast({
        title: "Plan created",
        description: "Review and edit the plan before generating slides.",
      })
    } catch (e: any) {
      setStatus("error")
      toast({
        title: "Planning failed",
        description: e?.message ?? "Unable to create plan",
        variant: "destructive",
      })
    } finally {
      setIsPlanning(false)
    }
  }

  // ---- Editing helpers ----
  const updateObjective = (value: string) =>
    setPlan(p => p ? { ...p, objective: value } : p)

  const updateArrayField = (key: "assumptions" | "constraints" | "phases") => (index: number, value: string) =>
    setPlan(p => {
      if (!p) return p
      const arr = [...(p as any)[key]]
      arr[index] = value
      return { ...p, [key]: arr }
    })

  const addArrayItem = (key: "assumptions" | "constraints" | "phases") =>
    setPlan(p => p ? { ...p, [key]: [...(p as any)[key], ""] } : p)

  const removeArrayItem = (key: "assumptions" | "constraints" | "phases") => (index: number) =>
    setPlan(p => {
      if (!p) return p
      const arr = [...(p as any)[key]]
      arr.splice(index, 1)
      return { ...p, [key]: arr }
    })

  const updateMilestone = (idx: number, patch: Partial<PlanMilestone>) =>
    setPlan(p => {
      if (!p) return p
      const list = [...p.milestones]
      list[idx] = { ...list[idx], ...patch }
      return { ...p, milestones: list }
    })

  const addMilestone = () =>
    setPlan(p => p ? {
      ...p,
      milestones: [...p.milestones, {
        id: `M${p.milestones.length + 1}`,
        name: "New Milestone",
        success_criteria: [],
        artifacts_expected: []
      }]
    } : p)

  const removeMilestone = (idx: number) =>
    setPlan(p => {
      if (!p) return p
      const list = [...p.milestones]
      list.splice(idx, 1)
      return { ...p, milestones: list }
    })

  const updateMilestoneArray =
    (idx: number, key: "success_criteria" | "artifacts_expected") =>
      (i: number, value: string) =>
        setPlan(p => {
          if (!p) return p
          const list = [...p.milestones]
          const arr = [...(list[idx] as any)[key]]
          arr[i] = value
            ; (list[idx] as any)[key] = arr
          return { ...p, milestones: list }
        })

  const addMilestoneArrayItem =
    (idx: number, key: "success_criteria" | "artifacts_expected") =>
      setPlan(p => {
        if (!p) return p
        const list = [...p.milestones]
        const arr = [...(list[idx] as any)[key]]
        arr.push("")
          ; (list[idx] as any)[key] = arr
        return { ...p, milestones: list }
      })

  const removeMilestoneArrayItem =
    (idx: number, key: "success_criteria" | "artifacts_expected") =>
      (i: number) =>
        setPlan(p => {
          if (!p) return p
          const list = [...p.milestones]
          const arr = [...(list[idx] as any)[key]]
          arr.splice(i, 1)
            ; (list[idx] as any)[key] = arr
          return { ...p, milestones: list }
        })

  const updateTask = (idx: number, patch: Partial<PlanTask>) =>
    setPlan(p => {
      if (!p) return p
      const list = [...p.tasks]
      list[idx] = { ...list[idx], ...patch }
      return { ...p, tasks: list }
    })

  const addTask = () =>
    setPlan(p => p ? {
      ...p,
      tasks: [...p.tasks, {
        id: `T${p.tasks.length + 1}`,
        name: "New Task",
        owner: "planner",
        description: "",
        inputs: {},
        outputs: {},
        tools: [],
        produces_artifacts: [],
        depends_on: [],
        acceptance_tests: [],
      }]
    } : p)

  const removeTask = (idx: number) =>
    setPlan(p => {
      if (!p) return p
      const list = [...p.tasks]
      list.splice(idx, 1)
      return { ...p, tasks: list }
    })

  // Optional: serialize edited plan for your next steps (preview/generate)
  const planJson = useMemo(() => plan ? JSON.stringify(plan, null, 2) : "", [plan])





  // Example “Download” using your existing /download path; you’ll likely wire a preview step first.
  const handleDownloadQuick = async () => {
    // This just demonstrates calling your existing download; in an agentic flow
    // you would POST the edited plan to a /agentic/preview endpoint first.
    const req: PPTGenerateRequest = {
      message: message.trim(),
      title: title.trim() || undefined,
      subtitle: subtitle.trim() || undefined,
      domain: selectedDomain,
      history: chatHistory,
    }
    const blob = await downloadPowerPoint(req)
    const filename = `COMPANY_Presentation_${new Date().toISOString().split("T")[0]}.pptx`
    downloadBlob(blob, filename)
  }



  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" className="gap-2">
          <Presentation className="h-4 w-4" />
          PowerPoint Generator
        </Button>
      </DialogTrigger>

      <DialogContent className="max-w-[900px]">
        <DialogHeader>
          <DialogTitle>Agentic Planning</DialogTitle>
          <DialogDescription>
            Create a long-horizon plan before generating slides. Edit anything below.
          </DialogDescription>
        </DialogHeader>

        {/* Request form */}
        <div className="grid gap-4 py-4">
          <div className="grid gap-2">
            <Label htmlFor="message">Presentation Brief *</Label>
            <Textarea
              id="message"
              placeholder="E.g., Tax Compliance Best Practices with sections on VAT, CIT, Transfer Pricing…"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              rows={4}
              disabled={isPlanning}
            />
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div className="grid gap-2">
              <Label htmlFor="title">Title (optional)</Label>
              <Input
                id="title"
                placeholder="Auto-generated if empty"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                disabled={isPlanning}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="subtitle">Subtitle (optional)</Label>
              <Input
                id="subtitle"
                placeholder="Auto-generated if empty"
                value={subtitle}
                onChange={(e) => setSubtitle(e.target.value)}
                disabled={isPlanning}
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="domain">Domain</Label>
              <Select value={selectedDomain} onValueChange={setSelectedDomain} disabled={isPlanning}>
                <SelectTrigger id="domain">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Tax">Tax</SelectItem>
                  <SelectItem value="ESG">ESG</SelectItem>
                  <SelectItem value="Trade">Trade</SelectItem>
                  <SelectItem value="PMO">PMO</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex gap-2">
            <Button onClick={handlePlan} disabled={isPlanning || !message.trim()} className="gap-2">
              {isPlanning ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Planning…
                </>
              ) : (
                <>
                  <ListChecks className="h-4 w-4" />
                  Create Plan
                </>
              )}
            </Button>
          </div>

          {/* Status banners */}
          {status === "ready" && (
            <div className="flex items-center gap-2 p-3 bg-green-50 dark:bg-green-900/20 rounded-md border border-green-200 dark:border-green-800">
              <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" />
              <div className="text-sm">
                Plan ready — review and edit below. When satisfied, proceed to preview / generate in your next step.
              </div>
            </div>
          )}
          {status === "error" && (
            <div className="flex items-center gap-2 p-3 bg-red-50 dark:bg-red-900/20 rounded-md border border-red-200 dark:border-red-800">
              <AlertCircle className="h-5 w-5 text-red-600 dark:text-red-400" />
              <div className="text-sm">Planning failed. Please try again.</div>
            </div>
          )}

          {/* Editable Plan */}
          {plan && (
            <div className="space-y-6">
              {/* Objective */}
              <section>
                <div className="flex items-center gap-2 mb-2">
                  <FlagTriangleRight className="h-4 w-4" />
                  <h3 className="font-semibold">Objective</h3>
                </div>
                <Textarea
                  value={plan.objective}
                  onChange={(e) => updateObjective(e.target.value)}
                  rows={2}
                />
              </section>

              {/* Assumptions / Constraints / Phases */}
              <section className="grid md:grid-cols-3 gap-4">
                {(["assumptions", "constraints", "phases"] as const).map((key) => (
                  <div key={key} className="border rounded-md p-3">
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="font-medium capitalize">{key}</h4>
                      <Button size="sm" variant="outline" onClick={() => addArrayItem(key)}>
                        Add
                      </Button>
                    </div>
                    <div className="space-y-2">
                      {plan[key].map((item, idx) => (
                        <div key={idx} className="flex gap-2">
                          <Input
                            value={item}
                            onChange={(e) => updateArrayField(key)(idx, e.target.value)}
                          />
                          <Button
                            size="icon"
                            variant="ghost"
                            onClick={() => removeArrayItem(key)(idx)}
                            title="Remove"
                          >
                            ×
                          </Button>
                        </div>
                      ))}
                      {plan[key].length === 0 && (
                        <p className="text-sm text-muted-foreground">No items.</p>
                      )}
                    </div>
                  </div>
                ))}
              </section>

              {/* Milestones */}
              <section>
                <div className="flex items-center gap-2 mb-2">
                  <ClipboardCheck className="h-4 w-4" />
                  <h3 className="font-semibold">Milestones</h3>
                </div>
                <div className="space-y-3">
                  {plan.milestones.map((m, idx) => (
                    <div key={m.id} className="border rounded-md p-3 space-y-3">
                      <div className="flex items-center gap-2">
                        <Input
                          className="w-28"
                          value={m.id}
                          onChange={(e) => updateMilestone(idx, { id: e.target.value })}
                        />
                        <Input
                          className="flex-1"
                          placeholder="Milestone name"
                          value={m.name}
                          onChange={(e) => updateMilestone(idx, { name: e.target.value })}
                        />
                        <Input
                          className="w-36"
                          placeholder="ETA (hint)"
                          value={m.eta_hint ?? ""}
                          onChange={(e) => updateMilestone(idx, { eta_hint: e.target.value })}
                        />
                        <Button variant="ghost" size="icon" onClick={() => removeMilestone(idx)} title="Remove">
                          ×
                        </Button>
                      </div>

                      <div className="grid md:grid-cols-2 gap-3">
                        <div className="border rounded-md p-2">
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-sm font-medium">Success Criteria</span>
                            <Button size="sm" variant="outline" onClick={() => addMilestoneArrayItem(idx, "success_criteria")}>
                              Add
                            </Button>
                          </div>
                          <div className="space-y-2">
                            {(m.success_criteria || []).map((sc, i) => (
                              <div key={i} className="flex gap-2">
                                <Input
                                  value={sc}
                                  onChange={(e) => updateMilestoneArray(idx, "success_criteria")(i, e.target.value)}
                                />
                                <Button
                                  size="icon" variant="ghost"
                                  onClick={() => removeMilestoneArrayItem(idx, "success_criteria")(i)}
                                  title="Remove"
                                >
                                  ×
                                </Button>
                              </div>
                            ))}
                            {(!m.success_criteria || m.success_criteria.length === 0) && (
                              <p className="text-sm text-muted-foreground">No criteria.</p>
                            )}
                          </div>
                        </div>

                        <div className="border rounded-md p-2">
                          <div className="flex items-center justify-between mb-2">
                            <span className="text-sm font-medium">Artifacts Expected</span>
                            <Button size="sm" variant="outline" onClick={() => addMilestoneArrayItem(idx, "artifacts_expected")}>
                              Add
                            </Button>
                          </div>
                          <div className="space-y-2">
                            {(m.artifacts_expected || []).map((a, i) => (
                              <div key={i} className="flex gap-2">
                                <Input
                                  value={a}
                                  onChange={(e) => updateMilestoneArray(idx, "artifacts_expected")(i, e.target.value)}
                                />
                                <Button
                                  size="icon" variant="ghost"
                                  onClick={() => removeMilestoneArrayItem(idx, "artifacts_expected")(i)}
                                  title="Remove"
                                >
                                  ×
                                </Button>
                              </div>
                            ))}
                            {(!m.artifacts_expected || m.artifacts_expected.length === 0) && (
                              <p className="text-sm text-muted-foreground">No artifacts.</p>
                            )}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                  <Button variant="outline" onClick={addMilestone}>
                    Add Milestone
                  </Button>
                </div>
              </section>

              {/* Tasks */}
              <section>
                <div className="flex items-center gap-2 mb-2">
                  <Hammer className="h-4 w-4" />
                  <h3 className="font-semibold">Tasks</h3>
                </div>
                <div className="space-y-3">
                  {plan.tasks.map((t, idx) => (
                    <div key={t.id} className="border rounded-md p-3 space-y-3">
                      <div className="grid md:grid-cols-12 gap-2">
                        <Input
                          className="md:col-span-2"
                          value={t.id}
                          onChange={(e) => updateTask(idx, { id: e.target.value })}
                        />
                        <Input
                          className="md:col-span-6"
                          placeholder="Task name"
                          value={t.name}
                          onChange={(e) => updateTask(idx, { name: e.target.value })}
                        />
                        <Select
                          value={t.owner}
                          onValueChange={(v: any) => updateTask(idx, { owner: v })}
                        >
                          <SelectTrigger className="md:col-span-3">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="planner">planner</SelectItem>
                            <SelectItem value="clarifier">clarifier</SelectItem>
                            <SelectItem value="designer">designer</SelectItem>
                            <SelectItem value="html_generator">html_generator</SelectItem>
                            <SelectItem value="qa">qa</SelectItem>
                            <SelectItem value="renderer">renderer</SelectItem>
                          </SelectContent>
                        </Select>
                        <Button variant="ghost" size="icon" onClick={() => removeTask(idx)} title="Remove">
                          ×
                        </Button>
                      </div>

                      <Textarea
                        placeholder="Task description"
                        value={t.description}
                        onChange={(e) => updateTask(idx, { description: e.target.value })}
                        rows={2}
                      />

                      <div className="grid md:grid-cols-2 gap-3">
                        <Textarea
                          placeholder='Inputs (JSON)'
                          value={JSON.stringify(t.inputs ?? {}, null, 2)}
                          onChange={(e) => {
                            try {
                              const parsed = JSON.parse(e.target.value || "{}")
                              updateTask(idx, { inputs: parsed })
                            } catch { }
                          }}
                          rows={6}
                        />
                        <Textarea
                          placeholder='Outputs (JSON)'
                          value={JSON.stringify(t.outputs ?? {}, null, 2)}
                          onChange={(e) => {
                            try {
                              const parsed = JSON.parse(e.target.value || "{}")
                              updateTask(idx, { outputs: parsed })
                            } catch { }
                          }}
                          rows={6}
                        />
                      </div>

                      <div className="grid md:grid-cols-3 gap-3">
                        <Textarea
                          placeholder="Acceptances (one per line)"
                          value={(t.acceptance_tests || []).join("\n")}
                          onChange={(e) => updateTask(idx, { acceptance_tests: e.target.value.split("\n").filter(Boolean) })}
                          rows={4}
                        />
                        <Textarea
                          placeholder="Depends on (IDs, one per line)"
                          value={(t.depends_on || []).join("\n")}
                          onChange={(e) => updateTask(idx, { depends_on: e.target.value.split("\n").filter(Boolean) })}
                          rows={4}
                        />
                        <Textarea
                          placeholder="Produces artifacts (one per line)"
                          value={(t.produces_artifacts || []).join("\n")}
                          onChange={(e) => updateTask(idx, { produces_artifacts: e.target.value.split("\n").filter(Boolean) })}
                          rows={4}
                        />
                      </div>
                    </div>
                  ))}
                  <Button variant="outline" onClick={addTask}>
                    Add Task
                  </Button>
                </div>
              </section>

              {/* Clarifying Questions */}
              <section>
                <div className="flex items-center gap-2 mb-2">
                  <ClipboardList className="h-4 w-4" />
                  <h3 className="font-semibold">Clarifying Questions</h3>
                </div>
                {plan.clarifying_questions.length ? (
                  <ol className="list-decimal pl-5 space-y-2">
                    {plan.clarifying_questions.map((q, i) => (
                      <li key={i} className="text-sm">
                        {q}
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="text-sm text-muted-foreground">No questions provided.</p>
                )}
              </section>

              {/* Power user JSON view */}
              <section>
                <div className="flex items-center gap-2 mb-2">
                  <FileText className="h-4 w-4" />
                  <h3 className="font-semibold">Plan JSON (read-only preview)</h3>
                </div>
                <Textarea value={planJson} readOnly rows={12} className="font-mono text-xs" />
              </section>

              {/* Dual-use Workflow Actions */}
              <div className="flex flex-col gap-4 mt-6 pt-6 border-t">


                <div className="flex justify-end pt-2">
                  <Button variant="ghost" onClick={() => setOpen(false)}>
                    Close
                  </Button>
                </div>
              </div>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

