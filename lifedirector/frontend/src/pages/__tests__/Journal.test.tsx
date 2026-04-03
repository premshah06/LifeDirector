import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createElement, type ReactNode } from 'react';
import Journal from '../Journal';

// ── Mocks ─────────────────────────────────────────────────────────────────────

// Strip framer-motion-only props so they don't leak into the DOM
const stripMotionProps = ({ children, initial, animate, exit, layout, transition, variants, whileHover, whileTap, ...rest }: any) => rest;

vi.mock('framer-motion', () => ({
  motion: {
    h1: ({ children, ...p }: any) => <h1 {...stripMotionProps(p)}>{children}</h1>,
    div: ({ children, ...p }: any) => <div {...stripMotionProps(p)}>{children}</div>,
    form: ({ children, onSubmit, ...p }: any) => <form onSubmit={onSubmit} {...stripMotionProps(p)}>{children}</form>,
    span: ({ children, ...p }: any) => <span {...stripMotionProps(p)}>{children}</span>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}));

vi.mock('@/components/PageTransition', () => ({
  PageTransition: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

vi.mock('@/hooks/useSSE', () => ({
  useSSE: vi.fn(),
}));

vi.mock('@/hooks/useEntries', () => ({
  useEntries: vi.fn(),
  useCreateEntry: vi.fn(),
  useDeleteEntry: vi.fn(),
}));

vi.mock('@/hooks/useAudioRecorder', () => ({
  useAudioRecorder: vi.fn(),
  formatDuration: (s: number) => `00:${String(s).padStart(2, '0')}`,
}));

import { useEntries, useCreateEntry, useDeleteEntry } from '@/hooks/useEntries';
import { useAudioRecorder } from '@/hooks/useAudioRecorder';

const mockUseEntries = vi.mocked(useEntries);
const mockUseCreateEntry = vi.mocked(useCreateEntry);
const mockUseDeleteEntry = vi.mocked(useDeleteEntry);
const mockUseAudioRecorder = vi.mocked(useAudioRecorder);

function emptyPaginatedQuery() {
  return {
    data: { pages: [], pageParams: [] },
    isLoading: false,
    isSuccess: true,
    hasNextPage: false,
    isFetchingNextPage: false,
    fetchNextPage: vi.fn(),
    refetch: vi.fn(),
  } as any;
}

function makeMutationStub(mutateAsync = vi.fn()) {
  return { mutateAsync, mutate: mutateAsync, isPending: false, isError: false, error: null } as any;
}

function makeRecorderStub() {
  return {
    state: 'idle' as const,
    audioBlob: null,
    audioUrl: null,
    duration: 0,
    error: null,
    start: vi.fn(),
    stop: vi.fn(),
    clear: vi.fn(),
  };
}

function makeWrapper() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return ({ children }: { children: ReactNode }) =>
    createElement(QueryClientProvider, { client: qc }, children);
}

beforeEach(() => {
  vi.clearAllMocks();
  mockUseEntries.mockReturnValue(emptyPaginatedQuery());
  mockUseCreateEntry.mockReturnValue(makeMutationStub());
  mockUseDeleteEntry.mockReturnValue(makeMutationStub());
  mockUseAudioRecorder.mockReturnValue(makeRecorderStub());
});

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('Journal page', () => {
  it('renders the heading', () => {
    render(<Journal />, { wrapper: makeWrapper() });
    expect(screen.getByText('Journal')).toBeInTheDocument();
  });

  it('renders the textarea with correct placeholder', () => {
    render(<Journal />, { wrapper: makeWrapper() });
    expect(
      screen.getByPlaceholderText('Write your scene for today…'),
    ).toBeInTheDocument();
  });

  it('shows word count as user types', async () => {
    const user = userEvent.setup();
    render(<Journal />, { wrapper: makeWrapper() });
    const textarea = screen.getByPlaceholderText('Write your scene for today…');
    await user.type(textarea, 'Hello world');
    expect(screen.getByText('2 words')).toBeInTheDocument();
  });

  it('shows "1 word" (singular) for single word', async () => {
    const user = userEvent.setup();
    render(<Journal />, { wrapper: makeWrapper() });
    const textarea = screen.getByPlaceholderText('Write your scene for today…');
    await user.type(textarea, 'Cinematic');
    expect(screen.getByText('1 word')).toBeInTheDocument();
  });

  it('Save Entry button is disabled when textarea is empty', () => {
    render(<Journal />, { wrapper: makeWrapper() });
    const btn = screen.getByRole('button', { name: /save entry/i });
    expect(btn).toBeDisabled();
  });

  it('Save Entry button is enabled after typing', async () => {
    const user = userEvent.setup();
    render(<Journal />, { wrapper: makeWrapper() });
    const textarea = screen.getByPlaceholderText('Write your scene for today…');
    await user.type(textarea, 'A new day');
    const btn = screen.getByRole('button', { name: /save entry/i });
    expect(btn).not.toBeDisabled();
  });

  it('calls createEntry when form is submitted', async () => {
    const mutateAsync = vi.fn().mockResolvedValue({
      id: 99,
      raw_text: 'A new day',
      audio_path: null,
      mood_score: 0.5,
      tags: [],
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      audio_transcript: null,
      emotion_tags: [],
    });
    mockUseCreateEntry.mockReturnValue(makeMutationStub(mutateAsync));

    const user = userEvent.setup();
    render(<Journal />, { wrapper: makeWrapper() });
    const textarea = screen.getByPlaceholderText('Write your scene for today…');
    await user.type(textarea, 'A new day');
    await user.click(screen.getByRole('button', { name: /save entry/i }));

    expect(mutateAsync).toHaveBeenCalledOnce();
    const fd: FormData = mutateAsync.mock.calls[0][0];
    expect(fd.get('raw_text')).toBe('A new day');
  });

  it('renders past entries list', () => {
    const entry = {
      id: 1,
      raw_text: 'Past entry text',
      audio_path: null,
      mood_score: 0.6,
      tags: ['cinema'],
      created_at: '2024-01-01T10:00:00Z',
      updated_at: '2024-01-01T10:00:00Z',
      audio_transcript: null,
      emotion_tags: [],
    };
    mockUseEntries.mockReturnValue({
      ...emptyPaginatedQuery(),
      data: { pages: [{ items: [entry], next_cursor: null }], pageParams: [] },
    });

    render(<Journal />, { wrapper: makeWrapper() });
    expect(screen.getByText('Past Entries (1)')).toBeInTheDocument();
    expect(screen.getByText('Past entry text')).toBeInTheDocument();
  });

  it('toggles audio recorder section', async () => {
    const user = userEvent.setup();
    render(<Journal />, { wrapper: makeWrapper() });

    expect(screen.queryByRole('button', { name: /record audio/i })).toBeNull();

    await user.click(screen.getByText(/add voice recording/i));
    expect(screen.getByText(/record audio/i)).toBeInTheDocument();

    await user.click(screen.getByText(/hide audio/i));
    expect(screen.queryByRole('button', { name: /record audio/i })).toBeNull();
  });
});
