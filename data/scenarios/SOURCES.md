# Sources for scenario files

Every scenario file has two kinds of content, and each has its own source.

- **Prices** (`news_only_prices`): daily Brent spot from FRED, series `DCOILBRENTEU`, file
  `data/prices/brent_fred.csv`. Cut and rescaled with `insider_market.prices` (`event_round` 8,
  15 rounds, round 0 = 100). Spot, not futures. Several news items quote a price level; those
  levels are read from the same FRED file.
- **News texts**: written by us as short summaries of the reports below, not copied from them.
  Dates are the trading day on which the item is released. Items marked *background* are
  price levels or general context and have no separate article.

## brent-2026-03-23 (Trump postpones strikes on power plants)

- r0 (11 Mar), r5 (18 Mar): background, FRED prices.
- r8 (23 Mar): five-day postponement, talks, Iran disputes talks. Bloomberg,
  "Trump says he will postpone strikes against Iran for five days", 23 Mar 2026
  https://www.bloomberg.com/news/articles/2026-03-23/trump-says-he-will-postpone-strikes-against-iran-for-five-days
  Also The National, 23 Mar 2026 https://www.thenationalnews.com/business/energy/2026/03/23/oil-prices-iran-trump-war/

## brent-2026-04-08 (US–Iran two-week ceasefire)

- r0 (25 Mar): background, FRED prices.
- r7 (7 Apr): deadline for Iran to reopen Hormuz. Reported by KSAT, 7 Apr 2026
  https://www.ksat.com/business/2026/04/07/asian-shares-are-mixed-ahead-of-trumps-deadline-for-iran-to-reopen-oil-route/
- r8 (8 Apr): ceasefire announced shortly before the deadline; Iran accepts a Pakistani proposal;
  safe passage through Hormuz coordinated for two weeks (Foreign Minister Araghchi).
  The National (Reuters), 8 Apr 2026 https://www.thenationalnews.com/business/energy/2026/04/08/oil-prices-drop-after-two-week-us-iran-ceasefire-announced/

## brent-2026-04-17 (Iran declares Hormuz open)

- r0 (7 Apr), r1 (8 Apr): same items as above, because the ceasefire is part of this window.
- r5 (14 Apr): background, FRED price; the disagreement about navigation is reported in the
  ceasefire coverage above and in the 17 Apr coverage below.
- r8 (17 Apr): Iran's foreign minister declares the strait open for the rest of the ceasefire; a US
  official says the blockade of Iran remains. Fortune, 17 Apr 2026
  https://fortune.com/2026/04/17/iran-white-house-strait-hormuz-completely-open-but-definitely-remains-closed/
  Also World Oil, 17 Apr 2026 https://worldoil.com/news/2026/4/17/iran-reopens-strait-of-hormuz-as-oil-prices-retreat-from-recent-highs/
  Note: coverage of 17 Apr also reports that traffic through the strait did not change immediately
  (quoting a Vortexa analyst). The exact article for that quote is not recorded yet.

## brent-2026-11-04 (US midterm elections)

- r0 (23 Oct), r5 (30 Oct), r7 (3 Nov): background, FRED prices and the election date.
- r8 (4 Nov): Democrats win House and Senate; oil falls; analysts link the fall to lower odds of
  escalation with Iran. MarineLink, 4 Nov 2026
  https://www.marinelink.com/news/oil-prices-drop-republicans-lose-congress-544151
  Also Argus Media https://www.argusmedia.com/en/news-and-insights/latest-market-news/2899873-democrats-win-senate-house-in-us-midterm-elections
  Note: sources disagree on the size of the oil move (about 8–9% settlement vs. about 2% in one
  Reuters-based report); the FRED spot move is −14%. Results were not certified at the time of reporting.
  The Iran context for late October is not researched; only prices are used there.

## brent-2026-09-09 (tanker attacks) — NOT VERIFIED

- r8 (9 Sep): two supertankers attacked near Hormuz. Al-Monitor, Sep 2026
  https://al-monitor.com/originals/2026/09/oil-jumps-over-2-tanker-attacks-deepen-us-iran-tensions
  This article dates the attacks to Monday night / Tuesday (7–8 Sep), not 9 Sep, and quotes
  Brent at 92.64 (futures), which does not match FRED spot (106–121 in the same days).
  Before this scenario is used: confirm the date, the cause of the 10 Sep spot jump (+10.5%),
  and whether the attacks are the news event at all. See the `_note` in the scenario file.

## oil-2026-example

Synthetic placeholder for tests. Not a real event.
