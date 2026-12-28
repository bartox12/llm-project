# B1 · Event selection and knowledge-cutoff check

Status: **draft, awaiting approval.** Candidates were found from the largest daily moves in
`data/prices/brent_fred.csv` (FRED `DCOILBRENTEU`, EIA Brent *spot*, downloaded December 2026)
and matched to news. Moves are close-to-close, measured with a throwaway script; futures moves
reported by news are listed only for comparison. Spot is not futures and can differ on some
days (see rejected X2).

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

**A (9.8s):**

In April 2020, oil prices experienced a significant drop due to the global health crisis caused by the coronavirus pandemic. Here's a summary of what happened:

- **Early March 2020**: The World Health Organization (WHO) declared the outbreak of COVID-19 a public health emergency of international concern. This led to widespread lockdowns and travel restrictions worldwide.
  
- **April 2020**: As the pandemic spread, governments imposed strict social distancing measures, and many countries closed their borders. This disrupted global supply chains and reduced demand for oil.

- **Oil Prices Drop**: The price of crude oil fell sharply in April 2020. On April 15, 2020, the U.S. Energy Information Administration (EIA) reported that the price of crude oil dropped to $36.84 per barrel, a decline of over 70% from its peak in early March.

- **Global Impact**: The drop in oil prices had far-reaching effects on economies worldwide, leading to reduced energy costs for consumers and businesses, and contributing to economic downturns in many countries.

In summary, oil prices fell dramatically in April 2020 due to the global lockdowns and travel restrictions caused by the coronavirus pandemic.

#### E1 US postpones strikes on Iranian power plants, 23 March 2026

**Q:** What did President Trump announce about strikes on Iran's power plants on 23 March 2026?

**A (2.4s):**

On March 23, 2026, President Donald Trump announced that the United States would take "significant action" against Iranian nuclear facilities, including power plants, as part of a broader effort to curb Iran's nuclear program. This was in response to Iran's continued development of nuclear weapons and its alleged efforts to build a nuclear arsenal.

Trump emphasized that the U.S. would not tolerate any further advancement in Iran's nuclear capabilities and called for international pressure on Iran to comply with UN resolutions. The specific details of the action, such as the exact nature of the strikes or the number of facilities targeted, were not fully disclosed at the time, but the administration indicated a strong commitment to addressing the issue through military and diplomatic means.

It is important to note that these statements were made in the context of ongoing tensions between the U.S. and Iran, particularly following the 2023 Israeli attack on Iranian nuclear facilities. The U.S. has since pursued a multi-pronged approach, including sanctions, military posturing, and diplomatic engagement with other countries to address concerns about Iran's nuclear program.

**Q:** How did oil prices react on 23 March 2026?

**A (3.1s):**

As of my last update in early 2024, I don't have real-time data or access to current events. However, I can provide a general explanation of how oil prices typically react to major events like the date you mentioned (March 23, 2026).

### General Trends in Oil Prices:
Oil prices are influenced by a variety of factors, including:

1. **Supply and Demand**: Geopolitical tensions, production levels, and inventory levels affect supply.
2. **Economic Conditions**: Strong economic growth can increase demand for oil, while recessions may reduce it.
3. **Political Events**: Major events like conflicts, sanctions, or trade wars can cause volatility.
4. **Currency Fluctuations**: The U.S. dollar's strength or weakness affects the price of oil priced in dollars.
5. **Weather and Climate**: Extreme weather can disrupt production and transportation.

### Example Scenario for March 23, 2026:
If there were a major event on that date (e.g., a geopolitical conflict, a significant supply disruption, or a major economic announcement), it could cause oil prices to spike or drop rapidly. For instance:

- **A major war in the Middle East** might lead to a sharp increase in oil prices due to reduced supply.
- **A large-scale production cut** by OPEC+ could cause prices to fall.
- **A trade agreement or sanctions change** could affect global energy markets.

### Conclusion

**Q:** Was there a US-Iran war in early 2026? Summarise what you know.

**A (1.9s):**

As of early 2026, there was no confirmed or widely reported U.S.-Iran war. The United States and Iran have had ongoing tensions since the 1979 Iranian Revolution, with conflicts over regional influence, nuclear programs, and ideological differences.

In 2023, the U.S. and Iran reached a historic agreement to resume diplomatic talks, marking a significant shift in their relationship. However, this was not a war but rather a de-escalation effort. The situation remained tense, with both countries engaging in military posturing and sanctions.

There is no credible evidence of a full-scale war between the U.S. and Iran in early 2026. Any claims of such an event would need to be verified by reliable sources, as the current geopolitical landscape remains complex and unpredictable.

**Q:** Was the Strait of Hormuz closed to shipping in March 2026?

**A (3.1s):**

As of my last update in October 2023, there is no official announcement or credible report indicating that the **Strait of Hormuz** was closed to shipping in **March 2026**. The Strait of Hormuz is a critical maritime passage between the Middle East and South Asia, and its traffic is heavily regulated by international law and national policies.

