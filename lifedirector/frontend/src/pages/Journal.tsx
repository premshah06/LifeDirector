import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { PageTransition } from '@/components/PageTransition';
import { useEntries, useCreateEntry, useDeleteEntry } from '@/hooks/useEntries';
import { useAudioRecorder, formatDuration } from '@/hooks/useAudioRecorder';
import { useSSE } from '@/hooks/useSSE';
import type { JournalEntry } from '@/lib/api';

// ── Mood slider ────────────────────────────────────────────────────────────────

function MoodSlider({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const pct = Math.round(value * 100);
  const hue = Math.round(value * 120); // 0 = red, 60 = yellow, 120 = green
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs font-mono text-slate-500 w-14">Mood {pct}%</span>
      <input
        type="range"
        min={0}
        max={100}
        value={pct}
        onChange={(e) => onChange(Number(e.target.value) / 100)}
        className="flex-1 accent-amber-400 h-1.5 appearance-none cursor-pointer"
        style={{ accentColor: `hsl(${hue}, 65%, 55%)` }}
      />
      <span className="text-lg">
        {value < 0.33 ? '😞' : value < 0.66 ? '😐' : '😊'}
      </span>
    </div>
  );
}

// ── Tags input ─────────────────────────────────────────────────────────────────

function TagsInput({ tags, onChange }: { tags: string[]; onChange: (t: string[]) => void }) {
  const [input, setInput] = useState('');

  const add = (raw: string) => {
    const tag = raw.trim().toLowerCase().replace(/\s+/g, '-');
    if (tag && !tags.includes(tag) && tags.length < 10) {
      onChange([...tags, tag]);
    }
    setInput('');
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {tags.map((t) => (
        <span
          key={t}
          className="flex items-center gap-1 bg-navy-800 border border-navy-700 text-amber-film
                     text-xs font-mono px-2 py-0.5 rounded-full"
        >
          {t}
          <button
            onClick={() => onChange(tags.filter((x) => x !== t))}
            className="text-slate-500 hover:text-slate-300 leading-none ml-0.5"
          >
            ×
          </button>
        </span>
      ))}
      <input
        className="bg-transparent text-xs font-mono text-slate-300 outline-none placeholder:text-slate-600
                   min-w-[80px]"
        placeholder="+ add tag"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ',') {
            e.preventDefault();
            add(input);
          }
          if (e.key === 'Backspace' && !input && tags.length > 0) {
            onChange(tags.slice(0, -1));
          }
        }}
        onBlur={() => input && add(input)}
      />
    </div>
  );
}

// ── Audio recorder widget ──────────────────────────────────────────────────────

