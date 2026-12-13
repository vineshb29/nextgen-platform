"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useUser } from "@clerk/nextjs";
import {
  ExternalLink,
  FileSearch,
  Loader2,
  Mic,
  PhoneCall,
  PhoneOff,
  Radio,
  ShieldCheck,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  exchangeTaxJarvisSdp,
  getTaxJarvisConfig,
  runTaxJarvisTool,
  type TaxJarvisConfig,
  type TaxJarvisSourceCard,
  type TaxJarvisToolResult,
} from "@/lib/taxjarvis";

type CallState = "idle" | "connecting" | "live" | "error";
type Speaker = "user" | "assistant" | "system";

type TranscriptEntry = {
  id: string;
  speaker: Speaker;
  text: string;
  timestamp: Date;
  live?: boolean;
};

type ToolActivity = {
  id: string;
  name: string;
  status: "running" | "completed" | "failed";
  detail: string;
};

type PendingFunctionCall = {
  callId: string;
  itemId: string;
  name: string;
  argumentsText: string;
};

type RealtimeEvent = {
  type?: string;
  event_id?: string;
  item_id?: string;
  call_id?: string;
  name?: string;
  delta?: string;
  arguments?: string | Record<string, unknown>;
  transcript?: string;
  text?: string;
  error?: {
    message?: string;
  };
  response?: {
    output?: Array<{
      type?: string;
      name?: string;
      call_id?: string;
      arguments?: string;
    }>;
  };
};

const BLUE = "#2A8FBD";
const ASSISTANT_LIVE_ID = "taxjarvis-assistant-live";

const statusCopy: Record<CallState, string> = {
  idle: "Ready",
  connecting: "Connecting",
  live: "Live",
  error: "Needs attention",
};

