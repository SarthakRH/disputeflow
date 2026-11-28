import { useEffect, useRef, useState } from "react";
import type { PipelineEvent } from "../types/api";
import { api } from "../utils/api";

// Read persisted progress over HTTP across Vercel function instances.
export function usePipelineSocket(sessionId: string | null, onEvent: (event: PipelineEvent) => void) {
  const [ready, setReady] = useState(false);
  const handler = useRef(onEvent);
  handler.current = onEvent;
  useEffect(() => {
    setReady(false);
    if (!sessionId) return;
    let closed = false;
    let after = 0;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const snapshot = await api.events(sessionId, after);
        if (closed) return;
        setReady(true);
        if (after === 0) handler.current(snapshot);
        else (snapshot.events || []).forEach(event => handler.current(event));
        for (const event of snapshot.events || []) after = Math.max(after, event.sequence || 0);
      } catch {
        if (!closed) setReady(false);
      } finally {
        if (!closed) timer = setTimeout(poll, 3000);
      }
    };
    void poll();
    return () => { closed = true; clearTimeout(timer); };
  }, [sessionId]);
  return ready;
}
