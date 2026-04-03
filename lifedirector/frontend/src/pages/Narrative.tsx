import { useState, useEffect, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { PageTransition } from '@/components/PageTransition';
import { useChapters, useGenerateChapter } from '@/hooks/useNarrative';
import { useSSE } from '@/hooks/useSSE';
import { useQueryClient } from '@tanstack/react-query';
import type { NarrativeChapter } from '@/lib/api';

// ── Constants ─────────────────────────────────────────────────────────────────

const ARC_STEPS = ['beginning', 'rising_action', 'climax', 'falling_action', 'resolution'];
const ARC_LABELS: Record<string, string> = {
  beginning:      'Beginning',
  rising_action:  'Rising Action',
  climax:         'Climax',
  falling_action: 'Falling Action',
  resolution:     'Resolution',
};
const STYLE_COLORS: Record<string, string> = {
  drama:         'text-blue-300 bg-blue-900/30 border-blue-700',
  thriller:      'text-red-300 bg-red-900/30 border-red-700',
  romance:       'text-pink-300 bg-pink-900/30 border-pink-700',
  coming_of_age: 'text-green-300 bg-green-900/30 border-green-700',
  documentary:   'text-slate-300 bg-slate-800/60 border-slate-600',
};

// ── Arc progress bar ──────────────────────────────────────────────────────────

function ArcProgress({ position }: { position: string }) {
  const step = ARC_STEPS.indexOf(position);
  return (
    <div className="flex items-center gap-2">
      {ARC_STEPS.map((s, i) => (
        <div key={s} className="flex items-center gap-2">
          <div
            className={`relative flex items-center justify-center w-6 h-6 rounded-full border transition-all duration-500 ${
              i < step
                ? 'border-amber-film bg-amber-film/20'
                : i === step
                ? 'border-amber-film bg-amber-film/40 ring-2 ring-amber-film/20'
                : 'border-navy-700 bg-navy-800'
            }`}
          >
            <div
              className={`w-2 h-2 rounded-full transition-all duration-500 ${
                i <= step ? 'bg-amber-film' : 'bg-navy-700'
              }`}
            />
          </div>
          {i < ARC_STEPS.length - 1 && (
            <div
              className={`h-px transition-all duration-500 ${
                i < step ? 'bg-amber-film w-8' : 'bg-navy-700 w-8'
              }`}
            />
          )}
        </div>
      ))}
      <span className="ml-2 text-xs font-mono text-slate-400">
        {ARC_LABELS[position] ?? position}
      </span>
    </div>
  );
}

// ── Streaming text display ────────────────────────────────────────────────────

function StreamingText({ text }: { text: string }) {
  return (
    <p className="text-slate-200 text-base leading-[1.85] whitespace-pre-wrap font-serif">
      {text}
      <motion.span
        className="inline-block w-0.5 h-4 bg-amber-film ml-0.5 align-text-bottom"
        animate={{ opacity: [1, 0] }}
        transition={{ duration: 0.6, repeat: Infinity }}
      />
    </p>
  );
}

// ── Chapter card (sidebar) ────────────────────────────────────────────────────

function ChapterMini({
  chapter,
  active,
  onClick,
}: {
  chapter: NarrativeChapter;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`w-full text-left p-3 rounded-lg border transition-all duration-200 ${
        active
          ? 'border-amber-film/50 bg-amber-film/8'
          : 'border-navy-700 hover:border-navy-600 bg-navy-900/50'
      }`}
    >
      <p
        className={`text-sm font-display truncate ${
          active ? 'text-amber-film' : 'text-slate-300'
        }`}
      >
        {chapter.title}
      </p>
      <p className="text-[10px] font-mono text-slate-600 mt-0.5">
        {new Date(chapter.created_at).toLocaleDateString()} ·{' '}
        {chapter.cinematic_style.replace('_', ' ')}
      </p>
    </button>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Narrative() {
  const [activeId, setActiveId] = useState<number | null>(null);
  const [streamingText, setStreamingText] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);

  const chaptersQuery = useChapters();
  const generateChapter = useGenerateChapter();
  const qc = useQueryClient();

  const allChapters = useMemo(
    () => chaptersQuery.data?.pages.flatMap((p) => p.items) ?? [],
    [chaptersQuery.data]
  );
  const chapter = allChapters.find((c) => c.id === activeId) ?? allChapters[0] ?? null;

  // SSE: receive streaming tokens
  useSSE((payload) => {
    if (payload.event === 'narrative.token') {
      setStreamingText((t) => t + (payload.data.token as string));
    }
    if (payload.event === 'narrative.complete') {
      setIsStreaming(false);
      setStreamingText('');
      qc.invalidateQueries({ queryKey: ['chapters'] });
    }
  });

  // Auto-select first chapter on load
  useEffect(() => {
    if (activeId === null && allChapters.length > 0) {
      setActiveId(allChapters[0].id);
    }
  }, [activeId, allChapters]);

  const handleGenerate = async () => {
    setStreamingText('');
    setIsStreaming(true);
    try {
      const newChapter = await generateChapter.mutateAsync();
      setActiveId(newChapter.id);
    } catch {
      setIsStreaming(false);
    }
  };

  return (
    <PageTransition>
      <div className="max-w-6xl mx-auto px-4 py-12">
        <div className="flex flex-col lg:flex-row gap-8">

          {/* ── Main chapter viewer ── */}
          <div className="flex-1 min-w-0 space-y-8">

            {/* Header row */}
            <div className="flex flex-wrap items-center justify-between gap-4">
              <motion.h1
                className="font-display text-4xl text-amber-film"
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.5 }}
              >
                Narrative
              </motion.h1>

              <button
                onClick={handleGenerate}
                disabled={generateChapter.isPending || isStreaming}
                className="btn-primary disabled:opacity-50 flex items-center gap-2"
              >
                {generateChapter.isPending || isStreaming ? (
                  <>
                    <motion.span
                      className="w-2 h-2 rounded-full bg-navy-950"
                      animate={{ scale: [1, 1.5, 1] }}
                      transition={{ duration: 0.8, repeat: Infinity }}
                    />
                    Generating…
                  </>
                ) : (
                  '+ Generate Chapter'
                )}
              </button>
            </div>

            {/* Streaming indicator */}
            <AnimatePresence>
              {isStreaming && streamingText && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="card border-amber-film/30 bg-navy-900/80"
                >
                  <div className="flex items-center gap-2 mb-4">
                    <motion.div
                      className="w-2 h-2 rounded-full bg-amber-film"
                      animate={{ opacity: [1, 0.3, 1] }}
                      transition={{ duration: 1, repeat: Infinity }}
                    />
                    <span className="text-xs font-mono text-amber-film/70">
                      Writing your cinematic chapter…
                    </span>
                  </div>
                  <StreamingText text={streamingText} />
                </motion.div>
              )}
            </AnimatePresence>

            {/* Chapter display */}
            <AnimatePresence mode="wait">
              {chapter && !isStreaming ? (
                <motion.div
                  key={chapter.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  transition={{ duration: 0.5 }}
                  className="space-y-6"
                >
                  {/* Cinematic header */}
                  <div className="card relative overflow-hidden">
                    <div className="absolute inset-0 bg-gradient-to-br from-amber-film/6 to-transparent pointer-events-none" />

                    {/* Style badge + arc */}
                    <div className="flex flex-wrap items-center gap-3 mb-5">
                      <span
                        className={`text-xs font-mono px-2.5 py-1 rounded-full border ${
                          STYLE_COLORS[chapter.cinematic_style] ?? STYLE_COLORS.documentary
                        }`}
                      >
                        {chapter.cinematic_style.replace('_', ' ')}
                      </span>
                      <ArcProgress position={chapter.arc_position} />
                    </div>

                    {/* Title */}
                    <h2 className="font-display text-3xl md:text-4xl text-slate-100 leading-tight mb-2">
                      {chapter.title}
                    </h2>
                    <p className="text-xs font-mono text-slate-500">
                      {new Date(chapter.created_at).toLocaleDateString('en-US', {
                        year: 'numeric',
                        month: 'long',
                        day: 'numeric',
                      })}
                    </p>
                  </div>

                  {/* Chapter image placeholder */}
                  {chapter.image_url ? (
                    <div className="rounded-lg overflow-hidden aspect-video">
                      <img
                        src={chapter.image_url}
                        alt={chapter.title}
                        className="w-full h-full object-cover"
                      />
                    </div>
                  ) : (
                    <div className="rounded-lg aspect-video bg-navy-900 border border-navy-800 flex items-center justify-center">
                      <span className="text-slate-700 text-sm font-mono">
                        🎬 Cinematic image will appear here
                      </span>
                    </div>
                  )}

                  {/* Content */}
                  <div className="card">
                    <p className="text-slate-200 text-base leading-[1.9] whitespace-pre-wrap"
                       style={{ fontFamily: '"Cormorant Garamond", Georgia, serif' }}>
                      {chapter.content}
                    </p>
                  </div>

                  {/* Emotion summary */}
                  <div className="card bg-navy-950/60 border-navy-800">
                    <p className="text-xs font-mono text-slate-500 uppercase tracking-widest mb-2">
                      Emotional Core
                    </p>
                    <p className="text-slate-400 text-sm italic leading-relaxed">
                      {chapter.emotion_summary}
                    </p>
                  </div>
                </motion.div>
              ) : !isStreaming && allChapters.length === 0 ? (
                <motion.div
                  key="empty"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="card flex flex-col items-center gap-4 py-20 text-center"
                >
                  <div className="text-5xl">📽️</div>
                  <h2 className="font-display text-xl text-slate-300">
                    Your first chapter awaits
                  </h2>
                  <p className="text-slate-500 text-sm max-w-sm">
                    Write journal entries and click "Generate Chapter" to create your cinematic narrative.
                  </p>
                </motion.div>
              ) : null}
            </AnimatePresence>
          </div>

          {/* ── Chapters sidebar ── */}
          {allChapters.length > 1 && (
            <aside className="w-full lg:w-64 shrink-0">
              <h3 className="text-xs font-mono text-slate-500 uppercase tracking-widest mb-3">
                All Chapters
              </h3>
              <div className="space-y-2 max-h-[70vh] overflow-y-auto pr-1">
                {allChapters.map((c) => (
                  <ChapterMini
                    key={c.id}
                    chapter={c}
                    active={c.id === (chapter?.id ?? -1)}
                    onClick={() => setActiveId(c.id)}
                  />
                ))}
                {chaptersQuery.hasNextPage && (
                  <button
                    onClick={() => chaptersQuery.fetchNextPage()}
                    className="btn-ghost w-full text-xs mt-2"
                  >
                    Load more
                  </button>
                )}
              </div>
            </aside>
          )}
        </div>
      </div>
    </PageTransition>
  );
}