const makeId = (prefix: string) => {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

const parseToolArguments = (value: string | Record<string, unknown> | undefined) => {
  if (!value) return {};
  if (typeof value !== "string") return value;
  try {
    const parsed = JSON.parse(value);
    return typeof parsed === "object" && parsed !== null ? (parsed as Record<string, unknown>) : {};
  } catch {
    return { question: value };
  }
};

function waitForIceGatheringComplete(pc: RTCPeerConnection) {
  if (pc.iceGatheringState === "complete") return Promise.resolve();
  return new Promise<void>((resolve) => {
    const timeout = window.setTimeout(() => {
      pc.removeEventListener("icegatheringstatechange", onChange);
      resolve();
    }, 1500);
    const onChange = () => {
      if (pc.iceGatheringState !== "complete") return;
      window.clearTimeout(timeout);
      pc.removeEventListener("icegatheringstatechange", onChange);
      resolve();
    };
    pc.addEventListener("icegatheringstatechange", onChange);
  });
}

export default function TaxJarvisConsole() {
  const { user } = useUser();
  const [config, setConfig] = useState<TaxJarvisConfig | null>(null);
  const [callState, setCallState] = useState<CallState>("idle");
  const [statusDetail, setStatusDetail] = useState("Tax voice workspace initialized.");
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([
    {
      id: "taxjarvis-system-ready",
      speaker: "system",
      text: "Tax Jarvis is ready for a tax-specific voice call.",
      timestamp: new Date(),
    },
  ]);
  const [toolActivities, setToolActivities] = useState<ToolActivity[]>([]);
  const [sourceCards, setSourceCards] = useState<TaxJarvisSourceCard[]>([]);
  const [latestToolResult, setLatestToolResult] = useState<TaxJarvisToolResult | null>(null);
  const [isAssistantSpeaking, setIsAssistantSpeaking] = useState(false);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const dataChannelRef = useRef<RTCDataChannel | null>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const remoteAudioRef = useRef<HTMLAudioElement | null>(null);
  const pendingCallsRef = useRef<Record<string, PendingFunctionCall>>({});

  const isConnecting = callState === "connecting";
  const isLive = callState === "live";
  const selectedVoice = config?.voice || "verse";

  useEffect(() => {
    let cancelled = false;
    getTaxJarvisConfig()
      .then((nextConfig) => {
        if (cancelled) return;
        setConfig(nextConfig);
        setStatusDetail(
          nextConfig.configured
            ? `Realtime deployment ${nextConfig.deployment} is configured.`
            : "Realtime credentials are not configured on the backend.",
        );
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setCallState("error");
        setStatusDetail(error instanceof Error ? error.message : "TaxJarvis config could not be loaded.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const appendTranscript = useCallback((speaker: Speaker, text: string, live = false) => {
    const cleanText = text.trim();
    if (!cleanText) return;
    setTranscript((prev) => [
      ...prev.filter((entry) => !(entry.id === ASSISTANT_LIVE_ID && !live)),
      {
        id: live ? ASSISTANT_LIVE_ID : makeId(`taxjarvis-${speaker}`),
        speaker,
        text: cleanText,
        timestamp: new Date(),
        live,
      },
    ]);
  }, []);

  const appendAssistantDelta = useCallback((delta: string) => {
    if (!delta) return;
    setTranscript((prev) => {
      const existing = prev.find((entry) => entry.id === ASSISTANT_LIVE_ID);
      if (!existing) {
        return [
          ...prev,
          {
            id: ASSISTANT_LIVE_ID,
            speaker: "assistant",
            text: delta,
            timestamp: new Date(),
            live: true,
          },
        ];
      }
      return prev.map((entry) =>
        entry.id === ASSISTANT_LIVE_ID
          ? { ...entry, text: `${entry.text}${delta}`, timestamp: new Date(), live: true }
          : entry,
      );
    });
  }, []);

  const finalizeAssistantTranscript = useCallback((text?: string) => {
    setTranscript((prev) => {
      const live = prev.find((entry) => entry.id === ASSISTANT_LIVE_ID);
      const finalText = (text || live?.text || "").trim();
      if (!finalText) return prev.filter((entry) => entry.id !== ASSISTANT_LIVE_ID);
      return [
        ...prev.filter((entry) => entry.id !== ASSISTANT_LIVE_ID),
        {
          id: makeId("taxjarvis-assistant"),
          speaker: "assistant",
          text: finalText,
          timestamp: new Date(),
        },
      ];
    });
  }, []);

  const updateToolActivity = useCallback((id: string, patch: Partial<ToolActivity>) => {
    setToolActivities((prev) =>
      prev.map((activity) => (activity.id === id ? { ...activity, ...patch } : activity)),
    );
  }, []);

  const sendFunctionOutput = useCallback((callId: string, result: TaxJarvisToolResult) => {
    const channel = dataChannelRef.current;
    if (!channel || channel.readyState !== "open") return;
    channel.send(
      JSON.stringify({
        type: "conversation.item.create",
        item: {
          type: "function_call_output",
          call_id: callId,
          output: JSON.stringify(result),
        },
      }),
    );
    channel.send(JSON.stringify({ type: "response.create" }));
  }, []);

  const handleFunctionCall = useCallback(
    async (call: PendingFunctionCall) => {
      const activityId = makeId("taxjarvis-tool");
      setToolActivities((prev) => [
        {
          id: activityId,
          name: call.name || "retrieve_tax_authorities",
          status: "running",
          detail: "Retrieving tax authorities",
        },
        ...prev,
      ]);

      try {
        const result = await runTaxJarvisTool(
          call.name || "retrieve_tax_authorities",
          parseToolArguments(call.argumentsText),
        );
        setLatestToolResult(result);
        setSourceCards(result.source_cards || []);
        updateToolActivity(activityId, {
          status: result.tool_status === "completed" ? "completed" : "failed",
          detail:
            result.tool_status === "completed"
              ? `${result.source_cards?.length || 0} source cards returned`
              : result.error || "Tool returned a failure",
        });
        sendFunctionOutput(call.callId, result);
      } catch (error) {
        const message = error instanceof Error ? error.message : "Tool call failed";
        const failedResult: TaxJarvisToolResult = {
          tool_status: "failed",
          error: message,
          source_cards: [],
        };
        updateToolActivity(activityId, { status: "failed", detail: message });
        sendFunctionOutput(call.callId, failedResult);
      }
    },
    [sendFunctionOutput, updateToolActivity],
  );

  const handleRealtimeEvent = useCallback(
    (event: RealtimeEvent) => {
      const type = event.type || "";
      if (type === "error") {
        setCallState("error");
        setStatusDetail(event.error?.message || "Realtime event error.");
        return;
      }

      if (type === "session.created" || type === "session.updated") {
        setStatusDetail("Tax guardrails and retrieval tools are active.");
        return;
      }

      if (type === "input_audio_buffer.speech_started") {
        setStatusDetail("Listening");
        return;
      }

      if (type === "input_audio_buffer.speech_stopped") {
        setStatusDetail("Analyzing tax issue");
        return;
      }

      if (type === "conversation.item.input_audio_transcription.completed") {
        appendTranscript("user", event.transcript || event.text || "");
        return;
      }

      if (type === "response.audio_transcript.delta" || type === "response.output_audio_transcript.delta") {
        setIsAssistantSpeaking(true);
        appendAssistantDelta(event.delta || "");
        return;
      }

      if (type === "response.audio_transcript.done" || type === "response.output_audio_transcript.done") {
        setIsAssistantSpeaking(false);
        finalizeAssistantTranscript(event.transcript || event.text);
        return;
      }

      if (type === "response.function_call_arguments.delta") {
        const key = event.call_id || event.item_id || "pending";
        const existing = pendingCallsRef.current[key] || {
          callId: event.call_id || key,
          itemId: event.item_id || key,
          name: event.name || "retrieve_tax_authorities",
          argumentsText: "",
        };
        pendingCallsRef.current[key] = {
          ...existing,
          name: event.name || existing.name,
          argumentsText: `${existing.argumentsText}${event.delta || ""}`,
        };
        setStatusDetail("Retrieval tool is preparing arguments.");
        return;
      }

      if (type === "response.function_call_arguments.done") {
        const key = event.call_id || event.item_id || "pending";
        const existing = pendingCallsRef.current[key] || {
          callId: event.call_id || key,
          itemId: event.item_id || key,
          name: event.name || "retrieve_tax_authorities",
          argumentsText: "",
        };
        delete pendingCallsRef.current[key];
        void handleFunctionCall({
          ...existing,
          callId: event.call_id || existing.callId,
          itemId: event.item_id || existing.itemId,
          name: event.name || existing.name,
          argumentsText:
            typeof event.arguments === "string"
              ? event.arguments
              : existing.argumentsText || JSON.stringify(event.arguments || {}),
        });
        return;
      }

      if (type === "response.done") {
        setIsAssistantSpeaking(false);
        setStatusDetail("Ready for the next tax issue.");
        const functionCalls = event.response?.output?.filter((item) => item.type === "function_call") || [];
        functionCalls.forEach((item) => {
          void handleFunctionCall({
            callId: item.call_id || makeId("call"),
            itemId: item.call_id || makeId("item"),
            name: item.name || "retrieve_tax_authorities",
            argumentsText: item.arguments || "{}",
          });
        });
      }
    },
    [appendAssistantDelta, appendTranscript, finalizeAssistantTranscript, handleFunctionCall],
  );

  const stopCall = useCallback(() => {
    dataChannelRef.current?.close();
    dataChannelRef.current = null;
    pcRef.current?.getSenders().forEach((sender) => sender.track?.stop());
    pcRef.current?.close();
    pcRef.current = null;
    localStreamRef.current?.getTracks().forEach((track) => track.stop());
    localStreamRef.current = null;
    if (remoteAudioRef.current) {
      remoteAudioRef.current.srcObject = null;
    }
    pendingCallsRef.current = {};
    setIsAssistantSpeaking(false);
    setCallState("idle");
    setStatusDetail("Call ended.");
  }, []);

  useEffect(() => stopCall, [stopCall]);

  const startCall = useCallback(async () => {
    if (isConnecting || isLive) return;
    setCallState("connecting");
    setStatusDetail("Requesting microphone access.");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      localStreamRef.current = stream;

      const pc = new RTCPeerConnection();
      pcRef.current = pc;
      stream.getTracks().forEach((track) => pc.addTrack(track, stream));

      pc.ontrack = (event) => {
        if (!remoteAudioRef.current) return;
        remoteAudioRef.current.srcObject = event.streams[0];
      };

      pc.onconnectionstatechange = () => {
        if (pc.connectionState === "connected") {
          setCallState("live");
          setStatusDetail("Live tax voice session.");
        }
        if (pc.connectionState === "failed" || pc.connectionState === "disconnected") {
          setCallState("error");
          setStatusDetail(`WebRTC connection ${pc.connectionState}.`);
        }
      };

      const channel = pc.createDataChannel("oai-events");
      dataChannelRef.current = channel;
      channel.onopen = () => {
        setCallState("live");
        setStatusDetail("Realtime data channel open.");
      };
      channel.onmessage = (message) => {
        try {
          handleRealtimeEvent(JSON.parse(String(message.data)) as RealtimeEvent);
        } catch {
          setStatusDetail("Received an unreadable realtime event.");
        }
      };
      channel.onerror = () => {
        setCallState("error");
        setStatusDetail("Realtime data channel error.");
      };

      setStatusDetail("Creating secure Realtime offer.");
      const offer = await pc.createOffer({ offerToReceiveAudio: true });
      await pc.setLocalDescription(offer);
      await waitForIceGatheringComplete(pc);

      const localDescription = pc.localDescription;
      if (!localDescription?.sdp) {
        throw new Error("Browser did not create a WebRTC offer.");
      }

      setStatusDetail("Negotiating with Tax Jarvis Realtime.");
      const answer = await exchangeTaxJarvisSdp(localDescription.sdp, {
        voice: selectedVoice,
        userContext: "TaxVelocity TaxJarvis voice call",
        safetyIdentifier: user?.id,
      });
      await pc.setRemoteDescription({ type: "answer", sdp: answer.sdp });
      appendTranscript("system", "Tax Jarvis call connected.");
    } catch (error) {
      stopCall();
      setCallState("error");
      setStatusDetail(error instanceof Error ? error.message : "Could not start Tax Jarvis.");
    }
  }, [appendTranscript, handleRealtimeEvent, isConnecting, isLive, selectedVoice, stopCall, user?.id]);

  const taxFrame = latestToolResult?.issue_frame;
  const retrievalPlan = latestToolResult?.retrieval_plan;
  const hasSources = sourceCards.length > 0;
  const orbClass = useMemo(() => {
    if (callState === "connecting") return "scale-95 opacity-80";
    if (isAssistantSpeaking) return "scale-105 opacity-100";
    if (callState === "live") return "scale-100 opacity-95";
    return "scale-90 opacity-70";
  }, [callState, isAssistantSpeaking]);

  return (
    <div className="min-h-[calc(100vh-7rem)] bg-background text-foreground">
      <audio ref={remoteAudioRef} autoPlay playsInline />

      <div className="mx-auto flex w-full max-w-7xl flex-col gap-4 px-1 pb-8 md:px-3">
        <header className="flex flex-col gap-3 border-b border-border/70 pb-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Radio className="h-5 w-5" style={{ color: BLUE }} />
              <h1 className="text-2xl font-semibold tracking-tight">Tax Jarvis</h1>
            </div>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
              Voice-first tax issue engine with live retrieval, authority cards, and review boundaries.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="rounded-md border border-border bg-background px-3 py-2 text-sm">
              <span className="text-muted-foreground">Deployment</span>{" "}
              <span className="font-medium">{config?.deployment || "gpt-realtime-1.5"}</span>
            </div>
            <Button
              type="button"
              onClick={() => void startCall()}
              disabled={isConnecting || isLive || config?.configured === false}
              className="gap-2 bg-[#2A8FBD] text-white hover:bg-[#237ea8]"
            >
              {isConnecting ? <Loader2 className="h-4 w-4 animate-spin" /> : <PhoneCall className="h-4 w-4" />}
              Start Call
            </Button>
            <Button type="button" variant="outline" onClick={stopCall} disabled={!isLive && !isConnecting} className="gap-2">
              <PhoneOff className="h-4 w-4" />
              End
            </Button>
          </div>
        </header>

        <main className="grid gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(360px,0.9fr)]">
          <section className="rounded-lg border border-border/70 bg-background p-4 shadow-sm">
            <div className="grid gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
              <div className="flex flex-col items-center justify-center rounded-lg border border-sky-100 bg-sky-50/50 p-5 dark:border-sky-900/40 dark:bg-sky-950/20">
                <div
                  className={`relative grid h-48 w-48 place-items-center rounded-full transition duration-500 ${orbClass}`}
                  aria-label={`Tax Jarvis status: ${statusCopy[callState]}`}
                >
                  <div className="absolute inset-0 rounded-full bg-[#2A8FBD]/15 blur-xl" />
                  <div className="absolute inset-5 rounded-full border border-[#2A8FBD]/30" />
                  <div className="absolute inset-9 rounded-full bg-gradient-to-br from-[#2A8FBD] via-[#2cc5ff] to-[#111827] opacity-90 shadow-2xl shadow-sky-300/40" />
                  <div className="absolute inset-0 rounded-full border border-white/40" />
                  <div className="relative flex h-20 w-20 items-center justify-center rounded-full bg-white/90 text-[#2A8FBD] shadow-lg">
                    <Mic className={`h-8 w-8 ${isLive ? "animate-pulse" : ""}`} />
                  </div>
                </div>

                <div className="mt-4 text-center">
                  <div className="text-sm font-semibold">{statusCopy[callState]}</div>
                  <div className="mt-1 text-xs leading-relaxed text-muted-foreground">{statusDetail}</div>
                </div>
              </div>

              <div className="flex min-h-[420px] flex-col rounded-lg border border-border/70">
                <div className="flex items-center justify-between border-b border-border/70 px-4 py-3">
                  <div>
                    <h2 className="text-sm font-semibold">Transcript</h2>
                    <p className="text-xs text-muted-foreground">Speech, tool calls, and retrieval responses.</p>
                  </div>
                  <div className="rounded-full bg-sky-50 px-2.5 py-1 text-xs font-medium text-sky-700">
                    {transcript.length} events
                  </div>
                </div>

                <div className="flex-1 space-y-3 overflow-y-auto p-4">
                  {transcript.map((entry) => (
                    <div
                      key={entry.id}
                      className={`max-w-[92%] rounded-lg border px-3 py-2 text-sm ${
                        entry.speaker === "user"
                          ? "ml-auto border-blue-200 bg-blue-50 text-blue-950"
                          : entry.speaker === "assistant"
                            ? "border-slate-200 bg-white text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-100"
                            : "border-sky-100 bg-sky-50 text-sky-900 dark:border-sky-900/50 dark:bg-sky-950/30 dark:text-sky-100"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-3">
                        <span className="text-xs font-semibold uppercase tracking-wide">
                          {entry.speaker === "assistant" ? "Tax Jarvis" : entry.speaker}
                        </span>
                        <span className="text-[11px] text-muted-foreground">
                          {entry.live ? "Live" : entry.timestamp.toLocaleTimeString()}
                        </span>
                      </div>
                      <p className="whitespace-pre-wrap leading-relaxed">{entry.text}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>

          <aside className="space-y-4">
            <section className="rounded-lg border border-border/70 bg-background p-4 shadow-sm">
              <div className="mb-3 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
                <h2 className="text-sm font-semibold">Tax Frame</h2>
              </div>
              <div className="grid gap-2 text-sm">
                <div className="flex justify-between gap-3 border-b border-border/60 py-2">
                  <span className="text-muted-foreground">Domain</span>
                  <span className="text-right font-medium">{taxFrame?.domain || "Awaiting retrieval"}</span>
                </div>
                <div className="flex justify-between gap-3 border-b border-border/60 py-2">
                  <span className="text-muted-foreground">Topic</span>
                  <span className="text-right font-medium">{taxFrame?.primary_topic || "Not framed yet"}</span>
                </div>
                <div className="flex justify-between gap-3 border-b border-border/60 py-2">
                  <span className="text-muted-foreground">Jurisdiction</span>
                  <span className="text-right font-medium">{taxFrame?.jurisdiction || "Unknown"}</span>
                </div>
                <div className="flex justify-between gap-3 py-2">
                  <span className="text-muted-foreground">Period</span>
                  <span className="text-right font-medium">{taxFrame?.relevant_period || "Needs confirmation"}</span>
                </div>
              </div>
              {retrievalPlan?.decisive_missing_facts?.length ? (
                <div className="mt-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                  {retrievalPlan.decisive_missing_facts.slice(0, 3).join(" | ")}
                </div>
              ) : null}
            </section>

            <section className="rounded-lg border border-border/70 bg-background p-4 shadow-sm">
              <div className="mb-3 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <FileSearch className="h-4 w-4" style={{ color: BLUE }} />
                  <h2 className="text-sm font-semibold">Tool Status</h2>
                </div>
                <span className="text-xs text-muted-foreground">{toolActivities.length} calls</span>
              </div>
              <div className="space-y-2">
                {toolActivities.length ? (
                  toolActivities.slice(0, 5).map((activity) => (
                    <div key={activity.id} className="rounded-md border border-border/70 px-3 py-2 text-sm">
                      <div className="flex items-center justify-between gap-3">
                        <span className="font-medium">{activity.name}</span>
                        <span
                          className={`text-xs font-semibold ${
                            activity.status === "completed"
                              ? "text-emerald-600"
                              : activity.status === "failed"
                                ? "text-red-600"
                                : "text-sky-600"
                          }`}
                        >
                          {activity.status}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-muted-foreground">{activity.detail}</p>
                    </div>
                  ))
                ) : (
                  <div className="rounded-md border border-dashed border-border px-3 py-5 text-center text-sm text-muted-foreground">
                    Retrieval tools will appear during a live tax call.
                  </div>
                )}
              </div>
            </section>

            <section className="rounded-lg border border-border/70 bg-background p-4 shadow-sm">
              <div className="mb-3 flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold">Source Cards</h2>
                <span className="text-xs text-muted-foreground">{sourceCards.length} sources</span>
              </div>
              <div className="space-y-3">
                {hasSources ? (
                  sourceCards.map((source) => (
                    <article key={source.id} className="rounded-md border border-border/70 p-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="text-xs font-semibold uppercase text-sky-700">
                            {source.authority_type}
                          </div>
                          <h3 className="mt-1 text-sm font-semibold leading-snug">{source.title}</h3>
                        </div>
                        {source.url ? (
                          <a
                            href={source.url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-muted-foreground transition hover:text-[#2A8FBD]"
                            aria-label={`Open ${source.title}`}
                          >
                            <ExternalLink className="h-4 w-4" />
                          </a>
                        ) : null}
                      </div>
                      {source.snippet ? (
                        <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-muted-foreground">
                          {source.snippet}
                        </p>
                      ) : null}
                    </article>
                  ))
                ) : (
                  <div className="rounded-md border border-dashed border-border px-3 py-5 text-center text-sm text-muted-foreground">
                    Source cards populate when Tax Jarvis retrieves authority.
                  </div>
                )}
              </div>
            </section>
          </aside>
        </main>
      </div>
    </div>
  );
}
