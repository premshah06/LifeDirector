import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useSSE } from '../useSSE';
import type { SSEPayload } from '../useSSE';

// Grab the MockEventSource injected by setup.ts
const MockEventSource = (global as any).EventSource as {
  new (url: string): {
    onmessage: ((e: MessageEvent) => void) | null;
    onerror: ((e: Event) => void) | null;
    close: () => void;
    _emit: (data: string) => void;
    _error: () => void;
  };
  _instances: any[];
  _reset: () => void;
};

beforeEach(() => {
  MockEventSource._reset();
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.clearAllMocks();
});

// ── useSSE ────────────────────────────────────────────────────────────────────

describe('useSSE', () => {
  it('opens an EventSource connection on mount', () => {
    renderHook(() => useSSE(() => {}));
    expect(MockEventSource._instances).toHaveLength(1);
    expect(MockEventSource._instances[0].url).toBe('/api/events');
  });

  it('does not connect when enabled=false', () => {
    renderHook(() => useSSE(() => {}, false));
    expect(MockEventSource._instances).toHaveLength(0);
  });

  it('calls handler with parsed payload on message', () => {
    const handler = vi.fn<[SSEPayload], void>();
    renderHook(() => useSSE(handler));

    const payload: SSEPayload = { event: 'narrative.token', data: { token: 'Hello' } };
    act(() => {
      MockEventSource._instances[0]._emit(JSON.stringify(payload));
    });

    expect(handler).toHaveBeenCalledOnce();
    expect(handler).toHaveBeenCalledWith(payload);
  });

  it('ignores SSE comment lines (starting with :)', () => {
    const handler = vi.fn();
    renderHook(() => useSSE(handler));
    act(() => {
      MockEventSource._instances[0]._emit(': heartbeat');
    });
    expect(handler).not.toHaveBeenCalled();
  });

  it('ignores malformed JSON without throwing', () => {
    const handler = vi.fn();
    renderHook(() => useSSE(handler));
    expect(() => {
      act(() => {
        MockEventSource._instances[0]._emit('{ bad json }');
      });
    }).not.toThrow();
    expect(handler).not.toHaveBeenCalled();
  });

  it('reconnects after 3s on error', () => {
    renderHook(() => useSSE(() => {}));
    expect(MockEventSource._instances).toHaveLength(1);

    act(() => {
      MockEventSource._instances[0]._error();
    });

    // Before 3s — no second instance
    expect(MockEventSource._instances).toHaveLength(1);

    act(() => {
      vi.advanceTimersByTime(3000);
    });

    expect(MockEventSource._instances).toHaveLength(2);
  });

  it('closes connection and cancels retry on unmount', () => {
    const { unmount } = renderHook(() => useSSE(() => {}));
    const es = MockEventSource._instances[0];
    const closeSpy = vi.spyOn(es, 'close');

    unmount();

    expect(closeSpy).toHaveBeenCalled();
    // No reconnect scheduled after unmount
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(MockEventSource._instances).toHaveLength(1);
  });

  it('uses latest handler ref without re-subscribing', () => {
    const first = vi.fn();
    const second = vi.fn();
    const { rerender } = renderHook(({ fn }) => useSSE(fn), {
      initialProps: { fn: first },
    });

    rerender({ fn: second });

    // Still only one EventSource
    expect(MockEventSource._instances).toHaveLength(1);

    const payload: SSEPayload = { event: 'test', data: {} };
    act(() => {
      MockEventSource._instances[0]._emit(JSON.stringify(payload));
    });

    // Latest handler (second) got the event; first did not
    expect(second).toHaveBeenCalledOnce();
    expect(first).not.toHaveBeenCalled();
  });
});
