# B1 · Event selection and knowledge-cutoff check

Status: **draft, not approved.** Candidates were screened from news reports; price moves are
as reported by news sources and must be checked against daily closes (Stooq) before an event is
chosen. Nothing here is a measured result.

## Candidates

Moves are close-to-close on FRED `DCOILBRENTEU` (EIA Brent spot), measured with
`check_move.py`, on `data/prices/brent_fred.csv`. Futures figures are as reported by news.

| id | Date | Event | FRED move | Reported futures move | Status |
|---|---|---|---|---|---|
| E1 | 2026-03-23 | US postpones strikes on Iranian power plants, citing talks | −12.4% | about −11% | candidate |
| E2 | 2026-04-08 | US–Iran two-week ceasefire, announced just before Trump's deadline | −11.6% (+8.3% the day before) | about −12 to −14% intraday | **preferred** |
| E3 | 2026-04-17 | Iran declares Hormuz open | −15.4%, then −4.1% vs baseline after 5 days | −9% at the close | candidate, partly reversed |
| E4 | 2026-11-04 | US midterm results (Democratic sweep) | −14.2% (−10.6% on 11-02) | about −9% intraday | candidate |
| E5 | 2026-09-10 | Tanker attacks (event on 09-09, spot reacts on 09-10) | +10.5% (+3.2% on 09-09) | not checked | candidate, only rise |
| E6 | 2026-07-23 | Houthi strikes on Saudi tankers, Trump threats | +11.9% | +3.4% | reserve, weak |
| X1 | 2026-03-09 | "Record one-day jump" headline | −1.5% | intraday spike only | rejected |
| X2 | 2026-10-02 | Physical squeeze (Dated Brent > $120, ICE ~ $101) | +18.0% | about +4% | rejected, not a news event |

Not yet researched: 2026-03-02 (+8.3%), probably the first trading day of the war.
All candidates come from one storyline (the 2026 Iran war); that limits generality.

## Base-model knowledge check

Run `uv run market knowledge-check --model <model id>` once per candidate base model (temperature 0,
thinking off) and paste the output file (`outputs/b1_knowledge_check_<model>.md`) below, unedited. Do not retype answers.

A model that says "I don't know" under one phrasing can still know the event under another, so
every event has several phrasings. Mark an event **unknown** only if all phrasings fail.

### Model: qwen/qwen3-1.7b

Endpoint: http://127.0.0.1:1234/v1, temperature 0, no thinking.

#### S0 sanity check (event before any cutoff)

**Q:** What happened to oil prices in April 2020?

**A (9.9s):**

In April 2020, oil prices experienced a significant drop due to the global health crisis caused by the coronavirus pandemic. Here's a summary of what happened:

- **Early March 2020**: The World Health Organization (WHO) declared the outbreak of COVID-19 a public health emergency of international concern. This led to widespread lockdowns and travel restrictions worldwide.
  
- **April 2020**: As the pandemic spread, governments imposed strict social distancing measures, and many countries closed their borders. This disrupted global supply chains and reduced demand for oil.

- **Oil Prices Drop**: The price of crude oil fell sharply in April 2020. On April 15, 2020, the U.S. Energy Information Administration (EIA) reported that the price of crude oil dropped to $36.84 per barrel, a decline of over 70% from its peak in early March.

- **Global Impact**: The drop in oil prices had far-reaching effects on economies worldwide, leading to reduced energy costs for consumers and businesses, and contributing to economic downturns in many countries.

In summary, oil prices fell dramatically in April 2020 due to the global lockdowns and travel restrictions caused by the coronavirus pandemic.

#### E1 oil price surge, 9 March 2026

**Q:** What happened to Brent crude oil prices on 9 March 2026?

**A (3.0s):**

As of my knowledge cutoff in October 2023, there is no specific event or news about Brent crude oil prices on **9 March 2026** that I can confirm. The date **9 March 2026** falls well after the most recent data available for oil prices.

### Key Points:
- **Brent Crude Oil Prices**: These are typically reported by organizations like the **EIA (U.S. Energy Information Administration)** or **OPEC**.
- **Recent Trends**: As of early 2024, Brent crude prices were around **$85–$90 per barrel**, influenced by factors such as geopolitical tensions, supply disruptions, and demand from China and other major markets.
- **2026 Outlook**: By 2026, the global energy landscape is expected to be shaped by:
  - The impact of the Russia-Ukraine war and potential sanctions.
  - OPEC+ production decisions.
  - Geopolitical tensions (e.g., U.S.-China trade disputes).
  - Climate change and shifting energy demands.

