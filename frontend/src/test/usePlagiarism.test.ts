/**
 * Tests for usePlagiarismScan (src/hooks/usePlagiarism.ts)
 *
 * The hook uses @tanstack/react-query mutations and manual polling via
 * setInterval.  We wrap renders in a QueryClientProvider; MSW serves the
 * API calls and waitFor observes the resulting state transitions.
 */

import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { renderHook, act, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import React from 'react';
import { usePlagiarismScan } from '../hooks/usePlagiarism';
import { server } from './mocks/server';

// ─── Helpers ───────────────────────────────────────────────────────────────

function createWrapper() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const Wrapper = ({ children }: { children: React.ReactNode }) =>
    React.createElement(QueryClientProvider, { client }, children);
  return Wrapper;
}

// ─── Tests ─────────────────────────────────────────────────────────────────

describe('usePlagiarismScan', () => {
  beforeEach(() => {
    localStorage.setItem(
      'tokens',
      JSON.stringify({ access: 'mock-access-token', refresh: 'mock-refresh-token' })
    );
  });

  afterEach(() => {
    localStorage.clear();
  });

  it('submitText mutation sets status to "submitting" synchronously', async () => {
    // Delay the response so the in-flight "submitting" state is observable
    server.use(
      http.post('http://localhost/api/plagiarism/check/', async () => {
        await new Promise((r) => setTimeout(r, 150));
        return HttpResponse.json({ scan_id: '123', status: 'submitted' }, { status: 202 });
      })
    );

    const { result } = renderHook(() => usePlagiarismScan(), {
      wrapper: createWrapper(),
    });

    // Status starts idle
    expect(result.current.status).toBe('idle');

    // Fire mutation without awaiting – captures the in-flight state
    await act(async () => {
      result.current.submitText.mutate('Some text to check for plagiarism');
    });

    // The setSubmitting() call inside mutationFn runs before the request resolves
    expect(result.current.status).toBe('submitting');
  });

  it('on success, pollScan is called and status becomes "processing"', async () => {
    const { result } = renderHook(() => usePlagiarismScan(), {
      wrapper: createWrapper(),
    });

    act(() => {
      result.current.submitText.mutate('Some text to check for plagiarism');
    });

    // Wait for the server round-trip (MSW returns scan_id:'123') → pollScan
    await waitFor(
      () => {
        expect(result.current.status).toBe('processing');
      },
      { timeout: 3000 }
    );

    // scanId should be populated by pollScan
    expect(result.current.scanId).toBe('123');
  });

  it('reset() clears all state back to idle', async () => {
    const { result } = renderHook(() => usePlagiarismScan(), {
      wrapper: createWrapper(),
    });

    // Drive the hook into a known non-idle state
    act(() => {
      result.current.submitText.mutate('Some text to check for plagiarism');
    });

    // Sanity: confirm we're past idle
    await waitFor(
      () => {
        expect(['submitting', 'processing']).toContain(result.current.status);
      },
      { timeout: 3000 }
    );

    // Now reset
    act(() => {
      result.current.reset();
    });

    expect(result.current.status).toBe('idle');
    expect(result.current.scanId).toBeNull();
    expect(result.current.results).toBeNull();
    expect(result.current.error).toBeNull();
  });
});
