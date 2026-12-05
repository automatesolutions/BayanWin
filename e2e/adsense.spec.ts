import { test, expect, request } from '@playwright/test';

// What the AdSense crawler needs (see frontend/nginx.conf, 2026-12-05):
// www must answer 200 itself, not redirect to another host.
const AGENT = 'Mozilla/5.0 (compatible; Mediapartners-Google/2.1; +http://www.google.com/bot.html)';
const HOSTS = ['https://bayanwin.net', 'https://www.bayanwin.net'];
const PAGES = ['/', '/about', '/methodology', '/blog/nash-hotfilter'];

for (const host of HOSTS) {
  for (const path of PAGES) {
    test(`${host}${path} answers 200 with a canonical to the apex`, async () => {
      const ctx = await request.newContext({ userAgent: AGENT });
      const res = await ctx.get(host + path, { maxRedirects: 0 });
      expect(res.status()).toBe(200);
      const html = await res.text();
      const canonical = html.match(/<link[^>]*rel="canonical"[^>]*href="([^"]+)"/);
      expect(canonical?.[1]).toBe('https://bayanwin.net' + path);
      expect(html).toContain('google-adsense-account');
      await ctx.dispose();
    });
  }
  test(`${host}/ads.txt is the one AdSense line`, async () => {
    const ctx = await request.newContext({ userAgent: AGENT });
    const res = await ctx.get(host + '/ads.txt', { maxRedirects: 0 });
    expect(res.status()).toBe(200);
    expect((await res.text()).trim()).toMatch(/^google\.com, pub-\d+, DIRECT, f08c47fec0942fa0$/);
    await ctx.dispose();
  });
}

test('http://www reaches a page after only the same-host https hop', async () => {
  const ctx = await request.newContext({ userAgent: AGENT });
  const first = await ctx.get('http://www.bayanwin.net/', { maxRedirects: 0 });
  expect([301, 302, 307, 308]).toContain(first.status());
  expect(first.headers()['location']).toMatch(/^https:\/\/www\.bayanwin\.net\/?$/);
  const second = await ctx.get('https://www.bayanwin.net/', { maxRedirects: 0 });
  expect(second.status()).toBe(200);
  await ctx.dispose();
});
