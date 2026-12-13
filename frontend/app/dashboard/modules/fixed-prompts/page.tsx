"use client";
export const dynamic = "force-static";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useUser } from "@clerk/nextjs";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Brain,
  Building,
  Copy,
  FileText,
  Search,
  Sparkles,
  Trash2,
  TrendingUp,
  Users,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "@/contexts/auth-context";
import { useToast } from "@/hooks/use-toast";
import { fixedPrompts, type FixedPrompt } from "@/lib/fixed-prompts-data";
import { addRecentPrompt } from "@/lib/recent-prompts";
import { deletePrompt, getSavedPrompts } from "@/lib/prompt-library";

const BLUE = "#2A8FBD";
const blueBg = "bg-[#2A8FBD]";
const blueFg = "text-[#2A8FBD]";
const blueHover = "hover:bg-[#2A8FBD]/90";
const blueRing = "focus-visible:ring-[#2A8FBD]";

const categories = [
  { id: "ALL", name: "ALL PROMPTS", icon: BookOpen },
  { id: "COMPLIANCE", name: "COMPLIANCE", icon: AlertTriangle },
  { id: "TAX PLANNING", name: "TAX PLANNING", icon: TrendingUp },
  { id: "REPORTING", name: "REPORTING", icon: FileText },
  { id: "CORPORATE TAX", name: "CORPORATE TAX", icon: Building },
  { id: "ADVISORY", name: "ADVISORY", icon: Users },
] as const;

function toLibraryPrompt(prompt: FixedPrompt): FixedPrompt {
  return prompt;
}

