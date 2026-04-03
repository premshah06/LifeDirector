import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { PageTransition } from '@/components/PageTransition';
import { useEntries } from '@/hooks/useEntries';
import { useLatestChapter } from '@/hooks/useNarrative';

const ARC_LABELS: Record<string, { label: string; step: number }> = {
  beginning:      { label: 'Beginning',      step: 0 },
  rising_action:  { label: 'Rising Action',  step: 1 },
  climax:         { label: 'Climax',         step: 2 },
  falling_action: { label: 'Falling Action', step: 3 },
  resolution:     { label: 'Resolution',     step: 4 },
};

const STYLE_COLORS: Record<string, string> = {
  drama:         'text-blue-300 bg-blue-900/30 border-blue-800',
  thriller:      'text-red-300 bg-red-900/30 border-red-800',
  romance:       'text-pink-300 bg-pink-900/30 border-pink-800',
  coming_of_age: 'text-green-300 bg-green-900/30 border-green-800',
  documentary:   'text-slate-300 bg-slate-800/60 border-slate-700',
};

function ArcProgress({ position }: { position: string }) {
  const arc = ARC_LABELS[position] ?? { label: position, step: 0 };
  return (
    <div className="flex items-center gap-1.5">
      {Object.values(ARC_LABELS).map((a) => (
        <motion.div
          key={a.step}
          className={`h-1.5 rounded-full ${a.step <= arc.step ? 'bg-amber-film' : 'bg-navy-700'}`}
          initial={{ width: 16 }}
          animate={{ width: a.step <= arc.step ? 32 : 16 }}
          transition={{ duration: 0.5, delay: a.step * 0.08 }}
        />
      ))}
      <span className="ml-1 text-xs text-slate-400 font-mono">{arc.label}</span>
    </div>
  );
}

const container = {
  hidden: {},
  show: { transition: { staggerChildren: 0.1 } },
};
const item = {
  hidden: { opacity: 0, y: 16 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.45, ease: [0.22, 1, 0.36, 1] as [number, number, number, number] },
  },
};

