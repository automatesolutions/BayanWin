import { test, expect, request } from '@playwright/test';

// Read-only API checks. The only POST is /api/predict with dry_run=true, which runs the
// models and writes nothing. Never remove dry_run=true: a real call adds prediction rows
// to production and skews the accuracy data.
const API = process.env.API_URL || 'https://lof-backend-ahudt5x76q-as.a.run.app';
const GAMES = ['ultra_lotto_6_58', 'grand_lotto_6_55', 'super_lotto_6_49', 'mega_lotto_6_45', 'lotto_6_42'];
const MAX: Record<string, number> = {
  ultra_lotto_6_58: 58, grand_lotto_6_55: 55, super_lotto_6_49: 49, mega_lotto_6_45: 45, lotto_6_42: 42,
};
const CORE = ['XGBoost', 'DecisionTree', 'MarkovChain', 'AnomalyDetection', 'NashHotFilter', 'DRL'];

// Two games per week, rotating by ISO week number.
const week = Math.floor(Date.now() / (7 * 24 * 3600 * 1000));
const PREDICT_GAMES = [GAMES[week % 5], GAMES[(week + 2) % 5]];

const validTicket = (nums: unknown, max: number) =>
  Array.isArray(nums) && nums.length === 6 && new Set(nums).size === 6 &&
  nums.every((n) => Number.isInteger(n) && n >= 1 && n <= max);

test('health and games', async () => {
  const api = await request.newContext({ baseURL: API });
  expect((await api.get('/api/health')).ok()).toBeTruthy();
  const games = await (await api.get('/api/games')).json();
  const ids = (Array.isArray(games) ? games : games.games).map((g: any) => g.id);
  expect(ids.sort()).toEqual([...GAMES].sort());
});

for (const g of GAMES) {
  test(`read endpoints ${g}`, async () => {
    const api = await request.newContext({ baseURL: API });
    const res = await (await api.get(`/api/results/${g}?page=1&limit=10`)).json();
    expect(res.results.length).toBeGreaterThan(0);
    expect(validTicket(res.results[0].numbers, MAX[g])).toBeTruthy();
    for (const path of [`/api/stats/${g}`, `/api/stats/${g}/gaussian`, `/api/predictions/${g}?limit=5`]) {
      const r = await api.get(path);
      expect(r.ok(), path).toBeTruthy();
    }
  });
}

for (const g of PREDICT_GAMES) {
  test(`dry-run predict ${g}`, async () => {
    const api = await request.newContext({ baseURL: API, timeout: 180_000 });
    // Safety: an older backend ignores dry_run and would WRITE predictions. Only POST
    // when this revision's OpenAPI schema declares the dry_run parameter.
    const spec = await (await api.get('/openapi.json')).json();
    const params = spec.paths?.['/api/predict/{game_type}']?.post?.parameters ?? [];
    expect(params.some((p: any) => p.name === 'dry_run'), 'backend has no dry_run flag; refusing to POST').toBeTruthy();
    const r = await api.post(`/api/predict/${g}?dry_run=true`);
    expect(r.ok()).toBeTruthy();
    const body = await r.json();
    expect(body.dry_run).toBe(true);
    for (const m of CORE) {
      const p = body.predictions[m];
      expect(p?.error, `${m} error`).toBeUndefined();
      expect(validTicket(p.numbers, MAX[g]), `${m} ticket ${p.numbers}`).toBeTruthy();
      expect(p.prediction_id ?? null, `${m} must not be saved`).toBeNull();
    }
  });
}
