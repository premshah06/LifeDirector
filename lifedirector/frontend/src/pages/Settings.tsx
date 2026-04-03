import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { PageTransition } from '@/components/PageTransition';

const MODELS = [
  { value: 'llama3.2',      label: 'Llama 3.2',      desc: 'Fast, high quality (recommended)' },
  { value: 'mistral-nemo',  label: 'Mistral Nemo',   desc: 'Longer context, more creative' },
  { value: 'gemma2',        label: 'Gemma 2',         desc: 'Google model, balanced' },
];

const REMINDER_OPTIONS = [
  { value: 'daily',   label: 'Daily',    desc: 'Every morning' },
  { value: 'weekly',  label: 'Weekly',   desc: 'Once a week' },
  { value: 'off',     label: 'Off',      desc: 'No reminders' },
];

function RadioGroup<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: { value: T; label: string; desc: string }[];
  value: string;
  onChange: (v: T) => void;
}) {
  return (
    <div>
      <p className="text-xs font-mono text-slate-500 uppercase tracking-widest mb-3">{label}</p>
      <div className="space-y-2">
        {options.map((opt) => (
          <button
            key={opt.value}
            type="button"
            onClick={() => onChange(opt.value)}
            className={`w-full text-left px-4 py-3 rounded-lg border transition-all duration-200 ${
              value === opt.value
                ? 'border-amber-film/50 bg-amber-film/8 text-amber-film'
                : 'border-navy-700 hover:border-navy-600 text-slate-300'
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-sm">{opt.label}</span>
              <motion.div
                className="w-4 h-4 rounded-full border-2 flex items-center justify-center"
                animate={{
                  borderColor: value === opt.value ? '#d4a853' : '#1a3060',
                }}
              >
                {value === opt.value && (
                  <motion.div
                    className="w-2 h-2 rounded-full bg-amber-film"
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    transition={{ type: 'spring', stiffness: 500, damping: 30 }}
                  />
                )}
              </motion.div>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">{opt.desc}</p>
          </button>
        ))}
      </div>
    </div>
  );
}

export default function Settings() {
  const [model, setModel] = useState('llama3.2');
  const [reminder, setReminder] = useState<'daily' | 'weekly' | 'off'>('daily');
  const [saved, setSaved] = useState(false);

  const handleSave = () => {
    // Preferences stored locally — future versions will persist to backend
    localStorage.setItem('ld_model', model);
    localStorage.setItem('ld_reminder', reminder);
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  return (
    <PageTransition>
      <div className="max-w-2xl mx-auto px-4 py-12 space-y-10">

        <motion.div
          initial={{ opacity: 0, y: -16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <h1 className="font-display text-4xl text-amber-film">Settings</h1>
          <p className="text-slate-500 text-sm font-mono mt-1">Configure your narrative engine</p>
        </motion.div>

        <motion.div
          className="space-y-8"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
        >
          <div className="card space-y-8">
            <RadioGroup
              label="Narrative Model"
              options={MODELS}
              value={model}
              onChange={setModel}
            />

            <div className="border-t border-navy-800" />

            <RadioGroup
              label="Journal Reminder"
              options={REMINDER_OPTIONS}
              value={reminder}
              onChange={(v) => setReminder(v as 'daily' | 'weekly' | 'off')}
            />
          </div>

          {/* About section */}
          <div className="card bg-navy-950/60 border-navy-800 space-y-3">
            <h2 className="text-xs font-mono text-slate-500 uppercase tracking-widest">
              About
            </h2>
            <div className="space-y-1.5 text-sm font-mono text-slate-400">
              <p>LifeDirector v0.1.0</p>
              <p className="text-slate-600">AI-powered personal narrative engine</p>
              <p className="text-slate-600">
                Narrative model: <span className="text-slate-400">{model}</span>
              </p>
            </div>
          </div>

          {/* Save button */}
          <div className="flex items-center gap-4">
            <button onClick={handleSave} className="btn-primary px-8">
              Save Preferences
            </button>

            <AnimatePresence>
              {saved && (
                <motion.span
                  initial={{ opacity: 0, x: 6 }}
                  animate={{ opacity: 1, x: 0 }}
                  exit={{ opacity: 0 }}
                  className="text-green-400 text-sm font-mono"
                >
                  ✓ Saved
                </motion.span>
              )}
            </AnimatePresence>
          </div>
        </motion.div>
      </div>
    </PageTransition>
  );
}
