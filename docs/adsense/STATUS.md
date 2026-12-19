# BayanWin AdSense status log

Newest entry on top. Written by the daily `bayanwin-adsense-daily` task.

## 2026-12-19

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, re-read in Chrome at 13:15 Manila). Still no Request review button; the page still says "You can try again from Dec 19, 2026". It was still Dec 18 in Pacific time, so the throttle date looks like PST.
- **Checks (all green, fifteenth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.40-0.64 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 250-1847 words. Logs 7 days: 280x200, 69x302, 5x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler (Mediapartners-Google) visit from Google IPs since the fix. New: real Googlebot (192.178.6.x) crawled `https://www.bayanwin.net/` on 2026-12-18 02:10Z and got 200 with no redirect for robots.txt, the home page (desktop and mobile), JS, CSS and icons. That's the host where the AdSense crawler stopped on 12-04.
- **Fix:** none needed.
- **Review:** not requested. Condition 1 fails: no Request review button yet (throttled until Dec 19 Pacific). Conditions 2 and 4 hold. Condition 3 still has no AdSense crawler 200 of its own; Google's crawlers now get 200 on both hosts.
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** tomorrow (2026-12-20) the button should be there; decide on the request then.

## 2026-12-18

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, re-read in Chrome). No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, fourteenth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.39-0.44 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 285x200, 69x302, 8x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler (Mediapartners-Google) visit from Google IPs since the fix. New: real Googlebot (192.178.4.x) crawled the apex on 2026-12-16, followed http to https on the same host, and got 200 for the home page, assets, robots.txt and sitemap.xml.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-18).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** tomorrow (2026-12-19) the throttle lifts; decide on the request then.

## 2026-12-17

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, re-read in Chrome). No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, thirteenth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.40-0.94 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 285x200, 70x302, 15x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Last Google crawl: Googlebot on 2026-12-10, www robots.txt 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-17).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-16

- **AdSense:** not re-read today: Claude in Chrome had no connected browser. Last known (2026-12-15): Needs attention, "Site down or unavailable", review allowed from 2026-12-19.
- **Checks (all green, twelfth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.38-0.80 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 282x200, 69x302, 19x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Last Google crawl: Googlebot on 2026-12-10, www robots.txt 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-16).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-15

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, eleventh green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.36-0.81 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 250-1847 words. Logs 7 days: 271x200, 68x302, 19x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Last Google crawl: Googlebot on 2026-12-10, www robots.txt 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-15).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-14

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, tenth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.37-0.43 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 245x200, 67x302, 14x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Last Google crawl: Googlebot on 2026-12-10, www robots.txt 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-14).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-13

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged). No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, ninth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.38-0.73 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 261x200, 71x302, 14x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Last Google crawl: Googlebot on 2026-12-10, www robots.txt 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-13).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-12

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, eighth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.40-0.68 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 261x200, 65x302, 15x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Last Google crawl: Googlebot on 2026-12-10, www robots.txt 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-12).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-11

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, seventh green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.37-0.58 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 286x200, 17x301, 96x302, 12x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix. Googlebot (66.249.75.x) on 2026-12-10 followed http to https on www and got 200.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-11).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-10

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, sixth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.38-0.73 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 277x200, 24x301, 95x302, 5x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-10).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-09

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, fifth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.39-0.96 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 278x200, 30x301, 95x302, 1x404 (scanner probe), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** no AdSense crawler visit from Google IPs since the fix. Googlebot (66.249.75.x) did fetch www pages and assets on 2026-12-06 and got 200s, so Google's own crawl now reaches www.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real AdSense crawler 200. Streak holds (12-05 to 12-09).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-08

- **AdSense:** not read today: Claude in Chrome was not connected. Last known (2026-12-07): Needs attention, "Site down or unavailable", review allowed from 2026-12-19.
- **Checks (all green, fourth green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.39-0.44 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 250-1847 words. Logs 7 days: 268x200, 36x301, 95x302, 1x404 (scanner probe), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix; every Mediapartners hit since 2026-12-05 is from our own checks.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1, last known); condition 3 still waits on a real crawler 200. Streak holds (12-05 to 12-08).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds. Keep Chrome open with the Claude extension connected so the run can read AdSense.

## 2026-12-07

- **AdSense:** Needs attention, "Site down or unavailable" (unchanged, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, third green day, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.39-0.92 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, both domain mappings present. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 261x200, 36x301, 95x302, 4x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** still no AdSense crawler visit from Google IPs since the fix; every Mediapartners hit since 2026-12-05 is from our own checks.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1); condition 3 still waits on a real crawler 200. Streak holds (12-05, 12-06, 12-07).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-06

