const DEFAULT_API_TARGET =
  process.env.NODE_ENV === "production"
    ? "https://your-backend.azurewebsites.net"
    : "http://localhost:8000"

function getUpstreamApiRoot(): string {
  const target =
    process.env.API_PROXY_TARGET ||
    process.env.NEXT_PUBLIC_API_URL ||
    DEFAULT_API_TARGET

  const normalizedTarget = target.replace(/\/+$/, "")
  return /\/api$/i.test(normalizedTarget) ? normalizedTarget : `${normalizedTarget}/api`
}

export async function POST(req: Request) {
  const bodyText = await req.text()
  const upstreamUrl = `${getUpstreamApiRoot()}/agent/agentic/generate/`

  const upstreamRes = await fetch(upstreamUrl, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: bodyText,
  })

  const headers = new Headers(upstreamRes.headers)
  headers.delete("content-encoding")
  headers.delete("content-length")

  return new Response(upstreamRes.body, {
    status: upstreamRes.status,
    statusText: upstreamRes.statusText,
    headers,
  })
}