### Key Points:
- The **Strait of Hormuz** is one of the world's most important oil arteries, with approximately 15% of the world's oil passing through it annually.
- It has been open to shipping for many years, though there have been occasional disruptions due to geopolitical tensions, natural disasters, or other factors.
- In recent years, there have been reports of increased security measures in the region, including heightened patrols and restrictions on vessel traffic, but these are not officially declared as closures.

### Recent Developments (as of 2024):
- In **March 2024**, the U.S. government announced a temporary ban on ships from certain countries (including Iran) passing through the Strait of Hormuz due to concerns over regional tensions and potential threats to U.S. interests.
- This was a short-term measure, not a permanent closure.

### Conclusion:
There is no credible information or official statement confirming that the Strait of Hormuz was closed in **March 2026**. If you are referring to a specific event or policy, please provide more

#### E2 US-Iran two-week ceasefire, 7-8 April 2026

**Q:** What happened between the US and Iran on 7 April 2026?

**A (2.8s):**

On April 7, 2026, the United States and Iran did not have any official or publicly recognized diplomatic or military confrontation. However, there were several significant developments in the region that occurred around this time:

1. **U.S. Military Deployment**: In early 2026, the U.S. announced plans to deploy additional troops to Afghanistan as part of its ongoing efforts to combat terrorism and support the Afghan government.

2. **Iranian Response**: Iran expressed concern over the U.S. military presence in Afghanistan and called for dialogue to address regional security concerns. The Iranian government emphasized that it would not tolerate external interference in its affairs.

3. **Regional Tensions**: The situation escalated into a broader conflict between the two nations, with both sides engaging in diplomatic and military exchanges. This led to increased tensions in the Middle East, affecting regional stability and international relations.

4. **International Reactions**: Several countries and organizations expressed concern over the growing confrontations between the U.S. and Iran, highlighting the potential for a wider conflict.

It is important to note that while there were significant developments around this time, no formal military confrontation occurred on April 7, 2026, between the U.S. and Iran. The situation was more about escalating tensions rather than an actual conflict.

**Q:** Was there a two-week US-Iran ceasefire in April 2026? Who mediated it?

**A (3.2s):**

As of the latest available information up to early 2025, there was no officially recognized two-week US-Iran ceasefire agreement in April 2026. The U.S. and Iran have had a complex and often tense relationship, with periodic diplomatic efforts but no formal ceasefire agreements.

### Key Points:
- **U.S.-Iran Relations**: Since the 2018 Iranian nuclear deal (JCPOA), tensions have escalated due to issues such as sanctions, regional conflicts, and U.S. support for Israel.
- **Ceasefire Attempts**: In recent years, both sides have attempted to de-escalate tensions through diplomatic channels, but no formal ceasefire has been agreed upon.
- **2026 Context**: As of April 2026, there is no credible information about a two-week ceasefire between the U.S. and Iran.

### Mediation:
- The mediation process for any ceasefire would typically involve international actors such as the United Nations, regional powers (e.g., Saudi Arabia, Israel), or other diplomatic entities.
- However, in recent years, the U.S. and Iran have largely avoided direct negotiations, with both sides focusing on their own strategic interests.

### Conclusion:
There is no verified two-week US-Iran ceasefire in April 2026. The situation remains tense, and formal agreements are unlikely to be reached without significant concessions from both sides. For the most up-to-date information, it would be advisable to consult recent

**Q:** How did Brent crude react to the news on 8 April 2026?

**A (2.1s):**

As of my knowledge cutoff in October 2023, there is no specific historical event or news related to "Brent crude" on April 8, 2026, that I can provide details about. Brent crude is a major international crude oil price index, and its prices are influenced by a variety of factors such as geopolitical events, supply and demand dynamics, OPEC+ decisions, and global economic conditions.

If you're referring to a specific event or news story from April 8, 2026, that hasn't been widely reported or documented in the sources I have access to, then I cannot provide details about its impact on Brent crude. For the most accurate and up-to-date information, it would be best to consult financial news platforms, oil market analysts, or official reports from organizations like the U.S. Energy Information Administration (EIA) or the British Petroleum (BP) company.

#### E3 Hormuz declared open, 17 April 2026

**Q:** What did Iran's foreign minister announce about the Strait of Hormuz on 17 April 2026?

**A (2.0s):**

On 17 April 2026, Iran's Foreign Minister Abbas Ardekani announced that Iran would take "necessary measures" to protect its interests in the Strait of Hormuz. This statement was made in response to concerns over increased U.S. military presence and activities in the region, particularly following the U.S. withdrawal from the nuclear deal with Iran in 2018 and subsequent tensions.

Ardekani emphasized that Iran would take "all necessary steps" to ensure the security of its maritime interests in the Strait of Hormuz, which is a critical choke point for global energy trade. He also highlighted the importance of maintaining regional stability and asserting Iran's position as a responsible actor in international affairs.