- **AdSense:** Needs attention, "Site down or unavailable" (the 2026-12-05 rejection, updated Dec 5 6:09 PM PST). Sites table shows ads.txt "Not found"; the live file is correct. No Request review button: "You can try again from Dec 19, 2026".
- **Checks (all green, second green day on the new setup, without following redirects):** `https://bayanwin.net/` and `https://www.bayanwin.net/` both 200 in 0.37-0.42 s for all four Google agents; `http://` of each host 302 to `https://` of the same host. DNS `www` CNAME to Google, mapping Ready. ads.txt (both hosts), robots.txt and meta ok. 14 sitemap URLs 200 with titles and 247-1844 words. Logs 7 days: 212x200, 36x301, 82x302, 8x404 (scanner probes), no frontend 5xx. Live revision lof-frontend-00037-jot.
- **Crawler's own path:** no AdSense crawler visit from Google IPs since the fix went live, so its view of the new www 200 is not confirmed yet.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-19 (condition 1), and condition 3 still needs a crawler 200 in the logs. Streak condition holds (12-05, 12-06).
- **Email:** not sent; `BAYANWIN_REPORT_EMAIL` is empty.
- **Next:** keep checking daily; request once on or after 2026-12-19 if everything still holds.

## 2026-12-05 (later: review rejected, fix deployed)

- **AdSense:** review came back **rejected**: Needs attention, "Site down or unavailable" again. Next request allowed from **2026-12-19**.
- **Cause found (Cloud Run logs):** the real AdSense crawler (`Mediapartners-Google` from `74.125.216.x`) requested `http://www.bayanwin.net/` 30+ times between 2026-12-04 17:15 and 19:03 UTC. It followed Cloud Run's http->https hop to `https://www.bayanwin.net/`, then **stopped at our 301 to `https://bayanwin.net/`**. It never requested the apex, so it never saw a page. Our curl checks follow every redirect, which is why they were green.
- **Fix:** `frontend/nginx.conf` no longer redirects www; www serves the same pages with 200. Every page's canonical tag already points to `https://bayanwin.net`. New `e2e/adsense.spec.ts` (11 tests) fails if www or the apex stops answering 200 itself. Commit 0b64872, Cloud Run **lof-frontend-00037-jot**.
- **Checks after deploy:** `https://www` 200, `http://www` 302 to `https://www` then 200, apex 200, ads.txt 200 on both hosts. E2E adsense 11/11, site 1/1.
- **Skill updated:** step 2 now checks without following redirects and reads the crawler's own requests in the logs.
- **Next:** daily checks build the green streak (it restarts today with the new setup), and confirm in the logs that the AdSense crawler gets 200s. Request the review once on or after 2026-12-19.

## 2026-12-05 (09:00 run, before the rejection arrived)

- **AdSense:** **Getting ready**, "Getting your site ready to show ads". Site page: Verify site ownership ✓, Review requested ✓ (requested 2026-12-04). Policy center: no current issues.
- **Checks (all green, fourth green day):** apex https 200 in 0.39-0.92 s for all four Google agents; http 302 to https; `https://www` 301 to the apex; `http://www` 302 then 301; DNS `www` CNAME to Google, mapping Ready; ads.txt, robots.txt and meta ok; 14 sitemap URLs 200 with titles and 247-1844 words; crawler logs 7 days: 168x200, 36x301, 72x302, 7x404 (scanner probes), no frontend 5xx.
- **Fix:** none needed.
- **Review:** not requested; one is already in progress (Getting ready).
- **Next:** keep watching daily until AdSense shows Ready.

## 2026-12-04 (second run, 23:30 Manila, requested by Jonel)

- **Review requested.** It was Dec 4 in Pacific time, and the site page showed **Request review**. All 4 conditions held: (1) button open; (2) green on 2026-12-02, 12-03, 12-04 and again now; (3) both www variants 301 to `https://bayanwin.net/`; (4) no earlier request. Ticked "I confirm I have fixed the issues", clicked Request review once.
- **AdSense now:** **Getting ready**, "Getting your site ready to show ads", "Review requested".
- **Checks now:** apex https 200 in 0.39-0.92 s for all four Google agents; http 302 to https; `https://www` 301 to the apex; `http://www` 302 then 301; DNS `www` CNAME to Google; ads.txt, robots.txt and meta ok; 14 sitemap URLs 200 with titles and 247-1844 words; no frontend 5xx in 7 days.
- **Fix:** none needed.
- **Next:** daily runs only watch (no new request while Getting ready) and keep the site up. Reviews usually take days to a few weeks.

## 2026-12-04

