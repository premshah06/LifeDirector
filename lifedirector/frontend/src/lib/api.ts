import axios from 'axios';

export const api = axios.create({ baseURL: '/api' });

// ── Types ─────────────────────────────────────────────────────────────────────

export interface AudioTranscript {
  transcript: string;
  confidence: number;
  duration_seconds: number;
  is_silent: boolean;
}

export interface EmotionTag {
  emotion: string;
  intensity: number;
  model_detected: boolean;
}

export interface JournalEntry {
  id: number;
  raw_text: string | null;
  audio_path: string | null;
  mood_score: number | null;
  tags: string[];
  created_at: string;
  updated_at: string;
  audio_transcript: AudioTranscript | null;
  emotion_tags: EmotionTag[];
}

export interface JournalEntryPage {
  items: JournalEntry[];
  next_cursor: string | null;
}

export interface NarrativeChapter {
  id: number;
  user_id: number;
  title: string;
  content: string;
  cinematic_style: string;
  arc_position: string;
  emotion_summary: string;
  image_url: string | null;
  created_at: string;
}

export interface NarrativeChapterPage {
  items: NarrativeChapter[];
  next_cursor: string | null;
}

// ── Entries ───────────────────────────────────────────────────────────────────

export const entriesApi = {
  list: (cursor?: string, limit = 20) =>
    api.get<JournalEntryPage>('/entries', { params: { cursor, limit } }),

  get: (id: number) =>
    api.get<JournalEntry>(`/entries/${id}`),

  create: (data: FormData) =>
    api.post<JournalEntry>('/entries', data, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),

  update: (id: number, data: Partial<{ raw_text: string; tags: string[]; mood_score: number }>) =>
    api.patch<JournalEntry>(`/entries/${id}`, data),

  delete: (id: number) =>
    api.delete(`/entries/${id}`),
};

// ── Chapters ──────────────────────────────────────────────────────────────────

export const chaptersApi = {
  list: (cursor?: string, limit = 10) =>
    api.get<NarrativeChapterPage>('/chapters', { params: { cursor, limit } }),

  get: (id: number) =>
    api.get<NarrativeChapter>(`/chapters/${id}`),

  generate: () =>
    api.post<NarrativeChapter>('/chapters/generate'),
};