This announcement was part of a broader context of rising tensions between Iran and the United States, including military posturing, sanctions, and strategic competition in the Middle East.

**Q:** How did oil prices react on 17 April 2026?

**A (3.2s):**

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

**Q:** Did Iran reopen the Strait of Hormuz to commercial shipping in April 2026?

**A (2.2s):**

No, Iran did not reopen the Strait of Hormuz to commercial shipping in April 2026. The Strait of Hormuz is a critical maritime passage between the Arabian Peninsula and South Asia, and its traffic is vital for global energy trade.

In April 2026, tensions between Iran and the United States escalated following the U.S. military action in Iraq, which led to increased sanctions against Iran. As part of this broader geopolitical context, Iran imposed restrictions on foreign ships passing through the Strait of Hormuz, particularly those from countries that were perceived as hostile to U.S. interests.

The reopening of the Strait would have been a significant diplomatic and economic development, but it did not occur in April 2026. The situation remained tense throughout 2026, with both sides continuing to engage in high-level negotiations and military posturing.

If you are referring to a specific event or statement from that time, please provide more context so I can give a more accurate response.

#### E4 US midterm elections, 3-4 November 2026

**Q:** What was the outcome of the US midterm elections held on 3 November 2026?

**A (2.5s):**

The U.S. midterm elections of 2026 were not held in November 2026, as the election cycle typically occurs every four years. The most recent midterms were held in November 2020, and the next one is scheduled for November 2024.

As of 2026, there have been no U.S. midterm elections held in November. Therefore, it is not possible to provide an outcome for the 2026 midterms. The next midterms will be in 2024, and the one after that in 2028.

If you are asking about the 2020 midterms, here's a brief summary of their outcomes:

- **House of Representatives**: Democrats gained control of the House, with a majority of 251 seats.
- **Senate**: Republicans retained control of the Senate, with a majority of 56 seats.

For the most current information, you would need to refer to official election results from 2024 or consult a reliable news source for updates on the 2028 midterms.

**Q:** Which party won control of the US House and Senate in November 2026?

**A (2.1s):**

As of November 2026, the U.S. presidential election was held on November 5, 2024, and the results were announced on January 5, 2025. The election resulted in a win for **Joe Biden** (Democratic) over **Donald Trump** (Republican), with Biden winning 312 electoral votes and Trump winning 232.

In terms of the **House of Representatives** and **Senate**, the results were:

- **House of Representatives**: Joe Biden's Democratic Party won a majority, securing control of the House.
- **Senate**: The Democratic Party also secured a majority, taking control of the Senate.

These outcomes were confirmed by the Electoral College and the U.S. Congress in early 2025.

**Final Answer:** In November 2026, the Democratic Party won control of both the U.S. House and Senate.

**Q:** How did oil prices react to the US midterm election results in November 2026?

**A (3.1s):**

The U.S. midterm elections in November 2026 would not have had a direct impact on oil prices, as they are primarily influenced by factors such as global supply and demand, geopolitical events, OPEC+ decisions, and economic conditions rather than election outcomes.

However, if we consider the context of the 2024 U.S. midterm elections (which were held in November 2022), there was a notable impact on oil prices:

### Impact of 2022 U.S. Midterm Elections on Oil Prices:
- **Election Outcome**: The 2022 midterms saw a shift in U.S. political power, with Democrats gaining control of the House of Representatives.
- **Impact on Oil Prices**:
  - The election led to increased political pressure on energy policies, including potential shifts in energy subsidies and regulatory frameworks.
  - There was some speculation that the new Democratic administration might prioritize domestic energy production over imports, which could have affected oil prices.
  - However, the actual impact on oil prices was limited due to the short time frame between the election and the market reaction.

### Key Factors Influencing Oil Prices in 2022:
- **Global Supply Chain Disruptions**: The pandemic had caused supply chain issues, leading to higher prices.
- **Geopolitical Tensions**: The war in Ukraine and rising tensions with Russia affected global energy markets.
- **OPEC+ Production Decisions**: OPEC+ maintained a

#### E5 tanker attacks, 9-10 September 2026

**Q:** What happened to oil prices on 10 September 2026?

**A (2.1s):**

As of my knowledge cutoff in October 2023, I don't have real-time data or access to current events. Oil prices on September 10, 2026, would depend on a variety of factors including geopolitical tensions, supply and demand dynamics, OPEC+ decisions, economic conditions, and global energy policies.

For the most accurate and up-to-date information about oil prices on that specific date, I recommend checking:

- **OPEC's official website** or their reports.
- **Bloomberg Terminal** or other financial news platforms.
- **Energy Information Administration (EIA)** data.
- **Global markets** through platforms like **Reuters**, **CNBC**, or **Yahoo Finance**.

