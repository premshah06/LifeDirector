import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useAudioRecorder, formatDuration } from '../useAudioRecorder';

// ── formatDuration ────────────────────────────────────────────────────────────

describe('formatDuration', () => {
  it('formats zero as 00:00', () => {
    expect(formatDuration(0)).toBe('00:00');
  });

  it('formats seconds below a minute', () => {
    expect(formatDuration(45)).toBe('00:45');
  });

  it('formats exactly one minute', () => {
    expect(formatDuration(60)).toBe('01:00');
  });

  it('formats minutes and seconds', () => {
    expect(formatDuration(125)).toBe('02:05');
  });

  it('pads single-digit seconds', () => {
    expect(formatDuration(61)).toBe('01:01');
  });
});

// ── useAudioRecorder ──────────────────────────────────────────────────────────

describe('useAudioRecorder', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it('starts in idle state', () => {
    const { result } = renderHook(() => useAudioRecorder());
    expect(result.current.state).toBe('idle');
    expect(result.current.audioBlob).toBeNull();
    expect(result.current.error).toBeNull();
    expect(result.current.duration).toBe(0);
  });

  it('transitions to recording after start()', async () => {
    const { result } = renderHook(() => useAudioRecorder());
    await act(async () => {
      await result.current.start();
    });
    expect(result.current.state).toBe('recording');
    expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledWith({ audio: true });
  });

  it('increments duration while recording', async () => {
    const { result } = renderHook(() => useAudioRecorder());
    await act(async () => {
      await result.current.start();
    });
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(result.current.duration).toBe(3);
  });

  it('transitions to done after stop()', async () => {
    const { result } = renderHook(() => useAudioRecorder());
    await act(async () => {
      await result.current.start();
    });
    act(() => {
      result.current.stop();
    });
    expect(result.current.state).toBe('done');
    expect(result.current.audioBlob).toBeInstanceOf(Blob);
    expect(result.current.audioUrl).toBe('blob:mock-url');
  });

  it('clear() resets to idle', async () => {
    const { result } = renderHook(() => useAudioRecorder());
    await act(async () => {
      await result.current.start();
    });
    act(() => {
      result.current.stop();
    });
    act(() => {
      result.current.clear();
    });
    expect(result.current.state).toBe('idle');
    expect(result.current.audioBlob).toBeNull();
    expect(result.current.duration).toBe(0);
  });

  it('sets error when getUserMedia rejects', async () => {
    vi.mocked(navigator.mediaDevices.getUserMedia).mockRejectedValueOnce(
      new Error('Permission denied'),
    );
    const { result } = renderHook(() => useAudioRecorder());
    await act(async () => {
      await result.current.start();
    });
    expect(result.current.state).toBe('idle');
    expect(result.current.error).toBe('Permission denied');
  });

  it('stop() stops the duration timer', async () => {
    const { result } = renderHook(() => useAudioRecorder());
    await act(async () => {
      await result.current.start();
    });
    act(() => {
      vi.advanceTimersByTime(2000);
      result.current.stop();
    });
    const durationAtStop = result.current.duration;
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    // Duration must not increase after stop
    expect(result.current.duration).toBe(durationAtStop);
  });
});
