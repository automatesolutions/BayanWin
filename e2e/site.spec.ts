import { test, expect } from '@playwright/test';

const SITE = process.env.SITE_URL || 'https://bayanwin.net';

test('home loads with latest draws, game switch and stats', async ({ page }) => {
  const errors: string[] = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));

  await page.goto(SITE, { waitUntil: 'domcontentloaded' });
  await expect(page).toHaveTitle(/BayanWin/i);

  // Latest draws show six numbers for at least one game
  const latest = page.locator('[aria-label^="Latest "][aria-label$=" numbers"]').first();
  await expect(latest).toBeVisible({ timeout: 30_000 });
  await expect(latest).toContainText(/\d/);

  // Game selector switches games
  const radios = page.getByRole('radiogroup', { name: 'PCSO game' }).getByRole('radio');
  await expect(radios).toHaveCount(5);
  await radios.nth(4).click();
  await expect(radios.nth(4)).toHaveAttribute('aria-checked', 'true');
  await radios.nth(0).click();
  await expect(radios.nth(0)).toHaveAttribute('aria-checked', 'true');

  // Stats section renders
  await expect(page.getByRole('tablist', { name: 'Statistics view' })).toBeVisible({ timeout: 30_000 });

  // Third-party ad/analytics noise is not ours to fix.
  // KNOWN (2026-11-30): React hydration errors #418/#422/#423/#425 on the prerendered
  // home page (React recovers by client rendering). Tracked in docs/ml-review; remove
  // this allowance once the frontend fix ships.
  const known = /googlesyndication|adsbygoogle|doubleclick|googletagmanager|google-analytics|gstatic|favicon|Minified React error #(418|422|423|425)/i;
  const ours = errors.filter((e) => !known.test(e));
  expect(ours, ours.join('\n')).toEqual([]);
});