export default function Home() {
  const entriesQuery = useEntries();
  const latestChapter = useLatestChapter();

  const totalEntries =
    entriesQuery.data?.pages.reduce((n, p) => n + p.items.length, 0) ?? '—';

  const chapter = latestChapter.data;
  const recentEntries = entriesQuery.data?.pages[0]?.items.slice(0, 5) ?? [];

  return (
    <PageTransition>
      <div className="max-w-5xl mx-auto px-4 py-14 space-y-14">

        {/* ── Hero ── */}
        <section className="text-center space-y-5">
          <motion.h1
            className="font-display text-6xl md:text-8xl text-amber-film leading-tight"
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
          >
            Your Life.
            <br />
            <span className="text-slate-200">Your Film.</span>
          </motion.h1>

          <motion.p
            className="text-slate-500 font-mono text-sm tracking-wide"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.35, duration: 0.5 }}
          >
            Journal daily · watch your story unfold
          </motion.p>

          <motion.div
            className="flex flex-wrap justify-center gap-3 pt-2"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.5, duration: 0.4 }}
          >
            <Link to="/journal" className="btn-primary text-base px-6 py-2.5">
              Write Today's Scene
            </Link>
            <Link to="/narrative" className="btn-ghost text-base px-6 py-2.5">
              Read Narrative
            </Link>
          </motion.div>
        </section>

        {/* ── Stats row ── */}
        <motion.section
          className="grid grid-cols-2 md:grid-cols-4 gap-4"
          variants={container}
          initial="hidden"
          animate="show"
        >
          {[
            { value: totalEntries, label: 'Journal entries' },
            { value: chapter ? '✓' : '—',         label: 'Narrative ready' },
            { value: chapter?.cinematic_style?.replace('_', ' ') ?? '—', label: 'Current style' },
            { value: chapter ? (ARC_LABELS[chapter.arc_position]?.label ?? '—') : '—', label: 'Arc position' },
          ].map(({ value, label }) => (
            <motion.div key={label} variants={item} className="card text-center py-5">
              <div className="font-display text-3xl text-amber-film">{value}</div>
              <div className="text-slate-500 text-[11px] font-mono mt-1 uppercase tracking-widest">
                {label}
              </div>
            </motion.div>
          ))}
        </motion.section>

        {/* ── Latest Chapter ── */}
        {chapter ? (
          <motion.section
            className="card relative overflow-hidden"
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.25, duration: 0.55 }}
          >
            {/* Ambient glow */}
            <div className="absolute inset-0 bg-gradient-to-br from-amber-film/8 via-transparent to-transparent pointer-events-none" />

            <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
              <div>
                <p className="text-xs font-mono text-slate-500 mb-1 uppercase tracking-wider">
                  Latest Chapter
                </p>
                <h2 className="font-display text-2xl text-slate-100">{chapter.title}</h2>
              </div>
              <span
                className={`text-xs font-mono px-2.5 py-1 rounded-full border ${
                  STYLE_COLORS[chapter.cinematic_style] ?? STYLE_COLORS.documentary
                }`}
              >
                {chapter.cinematic_style.replace('_', ' ')}
              </span>
            </div>

            <ArcProgress position={chapter.arc_position} />

            <p className="text-slate-300 text-sm leading-relaxed mt-5 line-clamp-5">
              {chapter.content}
            </p>

            <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
              <p className="text-xs text-slate-500 font-mono italic flex-1">
                {chapter.emotion_summary.slice(0, 100)}…
              </p>
              <Link to="/narrative" className="btn-ghost shrink-0">
                Read Full →
              </Link>
            </div>
          </motion.section>
        ) : (
          <motion.section
            className="card flex flex-col items-center gap-4 py-16 text-center"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.25 }}
          >
            <div className="text-5xl">🎬</div>
            <h2 className="font-display text-xl text-slate-300">No narrative yet</h2>
            <p className="text-slate-500 text-sm max-w-sm">
              Write a few journal entries and your cinematic chapter will be generated automatically.
            </p>
            <Link to="/journal" className="btn-primary">
              Start Writing
            </Link>
          </motion.section>
        )}

        {/* ── Recent Entries ── */}
        {recentEntries.length > 0 && (
          <section>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-slate-500 text-xs font-mono uppercase tracking-widest">
                Recent Entries
              </h3>
              <Link to="/journal" className="text-amber-film text-xs font-mono hover:underline">
                View all →
              </Link>
            </div>

            <div className="divide-y divide-navy-800">
              {recentEntries.map((entry, i) => (
                <motion.div
                  key={entry.id}
                  className="flex items-start gap-3 py-3"
                  initial={{ opacity: 0, x: -12 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.06 * i }}
                >
                  <div className="w-1.5 h-1.5 rounded-full bg-amber-film/70 mt-2 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-slate-300 text-sm line-clamp-1">
                      {entry.raw_text
                        ? entry.raw_text
                        : entry.audio_transcript?.transcript
                        ? `🎙 ${entry.audio_transcript.transcript}`
                        : '🎙 Audio entry (transcribing…)'}
                    </p>
                    <p className="text-slate-600 text-[11px] font-mono mt-0.5">
                      {new Date(entry.created_at).toLocaleString()}
                    </p>
                  </div>
                  {entry.mood_score !== null && (
                    <div
                      className="text-xs font-mono shrink-0 mt-0.5"
                      style={{
                        color: `hsl(${Math.round(entry.mood_score * 120)}, 60%, 65%)`,
                      }}
                    >
                      {Math.round(entry.mood_score * 10)}/10
                    </div>
                  )}
                </motion.div>
              ))}
            </div>
          </section>
        )}
      </div>
    </PageTransition>
  );
}
