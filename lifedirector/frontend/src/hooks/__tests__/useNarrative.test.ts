import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createElement, type ReactNode } from 'react';
import { useChapters, useLatestChapter, useChapter, useGenerateChapter } from '../useNarrative';

vi.mock('@/lib/api', () => ({
  chaptersApi: {
    list: vi.fn(),
    get: vi.fn(),
    generate: vi.fn(),
  },
}));

import { chaptersApi } from '@/lib/api';
const mockList = vi.mocked(chaptersApi.list);
const mockGet = vi.mocked(chaptersApi.get);
const mockGenerate = vi.mocked(chaptersApi.generate);

const chapterFixture = {
  id: 1,
  user_id: 1,
  title: 'The Morning Light',
  content: 'He stood at the window.'.repeat(10),
  cinematic_style: 'drama',
  arc_position: 'beginning',
  emotion_summary: 'Quiet hope.',
  image_url: null,
  created_at: '2024-01-01T10:00:00Z',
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

// ── useChapters ───────────────────────────────────────────────────────────────

describe('useChapters', () => {
  it('fetches chapters successfully', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [chapterFixture], next_cursor: null },
    } as any);

    const { result } = renderHook(() => useChapters(), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    const chapters = result.current.data?.pages.flatMap((p) => p.items) ?? [];
    expect(chapters).toHaveLength(1);
    expect(chapters[0].title).toBe('The Morning Light');
  });

  it('hasNextPage is true when cursor exists', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [chapterFixture], next_cursor: 'next' },
    } as any);

    const { result } = renderHook(() => useChapters(), { wrapper: makeWrapper() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.hasNextPage).toBe(true);
  });
});

// ── useLatestChapter ──────────────────────────────────────────────────────────

describe('useLatestChapter', () => {
  it('returns first item from list(undefined, 1)', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [chapterFixture], next_cursor: null },
    } as any);

    const { result } = renderHook(() => useLatestChapter(), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.title).toBe('The Morning Light');
    expect(mockList).toHaveBeenCalledWith(undefined, 1);
  });

  it('returns null when no chapters exist', async () => {
    mockList.mockResolvedValueOnce({
      data: { items: [], next_cursor: null },
    } as any);

    const { result } = renderHook(() => useLatestChapter(), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toBeNull();
  });
});

// ── useChapter ────────────────────────────────────────────────────────────────

describe('useChapter', () => {
  it('fetches chapter by id', async () => {
    mockGet.mockResolvedValueOnce({ data: chapterFixture } as any);

    const { result } = renderHook(() => useChapter(1), { wrapper: makeWrapper() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data?.id).toBe(1);
    expect(mockGet).toHaveBeenCalledWith(1);
  });

  it('does not fetch when id is null', () => {
    const { result } = renderHook(() => useChapter(null), { wrapper: makeWrapper() });
    expect(result.current.fetchStatus).toBe('idle');
    expect(mockGet).not.toHaveBeenCalled();
  });
});

// ── useGenerateChapter ────────────────────────────────────────────────────────

describe('useGenerateChapter', () => {
  it('calls chaptersApi.generate and returns chapter', async () => {
    mockGenerate.mockResolvedValueOnce({ data: chapterFixture } as any);
    mockList.mockResolvedValue({ data: { items: [], next_cursor: null } } as any);

    const { result } = renderHook(() => useGenerateChapter(), { wrapper: makeWrapper() });

    const chapter = await result.current.mutateAsync();
    expect(chapter.arc_position).toBe('beginning');
    expect(mockGenerate).toHaveBeenCalledOnce();
  });
});
