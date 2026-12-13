import { API_ROOT } from "@/lib/api-config";

export type TaxJarvisConfig = {
  deployment: string;
  voice: string;
  calls_url: string;
  legacy_target_uri: string;
  tools: string[];
  configured: boolean;
};

export type TaxJarvisSourceCard = {
  id: string;
  title: string;
  url?: string;
  authority_type: string;
  source?: string;
  index?: string;
  snippet?: string;
  verified?: boolean;
};

export type TaxJarvisToolResult = {
  tool_status: "completed" | "failed" | string;
  issue_frame?: {
    domain?: string;
    primary_topic?: string;
    supporting_legal_tags?: string[];
    jurisdiction?: string | null;
    relevant_period?: string | null;
  };
  retrieval_plan?: {
    source_hierarchy?: string[];
    decisive_missing_facts?: string[];
    exclusion_tags?: string[];
  };
  source_cards?: TaxJarvisSourceCard[];
  context?: string;
  search_status?: string;
  search_errors?: string[];
  human_review_boundary?: string;
  error?: string;
};

export type TaxJarvisSdpOptions = {
  voice?: string;
  userContext?: string;
  safetyIdentifier?: string;
};

const TAXJARVIS_BASE = `${API_ROOT}/taxjarvis`;

export const TAXJARVIS_ENDPOINTS = {
  CONFIG: `${TAXJARVIS_BASE}/config`,
  SDP: `${TAXJARVIS_BASE}/webrtc/sdp`,
  RUN_TOOL: `${TAXJARVIS_BASE}/tools/run`,
} as const;

export async function getTaxJarvisConfig(): Promise<TaxJarvisConfig> {
  const response = await fetch(TAXJARVIS_ENDPOINTS.CONFIG, {
    method: "GET",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`TaxJarvis config failed (${response.status})`);
  }
  return (await response.json()) as TaxJarvisConfig;
}

export async function exchangeTaxJarvisSdp(
  offerSdp: string,
  options: TaxJarvisSdpOptions = {},
): Promise<{ sdp: string; callLocation: string | null }> {
  const headers: Record<string, string> = {
    "Content-Type": "application/sdp",
    Accept: "application/sdp",
  };
  if (options.voice) headers["X-TaxJarvis-Voice"] = options.voice;
  if (options.userContext) headers["X-TaxJarvis-Context"] = options.userContext;
  if (options.safetyIdentifier) headers["X-TaxJarvis-Safety-Identifier"] = options.safetyIdentifier;

  const response = await fetch(TAXJARVIS_ENDPOINTS.SDP, {
    method: "POST",
    headers,
    body: offerSdp,
  });
  const body = await response.text();
  if (!response.ok) {
    throw new Error(body || `TaxJarvis SDP exchange failed (${response.status})`);
  }
  return {
    sdp: body,
    callLocation: response.headers.get("X-TaxJarvis-Call-Location"),
  };
}

export async function runTaxJarvisTool(
  name: string,
  args: Record<string, unknown> | string,
): Promise<TaxJarvisToolResult> {
  const response = await fetch(TAXJARVIS_ENDPOINTS.RUN_TOOL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({ name, arguments: args }),
  });
  const data = (await response.json().catch(() => ({}))) as TaxJarvisToolResult;
  if (!response.ok) {
    throw new Error(data.error || `TaxJarvis tool failed (${response.status})`);
  }
  return data;
}
