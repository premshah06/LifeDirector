import { describe, it, expect, vi, beforeEach } from 'vitest';
import { entriesApi, chaptersApi } from '../api';

// Use vi.hoisted so the mock instance is available to the factory and the test body
const mockAxios = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
}));

vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => mockAxios),
  },
}));

const entryFixture = {
  id: 1,
  raw_text: 'Test entry',
  audio_path: null,
  mood_score: 0.75,
  tags: ['work'],
  created_at: '2024-01-01T10:00:00Z',
  updated_at: '2024-01-01T10:00:00Z',
  audio_transcript: null,
  emotion_tags: [],
};

const pageFixture = { items: [entryFixture], next_cursor: null };

const chapterFixture = {
  id: 1,
  user_id: 1,
  title: 'The Morning Scene',
  content: 'He stood at the window.',
  cinematic_style: 'drama',
  arc_position: 'beginning',
  emotion_summary: 'Quiet hope.',
  image_url: null,
  created_at: '2024-01-01T10:00:00Z',
};

beforeEach(() => {
  vi.clearAllMocks();
});

// ── Entries API ───────────────────────────────────────────────────────────────

describe('entriesApi', () => {
  it('list() calls GET /entries with default limit', async () => {
    mockAxios.get.mockResolvedValueOnce({ data: pageFixture });
    const res = await entriesApi.list();
    expect(mockAxios.get).toHaveBeenCalledWith('/entries', {
      params: { cursor: undefined, limit: 20 },
    });
    expect(res.data.items).toHaveLength(1);
  });

  it('list() passes cursor and limit', async () => {
    mockAxios.get.mockResolvedValueOnce({ data: pageFixture });
    await entriesApi.list('abc123', 5);
    expect(mockAxios.get).toHaveBeenCalledWith('/entries', {
      params: { cursor: 'abc123', limit: 5 },
    });
  });

  it('get() calls GET /entries/:id', async () => {
    mockAxios.get.mockResolvedValueOnce({ data: entryFixture });
    await entriesApi.get(42);
    expect(mockAxios.get).toHaveBeenCalledWith('/entries/42');
  });

  it('create() posts FormData with multipart header', async () => {
    mockAxios.post.mockResolvedValueOnce({ data: entryFixture });
    const fd = new FormData();
    fd.append('raw_text', 'hello');
    await entriesApi.create(fd);
    expect(mockAxios.post).toHaveBeenCalledWith('/entries', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  });

  it('update() patches entry fields', async () => {
    mockAxios.patch.mockResolvedValueOnce({ data: entryFixture });
    await entriesApi.update(1, { raw_text: 'Updated', mood_score: 0.9 });
    expect(mockAxios.patch).toHaveBeenCalledWith('/entries/1', {
      raw_text: 'Updated',
      mood_score: 0.9,
    });
  });

  it('delete() calls DELETE /entries/:id', async () => {
    mockAxios.delete.mockResolvedValueOnce({ data: {} });
    await entriesApi.delete(7);
    expect(mockAxios.delete).toHaveBeenCalledWith('/entries/7');
  });
});

// ── Chapters API ──────────────────────────────────────────────────────────────

describe('chaptersApi', () => {
  it('list() calls GET /chapters with default limit 10', async () => {
    mockAxios.get.mockResolvedValueOnce({ data: { items: [chapterFixture], next_cursor: null } });
    await chaptersApi.list();
    expect(mockAxios.get).toHaveBeenCalledWith('/chapters', {
      params: { cursor: undefined, limit: 10 },
    });
  });

  it('get() calls GET /chapters/:id', async () => {
    mockAxios.get.mockResolvedValueOnce({ data: chapterFixture });
    await chaptersApi.get(3);
    expect(mockAxios.get).toHaveBeenCalledWith('/chapters/3');
  });

  it('generate() posts to /chapters/generate', async () => {
    mockAxios.post.mockResolvedValueOnce({ data: chapterFixture });
    const res = await chaptersApi.generate();
    expect(mockAxios.post).toHaveBeenCalledWith('/chapters/generate');
    expect(res.data.title).toBe('The Morning Scene');
  });
});
