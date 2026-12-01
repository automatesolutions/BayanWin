# BayanWin AdSense status log

Newest entry on top. Written by the daily `bayanwin-adsense-daily` task.

## 2026-12-01

- **AdSense:** Needs attention. Reason: "Site down or unavailable". Ownership verified. Last updated 2026-11-27. Review requests used up; next allowed **2026-12-04**.
- **Checks:**
  - `https://bayanwin.net/` 200 in ~0.4 s for Mediapartners-Google (both strings), AdsBot-Google and Googlebot.
  - `http://bayanwin.net/` 302 to `https://bayanwin.net/`.
  - `http://www.bayanwin.net/` 301 to `https://bayanwin.net/` (served by Namecheap's redirect server).
  - **`https://www.bayanwin.net/` times out (15 s) for every agent. This is the blocker.**
  - DNS: `www` is still A 162.255.119.44 (Namecheap URL redirect), not CNAME `ghs.googlehosted.com.`.
  - Cloud Run domain mapping `www.bayanwin.net` → `lof-frontend` exists; certificate pending until the DNS record changes.
  - ads.txt, robots.txt, `google-adsense-account` meta: ok. Sitemap: 14 URLs, all 200 with a title and real text in `<main>`.
  - Logs (7 days): crawler hits 200/302; the 7 crawler 404s are scanner probes (`/.env`, `/.git/config`) faking Googlebot. No 5xx.
- **Fix:** none in code (nothing wrong there). Namecheap showed its login page in Chrome, so the `www` record was not changed.
- **Review:** not requested. Not allowed until 2026-12-04; www https still fails; no green days yet.
- **Next:** Jonel signs in to Namecheap in Chrome (or changes the `www` record himself). Then the next run checks DNS, the certificate and www https.
