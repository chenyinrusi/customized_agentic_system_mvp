import { describe, it, expect, beforeEach } from 'vitest';
import {
  createSession, deriveTitle, loadHistory, saveSessions, saveSession,
  deleteSession, setActiveSession, loadSettings, saveSettings,
  loadApiKeys, saveApiKeys,
} from '@/lib/storage';

// Mock localStorage
const store: Record<string, string> = {};
beforeEach(() => {
  Object.keys(store).forEach((k) => delete store[k]);
  Object.defineProperty(globalThis, 'localStorage', {
    value: {
      getItem: (key: string) => store[key] ?? null,
      setItem: (key: string, val: string) => { store[key] = val; },
      removeItem: (key: string) => { delete store[key]; },
      clear: () => { Object.keys(store).forEach((k) => delete store[k]); },
      length: 0,
      key: () => null,
    },
    writable: true,
  });
});

describe('createSession', () => {
  it('creates a session with defaults', () => {
    const s = createSession();
    expect(s.id).toBeTruthy();
    expect(s.title).toBe('New Chat');
    expect(s.messages).toEqual([]);
    expect(s.toolEvents).toEqual([]);
    expect(s.provider).toBe('deepseek');
    expect(s.model).toBe('');
  });

  it('accepts provider and model', () => {
    const s = createSession('openai', 'gpt-4o');
    expect(s.provider).toBe('openai');
    expect(s.model).toBe('gpt-4o');
  });
});

describe('deriveTitle', () => {
  it('uses short messages as-is', () => {
    expect(deriveTitle('Hello')).toBe('Hello');
  });

  it('truncates at 40 chars', () => {
    const long = 'a'.repeat(100);
    expect(deriveTitle(long).length).toBe(40);
    expect(deriveTitle(long)).toMatch(/\.\.\.$/);
  });

  it('strips newlines', () => {
    expect(deriveTitle('line1\nline2')).toBe('line1 line2');
  });
});

describe('loadHistory / saveSessions', () => {
  it('returns empty when nothing saved', () => {
    const h = loadHistory();
    expect(h.sessions).toEqual([]);
    expect(h.activeSessionId).toBeNull();
  });

  it('persists and retrieves sessions', () => {
    const s = createSession();
    s.title = 'Test Session';
    saveSessions([s]);
    const h = loadHistory();
    expect(h.sessions).toHaveLength(1);
    expect(h.sessions[0].title).toBe('Test Session');
  });
});

describe('deleteSession', () => {
  it('removes a session', () => {
    const s1 = createSession();
    const s2 = createSession();
    saveSessions([s1, s2]);
    deleteSession(s1.id);
    const h = loadHistory();
    expect(h.sessions).toHaveLength(1);
    expect(h.sessions[0].id).toBe(s2.id);
  });
});

describe('loadSettings / saveSettings', () => {
  it('returns defaults when nothing saved', () => {
    const s = loadSettings();
    expect(s.temperature).toBe(0.7);
    expect(s.maxTokens).toBe(4096);
    expect(s.systemPrompt).toContain('helpful AI assistant');
  });

  it('persists custom settings', () => {
    saveSettings({ temperature: 1.5, maxTokens: 2048, systemPrompt: 'Be concise.' });
    const s = loadSettings();
    expect(s.temperature).toBe(1.5);
    expect(s.maxTokens).toBe(2048);
    expect(s.systemPrompt).toBe('Be concise.');
  });

  it('merges partial settings with defaults', () => {
    store['agentic_chat_settings'] = JSON.stringify({ temperature: 0.5 });
    const s = loadSettings();
    expect(s.temperature).toBe(0.5);
    expect(s.maxTokens).toBe(4096); // default
  });
});

describe('setActiveSession', () => {
  it('persists active session id', () => {
    const s = createSession();
    setActiveSession(s.id);
    expect(loadHistory().activeSessionId).toBe(s.id);
  });
});

describe('loadApiKeys / saveApiKeys', () => {
  it('returns defaults when nothing saved', () => {
    const keys = loadApiKeys();
    expect(keys.deepseek).toBe('');
    expect(keys.openai).toBe('');
    expect(keys.gemini).toBe('');
  });

  it('persists and retrieves custom keys', () => {
    saveApiKeys({ deepseek: 'sk-ds-test', openai: 'sk-oa-test', gemini: 'gm-test' });
    const keys = loadApiKeys();
    expect(keys.deepseek).toBe('sk-ds-test');
    expect(keys.openai).toBe('sk-oa-test');
    expect(keys.gemini).toBe('gm-test');
  });

  it('merges partial keys with defaults', () => {
    store['agentic_api_keys'] = JSON.stringify({ deepseek: 'sk-partial' });
    const keys = loadApiKeys();
    expect(keys.deepseek).toBe('sk-partial');
    expect(keys.openai).toBe(''); // default
    expect(keys.gemini).toBe(''); // default
  });
});
