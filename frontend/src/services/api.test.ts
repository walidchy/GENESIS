import { ApiError, api, request } from './api';

function mockFetch(response: { ok?: boolean; status?: number; body?: string }) {
  const fn = vi.fn().mockResolvedValue({
    ok: response.ok ?? true,
    status: response.status ?? 200,
    text: () => Promise.resolve(response.body ?? ''),
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('api client', () => {
  it('prefixes requests with /api/v1 and parses JSON', async () => {
    const fetchMock = mockFetch({ body: JSON.stringify({ status: 'ok' }) });
    const result = await api.health();
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/health', expect.any(Object));
    expect(result).toEqual({ status: 'ok' });
  });

  it('maps the error envelope to ApiError', async () => {
    mockFetch({
      ok: false,
      status: 404,
      body: JSON.stringify({ error: { code: 'not_found', message: 'Run 9 does not exist' } }),
    });
    await expect(request('/runs/9')).rejects.toMatchObject({
      name: 'ApiError',
      status: 404,
      code: 'not_found',
      message: 'Run 9 does not exist',
    });
  });

  it('reports network failures as network_error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    const error = await request('/health').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe('network_error');
  });

  it('sends JSON content type only when a body is present', async () => {
    const fetchMock = mockFetch({ body: '{}' });
    await request('/x', { method: 'POST', body: JSON.stringify({ a: 1 }) });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect((init.headers as Record<string, string>)['Content-Type']).toBe('application/json');
  });
});
