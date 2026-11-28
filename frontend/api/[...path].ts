declare const process: { env: Record<string, string | undefined> };

type RequestLike = {
  url?: string;
  method?: string;
  query?: { path?: string | string[] };
  body?: unknown;
  headers?: Record<string, string | string[] | undefined>;
};

type ResponseLike = {
  status: (code: number) => ResponseLike;
  setHeader: (name: string, value: string) => void;
  send: (body: string) => void;
  end: () => void;
};

export default async function handler(req: RequestLike, res: ResponseLike) {
  if (req.method === "OPTIONS") {
    res.status(204).end();
    return;
  }

  const backendUrl = process.env.BACKEND_URL?.trim().replace(/\/$/, "");
  const apiKey = process.env.API_KEY?.trim();
  res.setHeader("Content-Type", "application/json");
  res.setHeader("Cache-Control", "no-store");
  if (!backendUrl || !apiKey) {
    res.status(503).send(JSON.stringify({ detail: "Backend proxy is not configured" }));
    return;
  }

  const incoming = new URL(req.url || "/api/", "https://proxy.local");
  const path = incoming.pathname.replace(/^\/api\/?/, "");
  incoming.searchParams.delete("path");
  const target = `${backendUrl}/${path}${incoming.search}`;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-API-Key": apiKey,
  };

  const body = req.method === "GET" || req.method === "HEAD"
    ? undefined
    : typeof req.body === "string"
      ? req.body
      : JSON.stringify(req.body ?? {});

  try {
  const response = await fetch(target, {
    method: req.method || "GET",
    headers,
    body,
    redirect: "manual",
    signal: AbortSignal.timeout(240000),
  });
  if (!(response.headers.get("content-type") || "").includes("application/json")) {
    res.status(502).send(JSON.stringify({ detail: `Backend returned a non-JSON response (${response.status}). Check backend runtime and deployment protection.` }));
    return;
  }
  res.status(response.status);
  res.setHeader("Content-Type", response.headers.get("content-type") || "application/json");
  res.send(await response.text());
  } catch {
    res.status(502).send(JSON.stringify({ detail: "Backend request failed or timed out" }));
  }
}