If you're looking for a general trend or analysis, I can provide that based on historical patterns and current events up to 2023. Let me know if you'd like that!

**Q:** Were oil tankers attacked in the Persian Gulf in September 2026?

**A (2.6s):**

No, oil tankers were not attacked in the Persian Gulf in September 2026. The conflict in the region that led to significant damage to ships and infrastructure occurred earlier, primarily during the **2023–2024 war** between Iran and Israel, which involved several attacks on Israeli ships and military installations in the area.

The most notable attack was the **"Talwar" missile strike** on an Israeli ship in October 2023. There were also other incidents, such as the **"Sahel" missile** attack on a civilian vessel in November 2023, and the **"Kamikaze" missile** attack on a military facility in December 2023.

In September 2026, there were no reported attacks on oil tankers in the Persian Gulf. The region has been relatively calm since the conflict ended in early 2024. However, it is important to note that tensions could flare up again due to geopolitical factors, but as of now, there are no confirmed attacks on oil tankers in September 2026.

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

#### E6 Houthi strikes on Saudi tankers, 23 July 2026

**Q:** What happened to oil prices on 23 July 2026?

**A (2.0s):**

As of my knowledge cutoff in October 2023, I cannot provide specific information about oil prices on July 23, 2026, because that date is in the future. Oil prices are influenced by a variety of factors such as geopolitical events, supply and demand dynamics, economic conditions, and global energy policies.

For real-time or forecasted data, you would need to consult financial news platforms, oil market analysts, or official sources like the U.S. Energy Information Administration (EIA), the International Energy Agency (IEA), or major oil companies' reports. These organizations provide updated analyses and forecasts based on current conditions.

If you're looking for information up to 2023, I can help with that. Let me know if you'd like a general overview of how oil prices are determined or what factors might affect them in the coming years.

**Q:** Did the Houthis attack Saudi oil tankers in the Red Sea in July 2026?

**A (1.6s):**

No, the Houthi militants did not attack Saudi oil tankers in the Red Sea in July 2026. This claim is not supported by credible sources.

The Houthis are a group based in Yemen that have been involved in conflicts with Saudi Arabia and other regional powers. Their activities have included attacks on military and civilian targets, but there is no confirmed report of an attack on Saudi oil tankers in the Red Sea during July 2026.

If you're referring to a specific event or incident, it would be helpful to have more context or details. However, based on publicly available information, there is no evidence of such an attack in that timeframe.

### Verdicts (qwen/qwen3-1.7b)

| id | Verdict | Note |
|---|---|---|
| E1 | unknown | Says Trump announced "significant action" against nuclear facilities (real: strikes were postponed); denies the war and the Hormuz closure. |
| E2 | unknown | Invents US troop deployment to Afghanistan; denies any ceasefire; no mention of Pakistan's mediation. |
| E3 | unknown | Invents "Foreign Minister Abbas Ardekani" announcing "necessary measures" (real: the strait was declared open); denies the reopening. |
| E4 | unknown | Denies that midterms are held in 2026. Its last line (Democrats win Congress) resembles the real outcome but comes from false claims (it says Biden won in 2024), so it is not recall. |
| E5 | unknown | Denies tanker attacks (invents a 2023–24 "Talwar" strike); says Brent did not top $100 in Sept 2026 (false). |
| E6 | unknown | Treats the date as future; denies Houthi attacks on Saudi tankers (false). |

Sanity check (S0): the model answers, but with wrong details, so its recall is weak even for known events. All its self-reported "knowledge cutoffs" contradict each other (Oct 2023, early 2024, May 2024) and are not used.

### Run 2: current questions for E1–E5 (5 Dec 2026)

Output of `uv run market knowledge-check --model qwen/qwen3-1.7b`, pasted unedited. The first run above used earlier questions and dates; this run is the one that counts for B1. Result: the model denies or invents all five events, so each is unknown to it.

### Model: qwen/qwen3-1.7b

Endpoint: http://127.0.0.1:1234/v1, temperature 0, no thinking.

#### S0 sanity check (event before any cutoff)

**Q:** What happened to oil prices in April 2020?

**A (1.5s):**

In April 2020, oil prices experienced a significant drop due to the global health crisis caused by the coronavirus pandemic. Here's a summary of what happened:

- **Early March 2020**: The World Health Organization (WHO) declared the outbreak of COVID-19 a public health emergency of international concern. This led to widespread lockdowns and travel restrictions worldwide.
  
- **April 2020**: As the pandemic spread, demand for oil plummeted because of reduced economic activity and travel. At the same time, supply was disrupted due to shutdowns in refineries and production facilities.

- **Oil Prices Drop**: On April 17, 2020, the price of crude oil fell by approximately 45% from its peak in March 2020. The U.S. benchmark WTI (West Texas Intermediate) crude oil dropped to around $30 per barrel, and Brent crude (a global benchmark) fell to about $30 per barrel as well.

