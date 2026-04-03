import '@testing-library/jest-dom';

// ── Browser API stubs not provided by jsdom ───────────────────────────────────

// matchMedia
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }),
});

// ResizeObserver
global.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

// URL.createObjectURL / revokeObjectURL
global.URL.createObjectURL = vi.fn(() => 'blob:mock-url');
global.URL.revokeObjectURL = vi.fn();

// EventSource mock (SSE)
class MockEventSource {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;

  readyState = MockEventSource.OPEN;
  onmessage: ((e: MessageEvent) => void) | null = null;
  onerror: ((e: Event) => void) | null = null;

  constructor(public url: string) {
    MockEventSource._instances.push(this);
  }

  close() {
    this.readyState = MockEventSource.CLOSED;
  }

  // test helper — emit a message from this source
  _emit(data: string) {
    if (this.onmessage) {
      this.onmessage(new MessageEvent('message', { data }));
    }
  }

  _error() {
    if (this.onerror) {
      this.onerror(new Event('error'));
    }
  }

  static _instances: MockEventSource[] = [];
  static _reset() {
    MockEventSource._instances = [];
  }
}

vi.stubGlobal('EventSource', MockEventSource);

// MediaRecorder mock
class MockMediaRecorder {
  ondataavailable: ((e: BlobEvent) => void) | null = null;
  onstop: (() => void) | null = null;
  state: 'inactive' | 'recording' = 'inactive';

  constructor(public stream: MediaStream, public options?: MediaRecorderOptions) {
    MockMediaRecorder._instance = this;
  }

  start(_timeslice?: number) {
    this.state = 'recording';
  }

  stop() {
    this.state = 'inactive';
    // Emit one chunk then fire stop
    if (this.ondataavailable) {
      this.ondataavailable(
        Object.assign(new Event('dataavailable'), { data: new Blob(['audio'], { type: 'audio/webm' }) }) as BlobEvent,
      );
    }
    if (this.onstop) this.onstop();
  }

  static isTypeSupported(mime: string) {
    return mime === 'audio/webm;codecs=opus' || mime === 'audio/webm';
  }

  static _instance: MockMediaRecorder | null = null;
}

vi.stubGlobal('MediaRecorder', MockMediaRecorder);

// navigator.mediaDevices.getUserMedia mock
Object.defineProperty(navigator, 'mediaDevices', {
  writable: true,
  value: {
    getUserMedia: vi.fn(() =>
      Promise.resolve({
        getTracks: () => [{ stop: vi.fn() }],
      } as unknown as MediaStream),
    ),
  },
});