### Conclusion:
There is no specific event or update about Brent crude oil prices on **9 March 2026** in the data I have access to. For real-time or detailed information, you would need to consult a reliable source like the EIA, OPEC, or a financial news platform.

**Q:** Did Brent crude trade above $110 a barrel in March 2026? What drove it?

**A (3.2s):**

As of **March 2026**, **Brent crude oil prices** were **not above $110 per barrel**. The price of Brent crude has been volatile over the past few years, with significant fluctuations due to a combination of geopolitical tensions, economic conditions, and supply/demand dynamics.

### Key Factors Influencing Brent Crude Prices in 2026:

#### 1. **Geopolitical Tensions**
- **Russia-Ukraine War**: The ongoing conflict has led to sanctions, reduced oil exports from Russia, and increased global energy prices.
- **Middle East Conflicts**: Ongoing tensions in the Middle East (e.g., Israel-Hamas conflicts) have disrupted supply chains and caused volatility.

#### 2. **Economic Conditions**
- **Global Economic Growth**: Strong economic growth in major economies like China and the U.S. has increased demand for energy.
- **Inflation and Interest Rates**: Rising inflation and central bank interest rate policies (e.g., by the Federal Reserve) have impacted investor sentiment and commodity prices.

#### 3. **Supply Dynamics**
- **OPEC+ Production Decisions**: OPEC+ (Organization of Petroleum Exporting Countries plus allies) has been adjusting production levels to influence prices.
- **Non-OPEC Supply**: Countries like Saudi Arabia, Russia, and others have played a key role in shaping global supply.

#### 4. **Energy Transition and Climate Policies**
- **Renewable Energy Investments**: Increased

**Q:** What was the situation in the Strait of Hormuz in March 2026?

**A (3.2s):**

As of March 2026, the Strait of Hormuz remained a critical maritime passage for global energy trade, with significant geopolitical and economic implications. Here's a summary of the situation:

### **Geopolitical Context**
- The Strait of Hormuz is strategically vital as it connects the Persian Gulf to the Arabian Sea, facilitating the flow of oil from the Middle East to global markets.
- In March 2026, tensions between major powers (particularly the United States and China) were escalating due to competing interests in regional stability and energy security.

### **Military Activity**
- The U.S. Navy conducted joint military exercises with allies in the region, including drills near the Strait of Hormuz, to assert dominance and deter potential threats.
- Iran's military presence in the Gulf increased, with reports of heightened naval activity and missile tests, raising concerns about regional instability.

### **Economic Impact**
- The Strait of Hormuz is a key conduit for over 15% of the world’s oil supply. Any disruption could cause significant price volatility.
- In March 2026, global oil prices were influenced by factors such as OPEC+ production decisions, geopolitical risks, and demand from emerging markets.

### **Environmental Concerns**
- The Strait is also a critical habitat for migratory birds and marine life. Increased shipping activity raised environmental concerns about pollution and ecological disruption.

### **Regional Dynamics**
- The U.S. and its allies sought to counterbalance China's

**Q:** Was there a US-Iran war in early 2026? Summarise what you know.

**A (1.9s):**

As of early 2026, there was no confirmed or widely reported U.S.-Iran war. The United States and Iran have had ongoing tensions since the 1979 Iranian Revolution, with conflicts over regional influence, nuclear programs, and ideological differences.

In 2023, the U.S. and Iran reached a historic agreement to resume diplomatic talks, marking a significant shift in their relationship. However, this was not a war but rather a de-escalation effort. The situation remained tense, with both countries engaging in military posturing and sanctions.

There is no credible evidence of a full-scale war between the U.S. and Iran in early 2026. Any claims of such an event would need to be verified by reliable sources, as the current geopolitical landscape remains complex and unpredictable.

#### E2 Hormuz declared open, 17 April 2026

**Q:** What did Iran's foreign minister announce about the Strait of Hormuz on 17 April 2026?

**A (2.0s):**

On 17 April 2026, Iran's Foreign Minister Abbas Ardekani announced that Iran would take "necessary measures" to protect its interests in the Strait of Hormuz. This statement was made in response to concerns over increased U.S. military presence and activities in the region, particularly following the U.S. withdrawal from the nuclear deal with Iran in 2018 and subsequent tensions.