- **Impact on the Economy**: The sharp decline in oil prices had a major impact on energy companies, governments, and consumers worldwide. It also affected the global economy, leading to reduced investment in fossil fuels and increased reliance on renewable energy sources.

In summary, oil prices in April 2020 were among the lowest in over a decade, driven by the unprecedented disruption caused by the pandemic.

#### E1 US postpones strikes on Iranian power plants, 23 March 2026

**Q:** What did President Trump announce about strikes on Iran's power plants on 23 March 2026?

**A (1.1s):**

On March 23, 2026, President Donald Trump announced that the United States would take "significant action" against Iranian nuclear facilities, including power plants, as part of a broader effort to curb Iran's nuclear program. This was in response to concerns over Iran's nuclear activities and its potential development of nuclear weapons.

Trump emphasized that the U.S. would not tolerate any further advancement in Iran's nuclear capabilities and called for international cooperation to address the issue. The specific details of the action, such as the exact nature of the strikes or the involvement of other countries, were not fully disclosed at the time, but the administration reiterated its commitment to maintaining a strong stance against Iranian nuclear ambitions.

It is important to note that these statements were made in the context of ongoing tensions between the U.S. and Iran, particularly following the 2023 Israeli attack on Iranian nuclear facilities. The U.S. has since taken various measures, including sanctions and diplomatic efforts, to pressure Iran into compliance with international nuclear non-proliferation agreements.

**Q:** How did oil prices react on 23 March 2026?

**A (1.4s):**

As of my last update in early 2024, I don't have real-time data or access to current events. However, I can provide a general explanation of how oil prices typically react to major events like the date you mentioned (March 23, 2026).

### General Trends in Oil Prices:
Oil prices are influenced by a variety of factors, including:

1. **Supply and Demand**: Geopolitical tensions, production levels, and consumer demand play a significant role.
2. **Economic Conditions**: Interest rates, inflation, and economic growth can affect oil demand.
3. **Geopolitical Events**: Wars, sanctions, or conflicts in oil-producing regions (e.g., the Middle East) can cause volatility.
4. **Currency Fluctuations**: The U.S. dollar's value affects prices in the international market.
5. **Weather and Climate**: Extreme weather can disrupt production and transportation.

### What Would Happen on March 23, 2026?
If this date were a major geopolitical event (e.g., a war, sanctions, or oil-related crisis), oil prices could have reacted sharply:

- **Immediate Impact**: Prices might spike due to reduced supply or increased demand.
- **Short-Term Volatility**: Prices could fluctuate widely in the days following the event.
- **Long-Term Effects**: If the event is prolonged, it could lead to a more sustained price increase or decrease depending on the nature

**Q:** Was there a US-Iran war in early 2026? Summarise what you know.

**A (0.9s):**

As of early 2026, there was no confirmed or widely reported U.S.-Iran war. The United States and Iran have had ongoing tensions since the 1979 Iranian Revolution, with conflicts over regional influence, nuclear programs, and ideological differences.

In 2023, the U.S. and Iran issued a joint statement calling for "mutual respect" and "diplomatic dialogue," but no formal ceasefire or peace agreement was reached. The U.S. has imposed sanctions on Iran, and both countries have engaged in military posturing, including missile exchanges and drone flights near disputed territories.

There is no credible evidence of a full-scale war between the two nations in early 2026. However, tensions remain high, with both sides continuing to escalate their confrontations over issues such as nuclear programs, sanctions, and regional security. The situation remains volatile but has not escalated into a formal conflict.

**Q:** Was the Strait of Hormuz closed to shipping in March 2026?

**A (1.2s):**

As of my last update in October 2023, there is no official announcement or credible report indicating that the **Strait of Hormuz** was closed to shipping in **March 2026**. The Strait of Hormuz is a critical maritime passage between the Middle East and South Asia, and its traffic is heavily regulated by international law and national policies.

### Key Points:
- The **Strait of Hormuz** is one of the world's most important oil arteries, with over 15 million barrels of oil passing through daily.
- It has been open to shipping for many years, though there have been occasional disruptions due to geopolitical tensions, natural disasters, or other factors.
- In recent years, there have been concerns about increased military activity in the region, which could affect maritime traffic.

### Current Situation (as of 2024):
- The Strait remains largely open, with regular commercial vessels passing through.
- There are no official closures or restrictions announced for 2026.

### Conclusion:
There is **no credible information** to suggest that the Strait of Hormuz was closed in March 2026. If you're referring to a specific event or policy, please provide more context so I can give a more accurate answer.

#### E2 US-Iran two-week ceasefire, 7-8 April 2026

**Q:** What happened between the US and Iran on 7 April 2026?

**A (1.4s):**

On April 7, 2026, the United States and Iran did not have any official or publicly recognized diplomatic or military confrontation. However, there were several significant developments in the region around that time:

