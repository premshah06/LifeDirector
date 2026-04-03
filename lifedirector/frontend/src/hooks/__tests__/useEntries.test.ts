import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createElement, type ReactNode } from 'react';
import { useEntries, useCreateEntry, useDeleteEntry } from '../useEntries';

// Mock the API module
vi.mock('@/lib/api', () => ({
  entriesApi: {
    list: vi.fn(),
    create: vi.fn(),
    delete: vi.fn(),
  },
}));

import { entriesApi } from '@/lib/api';
const mockList = vi.mocked(entriesApi.list);
const mockCreate = vi.mocked(entriesApi.create);
const mockDelete = vi.mocked(entriesApi.delete);

const entryFixture = {
  id: 1,
  raw_text: 'Today was cinematic.',
  audio_path: null,
  mood_score: 0.8,
  tags: ['life'],
  created_at: '2024-01-01T10:00:00Z',
  updated_at: '2024-01-01T10:00:00Z',
  audio_transcript: null,
  emotion_tags: [],
};

function makeWrapper() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return ({ children }: { children: ReactNode }) =>
    createElement(QueryClientProvider, { client: qc }, children);
}

beforeEach(() => {
  vi.clearAllMocks();
});

// ── useEntries ────────────────────────────────────────────────────────────────

describe('useEntries', () => {
  it('fetches first page successfully', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [entryFixture], next_cursor: null },
    } as any);

    const { result } = renderHook(() => useEntries(), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    const entries = result.current.data?.pages.flatMap((p) => p.items) ?? [];
    expect(entries).toHaveLength(1);
    expect(entries[0].raw_text).toBe('Today was cinematic.');
  });

  it('exposes hasNextPage when next_cursor is set', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [entryFixture], next_cursor: 'cursor123' },
    } as any);

    const { result } = renderHook(() => useEntries(), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.hasNextPage).toBe(true);
  });

  it('hasNextPage is false when next_cursor is null', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [entryFixture], next_cursor: null },
    } as any);

    const { result } = renderHook(() => useEntries(), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.hasNextPage).toBe(false);
  });
});

// ── useCreateEntry ────────────────────────────────────────────────────────────

describe('useCreateEntry', () => {
  it('calls entriesApi.create with FormData', async () => {
    mockCreate.mockResolvedValueOnce({ data: entryFixture } as any);
    mockList.mockResolvedValue({ data: { items: [], next_cursor: null } } as any);

    const { result } = renderHook(() => useCreateEntry(), { wrapper: makeWrapper() });

    const fd = new FormData();
    fd.append('raw_text', 'A new entry');

    await result.current.mutateAsync(fd);

    expect(mockCreate).toHaveBeenCalledWith(fd);
  });

  it('returns the created entry', async () => {
    mockCreate.mockResolvedValueOnce({ data: entryFixture } as any);
    mockList.mockResolvedValue({ data: { items: [], next_cursor: null } } as any);

    const { result } = renderHook(() => useCreateEntry(), { wrapper: makeWrapper() });

    const entry = await result.current.mutateAsync(new FormData());
    expect(entry.id).toBe(1);
    expect(entry.raw_text).toBe('Today was cinematic.');
  });
});

// ── useDeleteEntry ────────────────────────────────────────────────────────────

describe('useDeleteEntry', () => {
  it('calls entriesApi.delete with the entry id', async () => {
    mockDelete.mockResolvedValueOnce({ data: {} } as any);
    mockList.mockResolvedValue({ data: { items: [], next_cursor: null } } as any);

    const { result } = renderHook(() => useDeleteEntry(), { wrapper: makeWrapper() });

    await result.current.mutateAsync(42);

    expect(mockDelete).toHaveBeenCalledWith(42);
  });
});