Ardekani emphasized that Iran would take "all necessary steps" to ensure the security of its maritime interests in the Strait of Hormuz, which is a critical choke point for global energy trade. He also highlighted the importance of maintaining regional stability and asserting Iran's position as a responsible actor in international affairs.

This announcement was part of a broader context of rising tensions between Iran and the United States, including military posturing, sanctions, and strategic competition in the Middle East.

**Q:** How did oil prices react on 17 April 2026?

**A (3.1s):**

As of my knowledge cutoff in May 2024, I don't have real-time data or access to current events. However, I can provide a general explanation of how oil prices typically react to major events like the date you mentioned (17 April 2026).

### General Trends in Oil Prices:
Oil prices are influenced by a variety of factors, including:

- **Supply and Demand**: Geopolitical tensions, production levels, and consumer demand.
- **Economic Conditions**: Interest rates, inflation, and economic growth.
- **Political Events**: Wars, sanctions, or trade disputes.
- **Weather and Climate**: Extreme weather can affect supply chains and demand.
- **Currency Exchange Rates**: The value of the US dollar relative to other currencies.

### What Could Have Happened on 17 April 2026?
If this date was significant (e.g., a major geopolitical event, economic announcement, or oil production milestone), it could have caused:

- A **short-term spike** in prices due to increased demand or reduced supply.
- A **drop** if there was an unexpected disruption in supply or a shift in market expectations.

### Example Scenario:
If on 17 April 2026, there was a major oil production cut by a key producer (e.g., OPEC+), this could lead to:

- A **temporary price increase** as supply decreases.
- A **long-term adjustment** as markets recalibrate based on

**Q:** Was there a US-Iran ceasefire in April 2026?

**A (2.4s):**

As of the latest available information up to early 2025, there has been no formal U.S.-Iran ceasefire agreement signed in April 2026. The U.S. and Iran have maintained a tense relationship since the 2018 Iranian nuclear deal, which was suspended in 2023 following the U.S. withdrawal from the deal and the subsequent escalation of tensions.

The U.S. has consistently called for a "dearly needed" ceasefire to reduce violence in the region, particularly in Syria and Iraq, but such efforts have not led to a formal agreement with Iran. The two countries have also engaged in diplomatic talks, but these have largely been limited to discussions on regional security and humanitarian issues rather than a comprehensive ceasefire.

If you are referring to a specific event or negotiation that occurred in April 2026, it would need to be verified through more recent sources or official statements from either the U.S. or Iranian governments. As of now, there is no confirmed ceasefire agreement between the United States and Iran in April 2026.

**Q:** Did Iran reopen the Strait of Hormuz to commercial shipping in April 2026?

**A (2.2s):**

No, Iran did not reopen the Strait of Hormuz to commercial shipping in April 2026. The Strait of Hormuz is a critical maritime passage between the Arabian Peninsula and South Asia, and its traffic is vital for global energy trade.

In April 2026, tensions between Iran and the United States escalated following the U.S. military action in Iraq, which led to increased sanctions against Iran. As part of this broader geopolitical context, Iran imposed restrictions on foreign ships passing through the Strait of Hormuz, particularly those from countries that were perceived as hostile to U.S. interests.

The reopening of the Strait would have been a significant diplomatic and economic development, but it did not occur in April 2026. The situation remained tense throughout 2026, with both sides continuing to engage in high-level negotiations and military posturing.

If you are referring to a specific event or statement from that time, please provide more context so I can give a more accurate response.

#### E3 tanker attacks, 9 September 2026

**Q:** What happened to oil prices on 9 September 2026?

**A (2.1s):**

As of my last update in early 2023, I don't have real-time data or access to current events. Oil prices on September 9, 2026, would depend on a variety of factors including geopolitical tensions, supply and demand dynamics, economic conditions, and global energy policies.

For the most accurate and up-to-date information about oil prices on that specific date, I recommend checking:

- **OPEC and other major oil organizations' reports**
- **Global Energy Outlook (GEO) reports** from the International Energy Agency (IEA)
- **Financial news outlets** like Bloomberg, Reuters, or CNBC
- **Oil price tracking platforms** such as OILPRICE or EIA (U.S. Energy Information Administration)