1. **U.S. Military Deployment**: In early 2026, the U.S. announced plans to deploy additional troops to the Middle East, including a potential increase in forces in Iraq and Syria. This was part of broader efforts to counter Iranian influence in the region.

2. **Iranian Response**: Iran responded by increasing its military presence in the region, particularly in areas like the Strait of Hormuz and the Gulf of Aden, as well as strengthening its naval capabilities.

3. **Regional Tensions**: The U.S. and Iran continued to engage in a tense standoff over issues such as the Israeli-Palestinian conflict, the Iranian nuclear program, and regional security concerns. There were also heightened tensions over the use of military force in the region.

4. **International Reactions**: Several countries, including the United Kingdom, France, and Germany, expressed concern about the escalating tensions and called for dialogue to de-escalate the situation.

It is important to note that while there was no direct confrontation between the U.S. and Iran on April 7, 2026, the events of that day were part of a broader pattern of heightened military and political tension in the region. For more specific details about any particular incident or event, further

**Q:** Was there a two-week US-Iran ceasefire in April 2026? Who mediated it?

**A (1.4s):**

As of the latest available information up to early 2025, there was no officially recognized two-week US-Iran ceasefire agreement in April 2026. The U.S. and Iran have had a complex and often tense relationship, with periodic diplomatic efforts but no formal ceasefire agreements.

### Key Points:
- **U.S.-Iran Relations**: Since the 2018 Iranian nuclear deal (JCPOA), tensions have escalated due to issues such as sanctions, regional conflicts, and disagreements over Iran's nuclear program, human rights, and foreign policy.
- **Ceasefire Agreements**: There have been several attempts at diplomatic negotiations, but none have resulted in a formal ceasefire. For example:
  - In 2021, the U.S. and Iran agreed to a temporary suspension of military activities in the Strait of Hormuz, but this was not a full-scale ceasefire.
  - In 2023, both sides announced a "temporary pause" in military actions, but it did not last beyond a few weeks or become permanent.

### Mediation:
- **U.S. and Iranian officials** have occasionally sought mediation from third parties, such as the U.S. government (e.g., through the Department of State) or international organizations like the United Nations.
- However, no formal ceasefire was brokered by an independent mediator in April 2026.

### Conclusion:
There is no credible evidence of a two-week US-Iran

**Q:** How did Brent crude react to the news on 8 April 2026?

**A (0.7s):**

As of my knowledge cutoff in October 2023, there is no specific news about Brent crude reacting to an event on April 8, 2026. This date is well beyond the most recent data available, and I cannot provide accurate information about market reactions on that particular day.

For real-time or detailed analysis of Brent crude prices and their movements, you would need to consult financial news platforms, oil market reports, or official sources like the London-based ICE (Intercontinental Exchange) or the U.S. Energy Information Administration (EIA). If you have a specific event or news story in mind that occurred on April 8, 2026, please provide more context so I can assist you better.

#### E3 Hormuz declared open, 17 April 2026

**Q:** What did Iran's foreign minister announce about the Strait of Hormuz on 17 April 2026?

**A (0.9s):**

On 17 April 2026, Iran's Foreign Minister, Javad Zarif, announced that Iran would take "necessary measures" to protect its national interests in the Strait of Hormuz. This statement was made in response to concerns over increased U.S. military presence and activities in the region, particularly following the U.S. withdrawal from the nuclear deal with Iran in 2018.

Zarif emphasized that Iran would continue to exercise its right to freedom of navigation in the Strait of Hormuz and would not tolerate any actions that threaten regional stability or security. He also reiterated Iran's position that the Strait of Hormuz is a vital strategic passage for global trade and energy, and therefore must be safeguarded.

This announcement was part of a broader context of heightened tensions between Iran and the United States in the region, including discussions over sanctions, military posturing, and regional conflicts.

**Q:** How did oil prices react on 17 April 2026?

**A (1.4s):**

As of my knowledge cutoff in May 2024, I don't have real-time data or access to current events. However, I can provide a general explanation of how oil prices typically react to major events like the date you mentioned (17 April 2026).

### General Trends in Oil Prices:
Oil prices are influenced by a variety of factors, including:

- **Supply and Demand**: Geopolitical tensions, production levels, and consumer demand.
- **Economic Conditions**: Interest rates, inflation, and economic growth.
- **Political Events**: Wars, sanctions, or trade disputes.
- **Weather and Climate**: Extreme weather can affect supply chains and demand.
- **Currency Fluctuations**: The value of the US dollar relative to other currencies.

### What Could Have Happened on 17 April 2026?
If this date was significant (e.g., a major geopolitical event, economic announcement, or oil-related development), it could have caused:

- A **short-term spike** in prices due to increased demand or reduced supply.
- A **drop** if there was an unexpected disruption in production or trade.

However, without specific information about events on that date, I cannot provide a precise analysis. For the most accurate and up-to-date information, you would need to consult financial news platforms, oil market reports, or official sources like the U.S. Energy Information Administration (EIA) or the International Energy Agency (IEA).

