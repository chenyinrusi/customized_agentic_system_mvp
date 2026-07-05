import { describe, it, expect, vi } from 'vitest';
import { getApiKey, setApiKey, clearApiKey, AuthError } from '@/lib/api';

const store: Record<string, string> = {};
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

describe('AuthError', () => {
  it('creates with default message', () => {
    const e = new AuthError();
    expect(e.message).toBe('Authentication required');
    expect(e.name).toBe('AuthError');
  });

  it('creates with custom message', () => {
    const e = new AuthError('Custom error');
    expect(e.message).toBe('Custom error');
  });
});

describe('getApiKey / setApiKey / clearApiKey', () => {
  it('returns empty string when not set', () => {
    expect(getApiKey()).toBe('');
  });

  it('returns stored key after setApiKey', () => {
    setApiKey('test-key-123');
    expect(getApiKey()).toBe('test-key-123');
  });

  it('clears key after clearApiKey', () => {
    setApiKey('test-key-123');
    clearApiKey();
    expect(getApiKey()).toBe('');
  });
});