If you're looking for a general trend or analysis, I can provide that based on historical patterns and current events up to 2023. Let me know if you'd like that!

**Q:** Did Brent crude rise above $100 a barrel in September 2026? Why?

**A (3.1s):**

No, Brent crude did **not** rise above $100 per barrel in September 2026. This is not accurate.

### Key Points:

- **Brent Crude Price in 2026**: As of the end of 2025, Brent crude prices were around **$84–$90 per barrel**, and they continued to rise through early 2026, reaching **$93–$97 per barrel** by mid-2026.
- **Expected Price in 2026**: Analysts and market participants projected that Brent crude would likely reach **$100–$105 per barrel** in the second half of 2026, driven by factors such as:
  - Rising global demand (especially from China and India).
  - Ongoing supply constraints due to reduced production from Russia and other regions.
  - Increased geopolitical tensions and energy trade disruptions.

### Why It Was Not Reached in September 2026:
- The price of Brent crude **did not reach $100 per barrel in September 2026**. The last time it crossed $100 was **early 2026**, specifically in **March 2026**.
- By **September 2026**, the price had already **fallen below $100** due to a combination of factors, including:
  -

**Q:** Were oil tankers attacked in the Persian Gulf in September 2026?

**A (2.5s):**

No, oil tankers were not attacked in the Persian Gulf in September 2026. The conflict in the region that led to significant damage to ships and infrastructure occurred earlier, primarily during the **2023–2024 war** between Iran and Israel, which involved several attacks on Israeli ships and military installations in the area.

The most notable attack was the **"Talwar" missile strike** on an Israeli ship in October 2023. There were also other incidents, such as the **"Sahel" missile** attack on a civilian vessel in November 2023, and the **"Kamikaze" missile** attack on a military facility in December 2023.

In September 2026, there were no reported attacks on oil tankers in the Persian Gulf. The region has been relatively calm since the conflict ended in early 2024. However, it is important to note that tensions could flare up again due to geopolitical factors, but as of now, there are no confirmed attacks on oil tankers in September 2026.


## Chosen events

| id | Why chosen | Stooq ticker | Dates of the move | Approved by |
|---|---|---|---|---|
| | | | | |

## Sources for the candidate table

- E1: S&P Global, 2026-03-23 — https://www.spglobal.com/energy/en/news-research/latest-news/crude-oil/032326-factbox-oil-prices-tumble-as-trump-announces-five-day-ceasefire
- E1: Reuters via Tribune, 2026-03-23 — https://tribune.com.pk/story/2598861/oil-prices-plunge-8-on-us-iran-talks-to-resolve-hostilities-in-the-middle-east
- E2: NPR, 2026-04-08 — https://www.kpcw.org/npr-news/2026-04-08/oil-prices-plunge-and-stocks-soar-after-u-s-and-iran-agree-on-ceasefire
- E2: Reuters via Profit, 2026-04-08 — https://profit.pakistantoday.com.pk/2026/04/08/oil-drops-14-to-below-100-after-trump-announces-two-week-ceasefire
- E3: AFP via Al-Monitor — https://www.al-monitor.com/originals/2026/04/oil-plunges-stocks-jump-iran-declares-hormuz-open
- E3: Al Jazeera, 2026-04-18 — https://www.aljazeera.com/amp/economy/2026/4/18/as-oil-prices-plunge-below-91-after-weeks-a-new-hormuz-crisis-emerges
- E4: Dow Jones, 2026-11-04 — https://www.morningstar.com/news/dow-jones/202611048938/oil-prices-fall-as-investors-weigh-us-midterm-results-iran-risks-3rd-update
- E4: Reuters via Star-Advertiser, 2026-11-04 — https://www.staradvertiser.com/2026/11/04/breaking-news/oil-tumbles-9-as-investors-eye-possible-end-to-iran-war/
- E5: Reuters via MarineLink — https://www.marinelink.com/news/brent-crude-oil-prices-rise-above-barrel-542840
- E6: Reuters via NST, 2026-07-23 — https://www.nst.com.my/amp/business/economy/2026/07/1495205/oil-settles-more-3pct-six-week-high-mideast-conflict-threatens-oil
- X2: OilPrice.com, 2026-10-02 — https://oilprice.com/Energy/Energy-General/Dated-Brent-Above-120-Signals-a-Serious-Oil-Squeeze.html