export default function FixedPromptsPage() {
  const router = useRouter();
  const { toast } = useToast();
  const { user: clerkUser } = useUser();
  const { user: authUser } = useAuth();
  const effectiveUserId = clerkUser?.id ?? authUser?.id ?? null;
  const [searchTerm, setSearchTerm] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("ALL");
  const [userPrompts, setUserPrompts] = useState<FixedPrompt[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  const loadUserPrompts = async () => {
    if (!effectiveUserId) {
      setUserPrompts([]);
      return;
    }

    setIsLoading(true);
    try {
      const saved = await getSavedPrompts(effectiveUserId);
      setUserPrompts(
        saved.map((prompt) =>
          toLibraryPrompt({
            id: prompt.id,
            title: prompt.title,
            description: prompt.description,
            category: prompt.category,
            tags: prompt.tags,
            prompt: prompt.prompt,
          }),
        ),
      );
    } catch (error) {
      toast({
        title: "Prompt library unavailable",
        description: error instanceof Error ? error.message : "Saved prompts could not be loaded.",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadUserPrompts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveUserId]);

  const allPrompts = useMemo(() => [...userPrompts, ...fixedPrompts], [userPrompts]);

  const filteredPrompts = useMemo(() => {
    const query = searchTerm.trim().toLowerCase();
    return allPrompts.filter((prompt) => {
      const matchesSearch =
        !query ||
        prompt.title.toLowerCase().includes(query) ||
        prompt.description.toLowerCase().includes(query) ||
        prompt.tags.some((tag) => tag.toLowerCase().includes(query));
      const matchesCategory = selectedCategory === "ALL" || prompt.category === selectedCategory;
      return matchesSearch && matchesCategory;
    });
  }, [allPrompts, searchTerm, selectedCategory]);

  const executePrompt = (prompt: FixedPrompt) => {
    addRecentPrompt(prompt.id);
    router.push(
      `/dashboard/modules/company-brain?promptId=${encodeURIComponent(prompt.id)}&prompt=${encodeURIComponent(
        prompt.prompt,
      )}`,
    );
  };

  const copyPrompt = (prompt: string) => {
    void navigator.clipboard?.writeText(prompt);
  };

  const handleDeletePrompt = async (promptId: string) => {
    if (!effectiveUserId) return;
    try {
      await deletePrompt(promptId, effectiveUserId);
      setUserPrompts((items) => items.filter((item) => item.id !== promptId));
    } catch (error) {
      toast({
        title: "Delete failed",
        description: error instanceof Error ? error.message : "The prompt could not be deleted.",
        variant: "destructive",
      });
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b bg-card">
        <div className="container mx-auto flex flex-col gap-4 px-6 py-5">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div className="flex items-center gap-3">
              <div className="rounded-2xl bg-sky-100 p-3 text-sky-700">
                <BookOpen className="h-6 w-6" />
              </div>
              <div>
                <h1 className="text-2xl font-semibold">Prompt Library</h1>
                <p className="text-sm text-muted-foreground">Curated and saved tax prompts for recurring advisory work.</p>
              </div>
            </div>
            <Button className={`${blueBg} text-white ${blueHover}`} asChild>
              <Link href="/dashboard/modules/prompt-generator">
                <Sparkles className="mr-2 h-4 w-4" />
                Prompt Generator
              </Link>
            </Button>
          </div>
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <Button variant="outline" size="sm" className={blueFg} onClick={() => router.push("/dashboard/modules/company-brain")}>
              <ArrowLeft className="mr-2 h-4 w-4" />
              Back to Company Brain
            </Button>
            <div className="relative w-full md:w-96">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                className={`pl-10 ${blueRing}`}
                placeholder="Search prompts by title, description, or tags..."
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
              />
            </div>
          </div>
        </div>
      </header>

      <main className="container mx-auto space-y-8 px-6 py-8">
        <Tabs value={selectedCategory} onValueChange={setSelectedCategory}>
          <TabsList className="grid w-full grid-cols-2 gap-2 rounded-2xl border border-border/70 bg-muted/20 p-2 md:grid-cols-6">
            {categories.map((category) => {
              const Icon = category.icon;
              return (
                <TabsTrigger
                  key={category.id}
                  value={category.id}
                  className="flex items-center gap-2 rounded-xl border border-transparent bg-transparent data-[state=active]:border-[#2A8FBD] data-[state=active]:bg-white data-[state=active]:text-[#2A8FBD] data-[state=active]:shadow-sm focus-visible:ring-0"
                >
                  <Icon className="h-4 w-4" />
                  <span className="hidden sm:inline">{category.name}</span>
                </TabsTrigger>
              );
            })}
          </TabsList>
        </Tabs>

        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <p className="text-sm text-muted-foreground">
            {isLoading ? "Loading saved prompts..." : `Showing ${filteredPrompts.length} of ${allPrompts.length} prompts`}
          </p>
          <Button variant="outline" size="sm" className={blueFg} onClick={() => void loadUserPrompts()}>
            Refresh saved prompts
          </Button>
        </div>

        <section className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          {filteredPrompts.map((prompt) => {
            const isUserPrompt = userPrompts.some((item) => item.id === prompt.id);
            return (
              <Card key={prompt.id} className="border border-border/70 bg-white/90 shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-lg">
                <CardHeader className="space-y-3">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 flex-1 space-y-1">
                      <CardTitle className="text-lg leading-tight">{prompt.title}</CardTitle>
                      <CardDescription>{prompt.description}</CardDescription>
                    </div>
                    <Badge variant="secondary" className="shrink-0 capitalize rounded-full px-3 py-1 text-white" style={{ backgroundColor: BLUE }}>
                      {prompt.category}
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="flex flex-wrap gap-1">
                    {prompt.tags.map((tag) => (
                      <Badge key={tag} variant="outline" className="border-[#2A8FBD]/40 text-xs text-[#2A8FBD]">
                        {tag}
                      </Badge>
                    ))}
                  </div>
                </CardContent>
                <CardFooter className="flex flex-wrap gap-2">
                  <Button size="sm" className={`flex-1 ${blueBg} text-white ${blueHover}`} onClick={() => executePrompt(prompt)}>
                    <Brain className="mr-2 h-4 w-4" />
                    Execute
                  </Button>
                  <Dialog>
                    <DialogTrigger asChild>
                      <Button size="sm" variant="outline" className={blueFg}>
                        <FileText className="mr-2 h-4 w-4" />
                        Preview
                      </Button>
                    </DialogTrigger>
                    <DialogContent className="max-h-[80vh] max-w-4xl overflow-y-auto">
                      <DialogHeader>
                        <DialogTitle>{prompt.title}</DialogTitle>
                        <DialogDescription>{prompt.description}</DialogDescription>
                      </DialogHeader>
                      <div className="rounded-lg border bg-card p-4 text-sm whitespace-pre-wrap">{prompt.prompt}</div>
                      <Button className={`${blueBg} text-white ${blueHover}`} onClick={() => executePrompt(prompt)}>
                        <Brain className="mr-2 h-4 w-4" />
                        Execute in Company Brain
                      </Button>
                    </DialogContent>
                  </Dialog>
                  <Button size="sm" variant="outline" className={blueFg} onClick={() => copyPrompt(prompt.prompt)} aria-label="Copy prompt">
                    <Copy className="h-4 w-4" />
                  </Button>
                  {isUserPrompt ? (
                    <Button size="sm" variant="outline" className="text-muted-foreground" onClick={() => void handleDeletePrompt(prompt.id)} aria-label="Delete prompt">
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  ) : null}
                </CardFooter>
              </Card>
            );
          })}

          {filteredPrompts.length === 0 ? (
            <div className="col-span-full rounded-lg border border-dashed border-border/70 py-12 text-center">
              <FileText className="mx-auto mb-4 h-12 w-12 text-muted-foreground" />
              <h3 className="text-lg font-semibold">No prompts found</h3>
              <p className="text-muted-foreground">Try adjusting your search or filters.</p>
            </div>
          ) : null}
        </section>
      </main>
    </div>
  );
}
