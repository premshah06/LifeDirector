import { useEffect, useRef } from 'react';

export interface SSEPayload {
  event: string;
  data: Record<string, unknown>;
}

export function useSSE(handler: (payload: SSEPayload) => void, enabled = true) {
  const handlerRef = useRef(handler);
  handlerRef.current = handler;

  useEffect(() => {
    if (!enabled) return;

    let es: EventSource;
    let retryTimeout: ReturnType<typeof setTimeout>;

    const connect = () => {
      es = new EventSource('/api/events');

      es.onmessage = (e: MessageEvent) => {
        const raw = e.data as string;
        if (!raw || raw.startsWith(':')) return;
        try {
          const payload = JSON.parse(raw) as SSEPayload;
          handlerRef.current(payload);
        } catch {
          // malformed payload — ignore
        }
      };

      es.onerror = () => {
        es.close();
        // back-off and reconnect after 3s
        retryTimeout = setTimeout(connect, 3000);
      };
    };

    connect();

    return () => {
      clearTimeout(retryTimeout);
      es?.close();
    };
  }, [enabled]);
}
