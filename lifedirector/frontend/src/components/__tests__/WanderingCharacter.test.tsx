import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, act } from '@testing-library/react';
import { WanderingCharacter } from '../WanderingCharacter';

// Mock framer-motion to avoid animation complexity in tests
vi.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }: any) => <div {...props}>{children}</div>,
    span: ({ children, ...props }: any) => <span {...props}>{children}</span>,
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}));

describe('WanderingCharacter', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    // Set a desktop-sized window so the component renders (it returns null on < 640px)
    Object.defineProperty(window, 'innerWidth', { writable: true, value: 1280 });
    Object.defineProperty(window, 'innerHeight', { writable: true, value: 800 });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('renders the SVG character', () => {
    const { container } = render(<WanderingCharacter />);
    const svg = container.querySelector('svg');
    expect(svg).not.toBeNull();
    expect(svg?.getAttribute('viewBox')).toBe('0 0 40 56');
  });

  it('renders with aria-hidden on the SVG (decorative)', () => {
    const { container } = render(<WanderingCharacter />);
    const svg = container.querySelector('svg');
    expect(svg?.getAttribute('aria-hidden')).toBe('true');
  });

  it('renders a fixed-position wrapper with pointer-events-none class', () => {
    const { container } = render(<WanderingCharacter />);
    const wrapper = container.firstElementChild as HTMLElement;
    // Tailwind class — not reflected as an inline style in jsdom
    expect(wrapper.className).toContain('pointer-events-none');
  });

  it('returns null on small screens (< 640px)', () => {
    Object.defineProperty(window, 'innerWidth', { writable: true, value: 375 });
    const { container } = render(<WanderingCharacter />);
    expect(container.firstChild).toBeNull();
  });

  it('schedules a walk and updates position after 11 seconds', () => {
    const { container } = render(<WanderingCharacter />);
    const wrapperBefore = container.firstElementChild as HTMLElement;
    const leftBefore = wrapperBefore?.style.left;

    act(() => {
      vi.advanceTimersByTime(11000);
    });

    const wrapperAfter = container.firstElementChild as HTMLElement;
    const leftAfter = wrapperAfter?.style.left;
    // The walk timer fires within 4–10s so position must differ from init
    expect(leftAfter).not.toBe(leftBefore);
  });
});