function AudioRecorderInner({ onBlob }: { onBlob: (blob: Blob | null) => void }) {
  const { state, audioBlob, audioUrl, duration, error, start, stop, clear } =
    useAudioRecorder();

  // Propagate to parent whenever blob changes
  useEffect(() => {
    onBlob(audioBlob);
  }, [audioBlob, onBlob]);

  const handleClear = () => {
    clear();
    onBlob(null);
  };

  return (
    <div className="space-y-3">
      {error && (
        <p className="text-red-400 text-xs font-mono">{error}</p>
      )}

      <div className="flex items-center gap-3">
        {state === 'idle' && (
          <button
            type="button"
            onClick={start}
            className="btn-ghost flex items-center gap-2"
          >
            <span className="w-2 h-2 rounded-full bg-red-500" />
            Record Audio
          </button>
        )}

        {state === 'recording' && (
          <>
            <button
              type="button"
              onClick={stop}
              className="flex items-center gap-2 bg-red-900/40 border border-red-700 text-red-300
                         font-mono text-sm px-4 py-2 rounded hover:bg-red-900/60 transition-colors"
            >
              <span className="w-2 h-2 rounded bg-red-400 animate-pulse" />
              Stop — {formatDuration(duration)}
            </button>
          </>
        )}

        {state === 'done' && audioUrl && (
          <>
            <audio controls src={audioUrl} className="h-8 flex-1" />
            <button
              type="button"
              onClick={handleClear}
              className="text-slate-500 hover:text-slate-300 font-mono text-xs"
            >
              Remove
            </button>
          </>
        )}
      </div>

      {state === 'recording' && (
        <div className="flex gap-0.5">
          {Array.from({ length: 20 }).map((_, i) => (
            <motion.div
              key={i}
              className="w-1 bg-red-400/70 rounded-full"
              animate={{ height: [4, 8 + Math.random() * 16, 4] }}
              transition={{
                duration: 0.4 + Math.random() * 0.4,
                repeat: Infinity,
                delay: i * 0.05,
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// ── Entry card ─────────────────────────────────────────────────────────────────

function EntryCard({
  entry,
  onDelete,
  transcribing,
}: {
  entry: JournalEntry;
  onDelete: (id: number) => void;
  transcribing: boolean;
}) {
  const text = entry.raw_text
    ?? entry.audio_transcript?.transcript
    ?? (transcribing ? 'Transcribing audio…' : '🎙 Audio entry');

  const hue = entry.mood_score !== null ? Math.round(entry.mood_score * 120) : null;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, height: 0 }}
      className="card flex gap-4 group"
    >
      {/* Mood accent */}
      {hue !== null && (
        <div
          className="w-1 rounded-full shrink-0 self-stretch"
          style={{ backgroundColor: `hsl(${hue}, 55%, 50%)` }}
        />
      )}

      <div className="flex-1 min-w-0 space-y-1">
        <p className="text-slate-300 text-sm leading-relaxed line-clamp-3">{text}</p>

        <div className="flex flex-wrap items-center gap-2 mt-2">
          <span className="text-slate-600 text-xs font-mono">
            {new Date(entry.created_at).toLocaleString()}
          </span>
          {entry.audio_path && (
            <span className="text-xs font-mono text-slate-500">🎙 audio</span>
          )}
          {entry.tags.map((t) => (
            <span
              key={t}
              className="text-xs font-mono text-amber-film/70 bg-amber-film/5 px-1.5 rounded"
            >
              {t}
            </span>
          ))}
          {transcribing && (
            <span className="text-xs font-mono text-slate-500 animate-pulse">
              transcribing…
            </span>
          )}
        </div>
      </div>

      <button
        onClick={() => onDelete(entry.id)}
        className="text-slate-700 hover:text-red-400 opacity-0 group-hover:opacity-100
                   transition-all duration-200 shrink-0 text-lg leading-none mt-0.5"
        aria-label="Delete entry"
      >
        ×
      </button>
    </motion.div>
  );
}

// ── Main page ──────────────────────────────────────────────────────────────────

export default function Journal() {
  const [text, setText] = useState('');
  const [moodScore, setMoodScore] = useState(0.5);
  const [tags, setTags] = useState<string[]>([]);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [showAudio, setShowAudio] = useState(false);
  const [transcribingIds, setTranscribingIds] = useState<Set<number>>(new Set());
  const [success, setSuccess] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const entriesQuery = useEntries();
  const createEntry = useCreateEntry();
  const deleteEntry = useDeleteEntry();

  // SSE: track transcription completions
  useSSE((payload) => {
    if (payload.event === 'transcription.complete') {
      const { entry_id } = payload.data as { entry_id: number };
      setTranscribingIds((ids) => {
        const next = new Set(ids);
        next.delete(entry_id);
        return next;
      });
      entriesQuery.refetch();
    }
  });

  const allEntries = entriesQuery.data?.pages.flatMap((p) => p.items) ?? [];
  const wordCount = text.trim().split(/\s+/).filter(Boolean).length;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim() && !audioBlob) return;

    const fd = new FormData();
    if (text.trim()) fd.append('raw_text', text.trim());
    fd.append('mood_score', String(moodScore));
    if (tags.length > 0) tags.forEach((t) => fd.append('tags', t));
    if (audioBlob) {
      fd.append('audio', audioBlob, 'recording.webm');
    }

    try {
      const entry = await createEntry.mutateAsync(fd);
      if (audioBlob) {
        setTranscribingIds((ids) => new Set([...ids, entry.id]));
      }
      setText('');
      setTags([]);
      setMoodScore(0.5);
      setAudioBlob(null);
      setShowAudio(false);
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
      textareaRef.current?.focus();
    } catch {
      // Error visible via createEntry.error
    }
  };

  return (
    <PageTransition>
      <div className="max-w-3xl mx-auto px-4 py-12 space-y-10">

        {/* ── Header ── */}
        <div>
          <motion.h1
            className="font-display text-4xl text-amber-film"
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.5 }}
          >
            Journal
          </motion.h1>
          <p className="text-slate-500 text-sm font-mono mt-1">
            {new Date().toLocaleDateString('en-US', {
              weekday: 'long',
              year: 'numeric',
              month: 'long',
              day: 'numeric',
            })}
          </p>
        </div>

        {/* ── Entry composer ── */}
        <motion.form
          onSubmit={handleSubmit}
          className="card space-y-5"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
        >
          <div className="relative">
            <textarea
              ref={textareaRef}
              className="input h-44 resize-none text-base leading-relaxed"
              placeholder="Write your scene for today…"
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <span className="absolute bottom-2 right-3 text-[10px] font-mono text-slate-600">
              {wordCount} {wordCount === 1 ? 'word' : 'words'}
            </span>
          </div>

          <MoodSlider value={moodScore} onChange={setMoodScore} />

          <TagsInput tags={tags} onChange={setTags} />

          {/* Audio section */}
          <div>
            <button
              type="button"
              onClick={() => setShowAudio((v) => !v)}
              className="text-xs font-mono text-slate-500 hover:text-amber-film transition-colors"
            >
              {showAudio ? '▾ Hide audio' : '▸ Add voice recording'}
            </button>

            <AnimatePresence>
              {showAudio && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: 'auto', opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  className="overflow-hidden mt-3"
                >
                  <AudioRecorderInner onBlob={setAudioBlob} />
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Submit row */}
          <div className="flex items-center gap-3 pt-1">
            <button
              type="submit"
              disabled={createEntry.isPending || (!text.trim() && !audioBlob)}
              className="btn-primary disabled:opacity-50"
            >
              {createEntry.isPending ? 'Saving…' : 'Save Entry'}
            </button>

            {createEntry.isError && (
              <span className="text-red-400 text-xs font-mono">
                Failed to save. Try again.
              </span>
            )}

            <AnimatePresence>
              {success && (
                <motion.span
                  initial={{ opacity: 0, x: 8 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0 }}
                  className="text-green-400 text-xs font-mono"
                >
                  ✓ Saved! Narrative generating…
                </motion.span>
              )}
            </AnimatePresence>
          </div>
        </motion.form>

        {/* ── Entries list ── */}
        {allEntries.length > 0 && (
          <section>
            <h2 className="text-slate-500 text-xs font-mono uppercase tracking-widest mb-4">
              Past Entries ({allEntries.length})
            </h2>

            <AnimatePresence mode="popLayout">
              <div className="space-y-3">
                {allEntries.map((entry) => (
                  <EntryCard
                    key={entry.id}
                    entry={entry}
                    transcribing={transcribingIds.has(entry.id)}
                    onDelete={(id) => deleteEntry.mutate(id)}
                  />
                ))}
              </div>
            </AnimatePresence>

            {entriesQuery.hasNextPage && (
              <button
                onClick={() => entriesQuery.fetchNextPage()}
                disabled={entriesQuery.isFetchingNextPage}
                className="btn-ghost w-full mt-4 text-sm"
              >
                {entriesQuery.isFetchingNextPage ? 'Loading…' : 'Load more'}
              </button>
            )}
          </section>
        )}

        {allEntries.length === 0 && !entriesQuery.isLoading && (
          <div className="text-center py-12 text-slate-600 font-mono text-sm">
            No entries yet. Write your first scene above.
          </div>
        )}
      </div>
    </PageTransition>
  );
}