- **AdSense:** Needs attention. Reason: "Site down or unavailable" (unchanged, last updated 2026-11-27). Ownership verified. Policy center: no current issues. The sites table now shows ads.txt **Not found** (was Authorized); the live `/ads.txt` is correct and returns 200, so this looks like an AdSense re-crawl lag.
- **No Request review button yet.** The page still says "You can try again from Dec 4, 2026". The run was at 09:08 Manila, which is still 3 Dec in Pacific time, so Google has not opened it yet.
- **Checks (all green, third green day):**
  - `https://bayanwin.net/` 200 in 0.37-0.78 s for Mediapartners-Google (both strings), AdsBot-Google and Googlebot.
  - `http://bayanwin.net/` 302 to `https://bayanwin.net/`.
  - `https://www.bayanwin.net/` 301 to `https://bayanwin.net/` in ~0.26-0.35 s for every agent.
  - `http://www.bayanwin.net/` 302 to `https://www.bayanwin.net/`, then 301 to the apex.
  - DNS: `www` is CNAME `ghs.googlehosted.com`. Cloud Run mapping Ready, certificate provisioned.
  - ads.txt, robots.txt, `google-adsense-account` meta: ok. Sitemap: 14 URLs, all 200 with a title and 247-1844 words in `<main>`.
  - Logs (7 days): crawler hits 119x200, 19x301, 33x302, 7x404 (scanner probes). No 5xx.
- **Fix:** none needed.
- **Review:** not requested. Condition 1 fails: no Request review button yet. Conditions 2-4 hold.
- **Next:** 2026-12-05 run: if checks are still green and the button shows, request the review once.

## 2026-12-03

- **AdSense:** Needs attention. Reason: "Site down or unavailable" (unchanged, last updated 2026-11-27). ads.txt Authorized. Ownership verified. No Request review button; AdSense says try again from **2026-12-04**.
- **Checks (all green, second green day):**
  - `https://bayanwin.net/` 200 in 0.37-0.55 s for Mediapartners-Google (both strings), AdsBot-Google and Googlebot.
  - `http://bayanwin.net/` 302 to `https://bayanwin.net/`.
  - `https://www.bayanwin.net/` 301 to `https://bayanwin.net/` in ~0.25-0.32 s for every agent.
  - `http://www.bayanwin.net/` 302 to `https://www.bayanwin.net/`, then 301 to the apex.
  - DNS: `www` is CNAME `ghs.googlehosted.com`. Cloud Run mapping Ready, certificate provisioned.
  - ads.txt, robots.txt, `google-adsense-account` meta: ok. Sitemap: 14 URLs, all 200 with a title and 250-1847 words in `<main>`.
  - Logs (7 days): crawler hits 94x200, 12x301, 28x302, 7x404 (scanner probes). No 5xx.
- **Fix:** none needed.
- **Review:** not requested. Not allowed until 2026-12-04. Green on 2026-12-02 and 2026-12-03, so the stability condition now holds.
- **Next:** 2026-12-04 run: if checks are still green and the Request review button shows, request the review once.

## 2026-12-02

- **AdSense:** Needs attention. Reason: "Site down or unavailable" (unchanged, last updated 2026-11-27). ads.txt Authorized. Policy center: no current issues. Review requests used up; next allowed **2026-12-04**.
- **Checks (all green, first green day):**
  - `https://bayanwin.net/` 200 in ~0.4 s for Mediapartners-Google (both strings), AdsBot-Google and Googlebot.
  - `http://bayanwin.net/` 302 to `https://bayanwin.net/`.
  - **`https://www.bayanwin.net/` now 301 to `https://bayanwin.net/` in ~0.26 s for every agent. The blocker is fixed.**
  - `http://www.bayanwin.net/` 302 to `https://www.bayanwin.net/`, then 301 to the apex.
  - DNS: `www` is CNAME `ghs.googlehosted.com`. Cloud Run mapping `www.bayanwin.net` Ready, certificate provisioned 2026-12-01 06:03 UTC.
  - ads.txt, robots.txt, `google-adsense-account` meta: ok. Sitemap: 14 URLs, all 200 with a title and 247-1844 words in `<main>`.
  - Logs (7 days): crawler hits 72x200, 6x301, 19x302; the 7 crawler 404s are scanner probes (`/.env`, `/.git/config`). No 5xx.
- **Fix:** none needed in code. The Namecheap `www` CNAME (changed 2026-12-01) is live.
- **Review:** not requested. Not allowed until 2026-12-04, and only one green day so far (need two on different days).
- **Next:** 2026-12-03 run checks again (second green day). If still green, the 2026-12-04 run requests the review.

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
