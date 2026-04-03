import { motion } from 'framer-motion';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  ReferenceLine,
} from 'recharts';
import { PageTransition } from '@/components/PageTransition';
import { useEntries } from '@/hooks/useEntries';
import { useChapters } from '@/hooks/useNarrative';
import type { NarrativeChapter } from '@/lib/api';

const ARC_LABELS: Record<string, string> = {
  beginning:      'Beginning',
  rising_action:  'Rising',
  climax:         'Climax',
  falling_action: 'Falling',
  resolution:     'Resolution',
};

const STYLE_COLORS: Record<string, string> = {
  drama:         '#93c5fd',
  thriller:      '#fca5a5',
  romance:       '#f9a8d4',
  coming_of_age: '#86efac',
  documentary:   '#94a3b8',
};

// ── Custom tooltip ────────────────────────────────────────────────────────────

function MoodTooltip({ active, payload, label }: {
  active?: boolean;
  payload?: Array<{ value: number }>;
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  const score = payload[0].value;
  const hue = Math.round(score * 1.2); // 0–100 → 0–120 hue
  return (
    <div className="bg-navy-800 border border-navy-700 rounded-lg px-3 py-2 shadow-xl text-xs font-mono">
      <p className="text-slate-400 mb-1">{label}</p>
      <p style={{ color: `hsl(${hue}, 65%, 65%)` }}>
        Mood: {score}/100
      </p>
    </div>
  );
}

// ── Chapter card (timeline) ───────────────────────────────────────────────────

function ChapterCard({ chapter, index }: { chapter: NarrativeChapter; index: number }) {
  const color = STYLE_COLORS[chapter.cinematic_style] ?? '#94a3b8';
  return (
    <motion.div
      initial={{ opacity: 0, x: index % 2 === 0 ? -20 : 20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: index * 0.07, duration: 0.45 }}
      className="flex gap-4"
    >
      {/* Timeline line + dot */}
      <div className="flex flex-col items-center shrink-0">
        <div
          className="w-3 h-3 rounded-full border-2 mt-1.5 shrink-0"
          style={{ borderColor: color, backgroundColor: `${color}22` }}
        />
        {index > 0 && (
          <div className="w-px flex-1 bg-navy-800 mt-1" />
        )}
      </div>

      {/* Card */}
      <div className="card flex-1 mb-4">
        <div className="flex flex-wrap items-start justify-between gap-2 mb-2">
          <h3 className="font-display text-lg text-slate-100">{chapter.title}</h3>
          <div className="flex items-center gap-2">
            <span
              className="text-[10px] font-mono px-2 py-0.5 rounded-full border"
              style={{ color, borderColor: `${color}44`, backgroundColor: `${color}11` }}
            >
              {chapter.cinematic_style.replace('_', ' ')}
            </span>
            <span className="text-[10px] font-mono text-slate-600">
              {ARC_LABELS[chapter.arc_position] ?? chapter.arc_position}
            </span>
          </div>
        </div>

        <p className="text-slate-400 text-sm leading-relaxed line-clamp-3">
          {chapter.content}
        </p>

        <p className="text-xs text-slate-600 font-mono mt-3">
          {new Date(chapter.created_at).toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
          })}
        </p>
      </div>
    </motion.div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Timeline() {
  const entriesQuery = useEntries();
  const chaptersQuery = useChapters();

  const allEntries = entriesQuery.data?.pages.flatMap((p) => p.items) ?? [];
  const allChapters = chaptersQuery.data?.pages.flatMap((p) => p.items) ?? [];

  // Build mood chart data (reverse to chronological order)
  const moodData = [...allEntries]
    .filter((e) => e.mood_score !== null)
    .reverse()
    .map((e) => ({
      date: new Date(e.created_at).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
      }),
      mood: Math.round((e.mood_score ?? 0.5) * 100),
    }));

  return (
    <PageTransition>
      <div className="max-w-4xl mx-auto px-4 py-12 space-y-14">

        {/* ── Header ── */}
        <motion.div
          initial={{ opacity: 0, y: -16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <h1 className="font-display text-4xl text-amber-film">Timeline</h1>
          <p className="text-slate-500 text-sm font-mono mt-1">
            Your life arc — {allEntries.length} entries · {allChapters.length} chapters
          </p>
        </motion.div>

        {/* ── Mood Chart ── */}
        {moodData.length > 1 ? (
          <motion.section
            className="card"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.15 }}
          >
            <h2 className="text-xs font-mono text-slate-500 uppercase tracking-widest mb-6">
              Mood Over Time
            </h2>
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={moodData} margin={{ top: 4, right: 16, bottom: 4, left: 0 }}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="#1a3060"
                  vertical={false}
                />
                <XAxis
                  dataKey="date"
                  tick={{ fill: '#475569', fontSize: 10, fontFamily: 'monospace' }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 100]}
                  tick={{ fill: '#475569', fontSize: 10, fontFamily: 'monospace' }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v: number) => `${v}%`}
                />
                <Tooltip content={<MoodTooltip />} />
                <ReferenceLine y={50} stroke="#1a3060" strokeDasharray="4 4" />
                <Line
                  type="monotone"
                  dataKey="mood"
                  stroke="#d4a853"
                  strokeWidth={2}
                  dot={{ fill: '#d4a853', r: 3, strokeWidth: 0 }}
                  activeDot={{ r: 5, fill: '#f0c96b' }}
                />
              </LineChart>
            </ResponsiveContainer>
          </motion.section>
        ) : moodData.length === 0 ? null : (
          <div className="card text-center py-8 text-slate-600 text-sm font-mono">
            Add more entries to see your mood chart
          </div>
        )}

        {/* ── Chapters Timeline ── */}
        {allChapters.length > 0 ? (
          <section>
            <h2 className="text-xs font-mono text-slate-500 uppercase tracking-widest mb-6">
              Story Chapters
            </h2>
            <div className="space-y-0">
              {allChapters.map((chapter, i) => (
                <ChapterCard key={chapter.id} chapter={chapter} index={i} />
              ))}
            </div>

            {chaptersQuery.hasNextPage && (
              <button
                onClick={() => chaptersQuery.fetchNextPage()}
                disabled={chaptersQuery.isFetchingNextPage}
                className="btn-ghost w-full mt-4"
              >
                {chaptersQuery.isFetchingNextPage ? 'Loading…' : 'Load more chapters'}
              </button>
            )}
          </section>
        ) : (
          <div className="card text-center py-16 space-y-3">
            <div className="text-4xl">📜</div>
            <p className="font-display text-xl text-slate-400">No chapters yet</p>
            <p className="text-slate-600 text-sm">
              Your narrative timeline will appear here as chapters are generated.
            </p>
          </div>
        )}
      </div>
    </PageTransition>
  );
}