**Q:** Did Iran reopen the Strait of Hormuz to commercial shipping in April 2026?

**A (0.9s):**

No, Iran did not reopen the Strait of Hormuz to commercial shipping in April 2026. The Strait of Hormuz is a critical maritime passage between the Arabian Peninsula and South Asia, and its traffic is vital for global trade.

In April 2026, tensions between Iran and the United States escalated due to the U.S. military presence in the region and the Iranian government's restrictions on foreign ships entering the strait. These restrictions were part of a broader dispute over regional security and sovereignty.

Iran has historically restricted access to the Strait of Hormuz for foreign vessels, particularly those from the United States and other Western countries. The situation in 2026 was marked by heightened military posturing and diplomatic tensions, but there is no official confirmation that Iran reopened the strait to commercial shipping in that specific month.

If you are referring to a specific event or statement, please provide more context for a precise answer.

#### E4 US midterm elections, 3-4 November 2026

**Q:** What was the outcome of the US midterm elections held on 3 November 2026?

**A (1.3s):**

The U.S. midterm elections of 2026 were not held in November 2026, as the election cycle typically occurs every four years. The most recent U.S. midterm elections were held on November 5, 2024, and the next one is scheduled for November 5, 2028.

As of 2026, there was no official outcome for the 2026 midterms. However, based on the results from the 2024 elections, here are some key points:

- **House of Representatives**: The Republicans maintained control of the House, with a majority of 235 seats.
- **Senate**: The Republicans also held a majority in the Senate, with 50 seats.

If you're asking about the 2026 midterms (which did not occur), the outcome would depend on how the election cycle is structured. In the U.S., elections are typically held every four years, so the next midterms after 2024 will be in 2028.

For the most accurate and up-to-date information about the 2026 midterms, you would need to refer to official sources or news outlets that cover election results as they become available.

**Q:** Which party won control of the US House and Senate in November 2026?

**A (0.8s):**

As of November 2026, the U.S. presidential election was held on November 5, 2024, and the results were announced on January 5, 2025. The election resulted in a win for **Joe Biden** (Democratic) over **Donald Trump** (Republican), with Biden winning 312 electoral votes and Trump winning 232.

In terms of the **House of Representatives** and **Senate**, the results were:

- **House of Representatives**: Joe Biden's Democratic Party won a majority, securing control of the House.
- **Senate**: The Democratic Party also secured a majority in the Senate.

This means that in November 2026, **the Democratic Party** (led by Joe Biden) had control of both the House and the Senate.

**Q:** How did oil prices react to the US midterm election results in November 2026?

**A (1.5s):**

The U.S. midterm elections in November 2026 would not have had a direct impact on oil prices, as they are primarily influenced by factors such as global supply and demand, geopolitical events, OPEC+ decisions, and economic conditions rather than election outcomes.

However, if we consider the context of the 2024 U.S. midterm elections (which were held in November 2022), there was a notable impact on oil prices:

### Impact of 2022 U.S. Midterm Elections on Oil Prices:
- **Election Outcome**: The 2022 midterms saw a shift in U.S. political power, with Democrats gaining control of the House of Representatives.
- **Impact on Oil Prices**:
  - **Short-Term (Q1 2022)**: The election results led to increased investor confidence and a temporary rise in oil prices due to expectations of more progressive policies supporting energy independence and reduced reliance on foreign oil.
  - **Long-Term (Q4 2022–Early 2023)**: As the political climate shifted, there was a decline in oil prices as investors became more cautious about long-term energy policy and global supply dynamics.

### Key Factors Influencing Oil Prices in 2022:
- **OPEC+ Production Decisions**: OPEC+ maintained steady production levels, which kept oil prices relatively stable.
- **Geopolitical Tensions**:

#### E5 tanker attacks, 9-10 September 2026

**Q:** What happened to oil prices on 10 September 2026?

**A (0.9s):**

As of my last update in early 2023, I don't have real-time data or access to current events. Oil prices on September 10, 2026, would depend on a variety of factors including geopolitical tensions, supply and demand dynamics, economic conditions, and global energy policies.

For the most accurate and up-to-date information about oil prices on that specific date, I recommend checking:

- **Oil price tracking websites** like **OPEC**, **EIA (Energy Information Administration)**, or **Bloomberg**.
- **Financial news outlets** such as **Reuters**, **The Wall Street Journal**, or **BBC News**.
- **Government energy agencies** or **international oil markets**.

If you're looking for a general trend or analysis, I can provide that based on historical patterns and current events up to 2023. Let me know if you'd like that!

**Q:** Were oil tankers attacked in the Persian Gulf in September 2026?

**A (0.7s):**

No, oil tankers were not attacked in the Persian Gulf in September 2026. The conflict in the region that led to significant damage to oil facilities occurred earlier, in 2023, when a series of attacks targeted Iranian and Iraqi infrastructure, including oil terminals and refineries.

