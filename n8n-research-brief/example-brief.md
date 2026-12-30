<!-- Real output from the test run on 30 December 2026, unedited. -->

# Solar home AI server vs cloud in South Africa

**Bottom line:** The notes do not support a clear yes/no: no source gives a full 3-year solar-powered TCO for one South African user, and none prices a Mac Studio or solar PV/battery in that comparison [3][13]. Available figures split: local hardware can beat API fees at high use, but a 3-year calculator shows local costing $1,745 more at low use [1][4].

## Key facts
- RunLocalAI 3-year TCO: RTX 4090 rig $2,088 ($1,899 hardware + $189 electricity at $0.16/kWh, 4 h/day at 60% utilisation, 1.1B tokens) vs $344 cloud-API at $0.30/M tokens; local $1,745 more; break-even 193.4M tokens/month [1].
- Local AI Ops: RTX 3090 8B model at 500 queries/day ~150W (~30% utilisation), $16–25/month electricity; 3-year local ~$2,300 vs ~$13,500 GPT-4o or ~$12,150 Claude 3.5 Sonnet API [4].
- SA costs: NemesisNet 2026 NERSA metro baseline R4.00/kWh; 450W RTX 4090 24/7 ~10.8 kWh/day, ~R1,300/month; total running ~R6,000/month; entry hardware ~R80,000–R120,000 [3]. A 40-staff firm: cloud R794,400 vs local R673,200 over 3 years, break-even ~month 17; entry installs R200,000–R350,000; ongoing R4,000–R9,500/month [2].
- Hardware: used RTX 3090 Dec 2026 median ZAR 28,629; cheapest delivered-to-SA ~ZAR 28,971, import tax excluded [6]; SA retailer R13,500 out of stock [8]. New 2026 Mac Studio from R53,999 [9].
- Solar: Q4 2026 index checked 16 Dec 2026: median 5kW hybrid inverter R16,751, ~5kWh lithium battery R17,509, 5kW hybrid kit equipment-only R58,443 [10]; Booc Dec 2026: 5kW hybrid inverters ~R14,000–R16,000, 5kWh lithium batteries ~R11,000–R17,000 before panels and installation [7].
- Cloud GPU SA: as of 2026-10-11 H100 PCIe R37.83/GPU/hr, RTX 4090 R6.85/GPU/hr, RTX 5090 R9.28/GPU/hr [14]; Spheron 29 Dec 2026 H100 SXM5 $2.86/GPU/hr on-demand, $1.30 spot [12].

## Options and trade-offs
- Local server: high upfront hardware and SA electricity; can win at high usage [1][4]. Solar/battery costs are additional and not in the TCO figures [3][10]; UPS/generator backup is flagged for load shedding [3].
- Cloud GPU rental or API: SA-located GPU rates as of 2026-10-11 R6.85/GPU/hr for RTX 4090 to R37.83/GPU/hr for H100 PCIe [14]; H100 SXM5 $1.30–$2.86/GPU/hr [12]. API calls $344 over 3 years at low volume vs $12,150–$13,500 at 500 queries/day [1][4].

## What's uncertain
- Used RTX 3090 price: R13,500 out of stock vs ZAR 28,629 median [6][8].
- Break-even differs by orders of magnitude: 193.4M tokens/month [1] vs ~5,000–10,000 API calls/day [3].
- $0.30/M blended 8B cloud rate dated May 2026; flagship rates cited ~$2.50/M input and $15/M output for GPT-5.4 and ~$3/M input and $15/M output for Claude Sonnet 4.6 [3].
- Installed solar costs not well represented by index medians [10]; no solar/Mac Studio TCO [3][13].

## Worth looking into next
- What is the installed cost of a 5kW hybrid solar+battery system in South Africa in Dec 2026?
- What is the 3-year TCO for a used RTX 3090 or Mac Studio at 500 queries/day using R4.00/kWh and solar?
- How much do load-shedding UPS/generator costs add?

## Check before relying on
- "NemesisNet ... entry hardware ~R80,000–R120,000 [3]": wrong source number

## Sources
1. Local AI cost calculator — total cost of ownership vs cloud APIs - https://www.runlocalai.co/cost-calculator
2. Local LLM vs Cloud AI: What Does AI Cost a South African Business at Scale? - Local LLM - https://localllm.co.za/local-llm-vs-cloud-ai-what-does-ai-cost-a-south-african-business-at-scale/
3. Self-Hosted AI vs Cloud APIs: What South African Businesses Need to Know – NemesisNet Lab - https://blog.nemesisnet.co.za/self-hosted-ai-vs-cloud-apis-what-south-african-businesses-need-to-know/
4. Local LLM vs OpenAI API: Cost Calculator and Break-Even Analysis | Local AI Ops - https://localaiops.com/posts/local-llm-vs-openai-api-cost-calculator-break-even-analysis/
5. Local LLM vs Cloud API Cost Calculator: When to Self-Host - https://www.sitepoint.com/local-llms-vs-cloud-api-cost-analysis-2026/
6. Used RTX 3090 price in South Africa — from ZAR 28,952 delivered | PCPrice.Watch - https://www.pcprice.watch/search/RTX3090/ZA/GPU
7. Inverter and Battery Prices in South Africa | Booc - https://www.booc.co.za/guides/inverter-and-battery-prices/
8. RTX 3090 24GB + Warranty - https://www.bobshop.co.za/rtx-3090-24gb-warranty/p/619009497
9. Mac Studio (2026) - Build Your Own - New - https://macshack.co.za/products/mac-studio-2026-build-your-own-new
10. Solar Price Index South Africa Q3 2026 | SolarGuide - https://www.solarguide.co.za/solar-price-index/
11. DGX Spark vs Renting Cloud GPUs: Cost and Privacy for Local AI - https://evezone.evetech.co.za/deep-dives/dgx-spark-vs-renting-cloud-gpus-cost-and-privacy-for-local-ai
12. GPU Cloud Providers in Africa 2026: H100 Availability and POPIA Data Residency | Spheron - https://www.spheron.network/blog/gpu-cloud-providers-africa-2026/
13. Beyond APIs: Building a sovereign AI factory - https://www.katalitix.com/articles/beyond-apis-building-a-sovereign-ai-factory
14. GPU Rental Prices in South Africa — H100 from $3.50/hr, in ZAR | GPU Index | Runyard - https://www.runyard.dev/gpus/country/south-africa
15. Running Local LLMs: A Practical Guide for Production – NemesisNet Lab - https://blog.nemesisnet.co.za/running-local-llms-a-practical-guide-for-production/

---
3 web searches, 15 sources, fact-check: 1 issue(s). $0.028, 86s. Model: deepseek/deepseek-v4.1-flash-1214 via OpenRouter.