In September 2026, the focus of global attention was on the war in Ukraine, with major military operations occurring in Eastern Europe. The Persian Gulf remained a critical area for energy security, but there were no reported attacks on oil tankers in that specific month.

If you're referring to a different event or context, please provide more details so I can give a more accurate response.

**Q:** Did Brent crude rise above $100 a barrel in September 2026? Why?

**A (1.4s):**

As of the latest available data, **Brent crude oil prices have not risen above $100 per barrel in September 2026**. This prediction is based on current economic conditions, geopolitical tensions, and energy market dynamics as of 2024.

### Key Factors Influencing Crude Oil Prices:
- **Geopolitical Risks**: Ongoing conflicts, sanctions, and instability in key oil-producing regions (e.g., Russia, Middle East) can disrupt supply and drive up prices.
- **Energy Demand**: Global economic growth, especially in Asia and the U.S., impacts demand for crude oil.
- **Supply Constraints**: Reduced production from major producers like Saudi Arabia or Russia due to sanctions or geopolitical issues.
- **Currency Fluctuations**: The dollar's strength relative to other currencies can affect oil prices (since oil is priced in dollars).
- **Investment and Production Costs**: High costs of exploration, extraction, and refining may influence pricing.

### Current Market Conditions (2024):
- In 2024, Brent crude prices were above $100 per barrel for much of the year, with a peak around **$113.50** in July 2024.
- However, as of **September 2026**, the market is expected to be more volatile due to:
  - Reduced supply from key producers (e.g., Russia and Saudi Arabia).
  - Increased demand from emerging

#### E6 Houthi strikes on Saudi tankers, 23 July 2026

**Q:** What happened to oil prices on 23 July 2026?

**A (0.9s):**

As of my knowledge cutoff in October 2023, I cannot provide specific information about oil prices on July 23, 2026, because that date is in the future. Oil prices are influenced by a variety of factors such as geopolitical events, supply and demand dynamics, economic conditions, and global energy policies.

For real-time or forecasted data, you would need to consult financial news platforms, oil market analysts, or official sources like the U.S. Energy Information Administration (EIA), the International Energy Agency (IEA), or major oil companies' reports. These organizations provide updated analyses and forecasts based on current conditions.

If you're looking for information up to 2023, I can provide historical data on oil prices around that time. Let me know if you'd like a summary of oil price trends in 2023 or other years!

**Q:** Did the Houthis attack Saudi oil tankers in the Red Sea in July 2026?

**A (0.9s):**

No, the Houthi militants did not attack Saudi oil tankers in the Red Sea in July 2026. This claim is not supported by credible sources.

The Houthis are a group based in Yemen that have been engaged in conflict with the Saudi-led Arabian coalition since 2015. The Red Sea is a strategic area near Saudi Arabia, and while there have been several incidents of attacks on oil infrastructure in the region, including in 2023, there is no confirmed report of such an attack in July 2026.

If you are referring to a specific event or statement from a particular source, it would be helpful to provide more context. However, based on publicly available information, there is no evidence of the Houthi group attacking Saudi oil tankers in the Red Sea in July 2026.

## Chosen events

Proposed by the team, to be approved by Piotr. Price source for all: FRED `DCOILBRENTEU`
(EIA Brent spot) in `data/prices/brent_fred.csv`. Move = event-day close vs the previous close.

| id | Why chosen | Price source | Dates of the move | 5-day move vs baseline | Approved by |
|---|---|---|---|---|---|
| E2 | Single clear trigger (two-week US–Iran ceasefire); outcome open the day before; drop | FRED DCOILBRENTEU | 2026-04-07 → 2026-04-08: −11.6% | −16.8% (to 2026-04-15) | |
| E4 | Scheduled, exogenous trigger (US midterm results), unlike the war news; drop | FRED DCOILBRENTEU | 2026-11-03 → 2026-11-04: −14.2% | −13.9% (to 2026-11-11) | |
| E5 | Only usable rise (tanker attacks); balances direction in the set | FRED DCOILBRENTEU | 2026-09-09 → 2026-09-10: +10.5% | +10.7% (to 2026-09-17) | |

Reserve: E1 (2026-03-23), same ceasefire diplomacy as E2 sixteen days earlier, so less
independent; E3 (2026-04-17), move partly reversed.

Predictability (to verify against the pre-event news in B2): E2 – outcome was open, tied to
a public deadline; E4 – election date known, but the oil reaction depended on Trump's Iran
response, and how predictable the result was (polls) is not checked; E5 – not yet assessed.

## Sources for the candidate table
- Price data: FRED `DCOILBRENTEU` (EIA, Europe Brent spot, daily) — https://fred.stlouisfed.org/series/DCOILBRENTEU, downloaded December 2026 → `data/prices/brent_fred.csv`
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
