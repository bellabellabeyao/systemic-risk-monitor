"""
Signal board: the judgement layer of the monitor (traffic lights), organised on the same spine as the model.

Spine: 4 stages (Fragility -> Triggers -> Amplifiers -> Systemic threshold) x 2 lenses (Broad, AI).
The model's four links map onto the stages (see STAGES). The signal board is NOT scored.

This module is the single source for the dashboard grid, the per-stage tables and the Excel workbook
(tools/build_signal_board_xlsx.py), so they never disagree. It is refreshed by a daily scheduled task
(see README, "Daily refresh"); every reading carries its date and source, and `refreshed=False` marks a
reading carried over from an earlier update.

signal / prev: "GREEN" | "AMBER" | "RED"; prev "" = not tracked at PREV_ASOF (new row).
Rule to place a row: level of an excess = Fragility; a shock or fast change = Triggers;
a mechanism that forces selling or spreads losses = Amplifiers; a buffer, and whether it gives way = Threshold.
"""
AS_OF = "1 Dec 2026 (US close)"
PREV_ASOF = "29 Jul 2026"

# key, number, display name, question, model link (sysrisk.config.PILLARS value)
STAGES = [
    ("fragility", "1", "Fragility", "Why is the system vulnerable?", "Build-up"),
    ("triggers", "2", "Triggers", "What sets it off?", "Trigger"),
    ("amplifiers", "3", "Amplifiers", "Why does it spread?", "Contagion"),
    ("threshold", "4", "Systemic threshold", "When is it systemic?", "Shock absorbers"),
]
LENSES = [("broad", "Broad system"), ("ai", "AI channel")]

# ---------------------------------------------------------------- themes (one row per thing we monitor)
# key, stage, lens, theme, model series ids (sysrisk.config), comment, July board signal (for "change")
# The theme score is computed (see sysrisk/unified.py) from its model series and judgement series below.
THEMES = [
    ("agg_lev", "fragility", "broad", "Aggregate leverage (household, corporate, government, credit gap)",
     ["credit_gap", "hh_dsr", "hh_debt", "corp_debt", "rzone", "fiscal"],
     "Households deleveraged; corporate and government debt high. Total non-financial debt flat at 2.59x GDP.", "AMBER"),
    ("nonbank", "fragility", "broad", "Non-bank leverage (margin, hedge funds, private credit)",
     ["nbfi_leverage", "margin", "hf_repo", "hf_rv_lev", "bank_nbfi"],
     "Hedge-fund leverage highest since 2013 (Fed FSR); private-credit defaults near a record (Fitch 6.2% in Oct) and named by the Fed; Q3 tenders at the big NAV BDCs only ~40% met and non-traded BDC outflows $4.1bn, though 12 of 13 smaller funds paid November tenders in full; sub-scale BDCs consolidating; margin debt near record.", "AMBER"),
    ("valuation", "fragility", "broad", "Valuation stretch (credit pricing, equities, housing)",
     ["ebp_sentiment", "eq_val", "house_gap", "low_vol"],
     "Credit priced for perfection, equities near record valuations (CAPE ~40); the Fed calls house prices substantially above fundamentals; 30y mortgage 7.21% (25 Nov), from 7.28%, and homebuilder sentiment at its lowest since 2012.", "RED"),
    ("em_imb", "fragility", "broad", "EM imbalances and reserve adequacy", [],
     "EM corporate spreads resilient (no newer aggregate print); the dollar near a 20-month high (DXY ~104.7 on 1 Dec, intraday) and Argentina's spread jumped, so weak sovereigns and energy importers are the soft spots.", "AMBER"),
    ("ai_fin", "fragility", "ai", "AI financing structure (off-balance-sheet, circular, debt-funded capex)", [],
     "The Fed's stability report puts AI debt above $1.1tn and off-balance-sheet leases and commitments above $3tn, and flags circular financing; Nvidia's guarantees reach up to $118bn and it says it will be far more selective; Moody's cut its outlook and S&P reportedly put it on CreditWatch; S&P put Nvidia's AA on CreditWatch negative (reported, not confirmed from S&P); Anthropic ($83 IPO, suppliers ~$26bn) closed at a record $110.76 on 1 Dec, with unlocks from 15 Dec; Huang told House committees on 1 Dec that Nvidia complied with export controls (Senate hearing 3 Dec).", ""),
    ("vol", "triggers", "broad", "Volatility shock (VIX, MOVE, FX vol)", ["vix", "move", "fx_vol"],
     "VIX ~19.4 on 1 Dec (-12%), back below 20 for the first time since the selloff, from 35.9 on 20 Nov (intraday 40.0), the highest close since spring 2025; MOVE peaked at 114 in Oct (no newer print).", "GREEN"),
    ("spread_chg", "triggers", "broad", "Credit spread widening", ["credit_widen", "em_stress"],
     "HY 368bp on 27 Nov (no newer print), in from the 377bp 52-week closing high of 25-26 Nov, still +108bp from the Aug low and below the ~400bp line. CCC 1,409bp (27 Nov), widest since 2020 mid-week. French-German 10y ~147bp (12 Nov).", "AMBER"),
    ("stress", "triggers", "broad", "Realised stress (stress indices, bank equity, credit-line draws, lending)",
     ["stlfsi", "nfci", "bank_rel_dd", "ci_draw", "pc_mark", "sloos_ci", "cre_delinq"],
     "Stress indices still below normal; companies drawing credit lines fast; private-credit marks lagging HY; Oct loan survey: tighter standards for small firms, CRE and loans to non-banks.", "GREEN"),
    ("curve", "triggers", "broad", "Term spreads / yield curve", [],
     "10y back above 5% on 1 Dec (~5.02-5.05%, +~10bp) after a firm ISM (55.4) and JOLTS (7.74m); 2s10s ~+19bp on 30 Nov, positive, not inverted; a 9 Dec hike is priced at ~92-94% or fully.", "AMBER"),
    ("ai_trig", "triggers", "ai", "AI repricing triggers (AI credit, demand signals, project stress)", [],
     "CoreWeave CDS a record ~1,314bp after its biggest one-day jump (25 Nov, >70% implied default odds) and Oracle CDS a record ~356-371bp, through the 350bp watch line; record CDS at Alphabet too. Project stress now RED: a Jupiter loan slice sold at ~85c, ING's loan auction failed and Asian GPU loans froze after a new US chip rule. Oracle CDS at a record ~371bp at the 30 Nov close (single source). Chips rallied again on 1 Dec (AMD ~+8%, Nvidia ~+3%); equity bounces have not reached credit; no hyperscaler capex guidance cut yet.", ""),
    ("crowded", "amplifiers", "broad", "Crowded trades and positioning", ["lf_ust_short"],
     "Whiplash easing but not over: S&P +0.81% on 1 Dec and +0.65% on 30 Nov after +5.6% and -8.6% weeks; VIX ~19.4, just below 20 for one day; November the worst since 2008 for S&P and Nasdaq; margin debt still near a record.", "AMBER"),
    ("corr", "amplifiers", "broad", "Correlation and common drivers", ["absorption", "stock_bond", "dy_total", "granger_dgc"],
     "Financials driven by a few common factors; Treasuries hedge properly (10y up ~10bp as the S&P rose 0.8% on 1 Dec; -12bp as it fell 3.7% on 20 Nov); gold fell as stocks rose on 1 Dec.", "GREEN"),
    ("sifi", "amplifiers", "broad", "Spillovers from large institutions", ["srisk_gdp", "dcovar_max", "dcovar_private", "dealer_lev"],
     "Capital shortfall in a crash still low; tail spillovers mid-range; FSB 2026 G-SIB list (25 Nov) keeps the same 29 banks, BNP Paribas up a bucket, MUFG down.", "AMBER"),
    ("ai_amp", "amplifiers", "ai", "AI concentration and leverage on AI exposure", ["concentration"],
     "Top 10 stocks ~39% of the S&P 500 (before this week's chip crash); leverage sits on the same names; margin debt eased only 2.1% in Oct to $1.45tn.", ""),
    ("bank_cap", "threshold", "broad", "Bank capital and liquidity", [],
     "Large banks well capitalised and liquid (Fed FSR; Q3 CET1 10.0-13.9% at the big four), but unrealised securities losses grow with yields; IMF's weak-bank tail 22% of assets.", "GREEN"),
    ("mm_spreads", "threshold", "broad", "Short-term funding (CP, cross-currency basis)", ["cp_spread", "a2p2", "fin_cp"],
     "Bank and corporate short-term funding cheap; no dollar shortage; USD/JPY 159.5 and DXY 104.4 on 30 Nov, close to the 160 level seen as a possible intervention trigger; BoJ's Ueda signalled further hikes.", "GREEN"),
    ("repo", "threshold", "broad", "Repo, reserves and the reverse-repo cushion", ["reserves_gdp", "rrp_buffer", "sofr_iorb", "tgcr_iorb"],
     "Reverse-repo cushion gone; repo traded above the Fed floor around month-end, easing since (SOFR ~2bp below IORB on 9 Nov).", "AMBER"),
    ("cb_fac", "threshold", "broad", "Central bank backstops (repo facility, swap lines)", ["srf_usage", "swap_lines"],
     "Backstops ready and barely used.", "AMBER"),
    ("mkt_liq", "threshold", "broad", "Market liquidity and dollar funding", ["usd_6m"],
     "Dollar near its 19-month high (DXY ~104); Treasury demand at auctions softer (weakest foreign share at a 10y auction since Oct 2023) and front-end depth thinner per the Fed; no reported dysfunction; 10y back above 5% on 1 Dec (~5.02-5.05%).", "GREEN"),
    ("ai_abs", "threshold", "ai", "Absorption of AI credit losses (banks, insurers, credit supply)", [],
     "The Fed counts close to $1tn of AI-linked exposure at the largest banks; banks sell data-centre loans only at a discount (HSBC Jupiter ~85c, ING auction failed, SocGen >90c) and Asian GPU loans froze after the new US chip rule. Unsecured AI high yield is shut; CoreWeave's $4.3bn six-year loan secured on GPUs and a Meta contract (SOFR+325bp, expected investment grade, cut from $4.5bn) takes orders until 3 Dec, while its unsecured 2032 bonds trade below 75c.", ""),
]

# ---------------------------------------------------------------- underlying series
# judgement series (no usable model time series, or a different measure)
# key (-> THEMES), metric, signal, prev, reading, note/what to watch, source, as of, refresh code, refreshed
DETAIL = [
    # agg_lev
    ("agg_lev", "Total non-financial debt-to-GDP", "AMBER", "AMBER",
     "2.59x GDP in Q2, flat; $84.1tn outstanding.", "Stable in aggregate; mix tilting to government.",
     "Fed Z.1, 11 Sep 2026", "Q2 2026", "Z.1 table D.3", False),
    # nonbank
    ("nonbank", "Private credit", "RED", "AMBER",
     "November tender results (13 mostly smaller private-credit funds and BDCs, final results filed 2-27 Nov): only one prorated (Onex Direct Lending BDC, 7.07% of tendered shares accepted); Golub's private credit fund had requests of ~96% of its offer, all accepted; Nuveen Churchill and Bain Capital requests well inside their offers (CrowdfundedWealth census, site's arithmetic). Fitch US private-credit default rate 6.2% (trailing 12m, Oct), down from the record 6.3% in Sep; 6 defaults in Oct vs 8 in Sep; firms with EBITDA under $25m 10.7%; Proskauer index 2.41% (from 2.51%). Fed FSR (13 Nov): private-credit loan default rate at the upper end of its short history, elevated PIK use signals repayment strain, perpetual BDCs still limit redemptions and net flows negative; hedge-fund leverage highest since 2013. Non-traded BDCs: Q3 redemptions exceeded new capital by $4.1bn (Stanger, preliminary). Q3 tenders: NAV BDCs asked $13.8bn (11.5% of NAV), ~40% met (BCRED 49.9% paid, Apollo ADS 33.9%, Blue Owl OTIC 12.8%); Goldman Sachs Private Credit Corp met all (~2% asked). GSBD Q3 non-accruals 4.2% at fair value (2.9% Q2). Consolidation: Investcorp Credit BDC to merge into BCIC at 90% of NAV; BCIC Q3 non-accruals 6.0% at cost, NAV/share -9.4%; Ares to buy Apollo's MidCap Financial (~$2.6bn EV).",
     "One month's easing does not change the picture: defaults stay near the record and small borrowers are worst. Gates hold, so stress shows in defaults, non-accruals, gates, PIK and consolidation of sub-scale BDCs. The Fed now names it in its stability report. Watch Q4 tender announcements. The smaller funds paid in full in November; the large NAV BDCs report Q4 tenders early next year.",
     "Fed Financial Stability Report 13 Nov 2026; Fitch via Investment Executive 17 Nov; Proskauer 27 Oct; Stanger via AltsWire 12 Nov; GSBD Q3 results 6 Nov; SEC Schedule TO-I/A tracker; ICMB/BCIC release 11 Nov; Reuters via Fixed Income News Australia 16 Nov; CrowdfundedWealth tender census 27 Nov", "27 Nov 2026", "manual_overlay: bdc_nonaccrual", False),
    # valuation
    ("valuation", "Equity CAPE (Shiller)", "RED", "RED",
     "40.7 in Oct (monthly), 98.9th percentile since 1881; only 1999-2000 was higher. Daily estimate ~40.2 on 11 Nov (multpl, different method).",
     "Signals low 10-year returns; not a timing tool.",
     "Shiller data via thetrading.tools; multpl 11 Nov", "11 Nov 2026", "multpl / Shiller ie_data", False),
    ("valuation", "Real estate price-to-income", "AMBER", "AMBER",
     "Fed FSR (13 Nov, data to 28 Oct): house prices 'substantially above their historical relationship with fundamentals', price-to-rent stable at high levels, slight model-valuation declines in Sep. 30y mortgage 7.21% (25 Nov, released early for Thanksgiving), from 7.28% on 19 Nov (7.40% Oct peak); 6.26% a year ago; 15y 6.66%. Case-Shiller +2.1-2.7% y/y; real prices falling. NAHB homebuilder index 25 in Nov, the lowest since Apr 2012.",
     "Affordability worse than July; the 25 Nov dip is small and hike pricing keeps rates above 7%. Watch rates back above 7.40%.",
     "Fed Financial Stability Report 13 Nov 2026; Freddie Mac PMMS 19 and 25 Nov (GlobeNewswire); S&P Cotality Case-Shiller; NAHB via Yahoo Finance 17 Nov", "25 Nov 2026", "FRED: MORTGAGE30US", False),
    # em_imb
    ("em_imb", "EM external positions", "AMBER", "AMBER",
     "EMBI GD spread 187bp end-Q3 (no newer aggregate print); ICE BofA EM corporate spread 180bp (9 Nov). Weak spots widening: Argentina's EMBI spread 939bp on 6 Nov, from 787bp on 30 Oct. Dollar near a 20-month high: DXY ~104.68 on 1 Dec (+0.25%, intraday; more than +3.5% since early November), after 104.39 at the 30 Nov close; 10y Treasury back above 5%.",
     "Risk is a dollar + US rates shock hitting energy importers; the dollar leg is now moving.",
     "SSGA Q3 2026; FRED BAMLEMCBPIOAS; Rio Times 6 Nov; FinScans 1 Dec (citing FXStreet, intraday DXY); Zhitong via Longbridge 30 Nov (DXY close)", "1 Dec 2026", "-", True),
    ("em_imb", "Reserve adequacy / external debt", "AMBER", "AMBER",
     "Uneven across EMs; weaker sovereigns face higher rollover costs (carried).", "Short-dated external debt is the weak spot.",
     "World Bank GEP (carried)", "Jun 2026", "-", False),
    # ai_fin
    ("ai_fin", "Off-balance-sheet obligations", "RED", "",
     "Fed FSR Box 2.2 (13 Nov): advanced-computing leases not yet commenced exceed $1tn, and other obligations (take-or-pay, residual value guarantees) exceed $2tn, both undiscounted; the Fed flags circular financing. Moody's: ~$970bn of hyperscaler lease commitments, ~$660bn not yet on balance sheet. Nvidia (Q3 FY27, 17 Nov): cloud service agreements plus data-centre lease commitments $102bn, from $74bn a quarter earlier; its July filing showed $36bn of off-balance-sheet agreements and backstops for AI cloud providers (via CNBC).",
     "Fixed commitments behave like debt in a downturn but are not counted as debt. The Fed's own tally is now above the earlier private estimates.",
     "Fed Financial Stability Report 13 Nov 2026 (Box 2.2); Van Nieuwerburgh (2026) BPEA draft, citing Moody's; Nvidia CFO remarks via Constellation Research 17 Nov; CNBC via Superpower Daily 17 Nov", "17 Nov 2026", "narrative: ai_obs", False),
    ("ai_fin", "Circular and vendor financing", "RED", "",
     "Anthropic IPO (priced $83 on 18 Nov; ~$81bn raised, ~$93.5bn with the over-allotment): seven suppliers bought ~$26bn of shares at the IPO price (Google ~$10bn, Nvidia $10bn, AMD ~$2.5bn). 1 Dec: a record close of $110.76 (+4.05%; +50% from the 25 Nov intraday low), as brokers initiated coverage (targets $90-125). Earlier closes: $97.17 (19 Nov), $88.91 (20 Nov), $87.64 (23 Nov), $81.91 (24 Nov) and $82.79 (25 Nov, intraday low $73.85), two closes below $83; then $91.88 on 27 Nov (+11%) and a record $106.45 on 30 Nov (+15.9%, ~377m shares; intraday high $108.99, still below the $115.10 debut high) as it joined the MSCI large-cap indexes at the 30 Nov close (7.58bn shares, foreign inclusion factor 0.13), with index-fund buying cited; Amodei's 30 Nov essay says pretraining of the next model is delayed by at least six weeks, to January. FTSE Russell (14 Dec) and Nasdaq-100 (21 Dec) entries are reported, not confirmed; first lockup release 15 Dec (up to ~303m shares). Nvidia: maximum gross guarantees $118bn (incl. up to $105bn for buildings supporting OpenAI leases), $32bn of conditional neocloud commitments, equity stakes $65.5bn non-marketable and $44.2bn marketable; says it will be far more selective on AI financing. Huang reinstated as CEO on 23 Nov; the SEC accounting probe and a preliminary California AG probe continue; Huang due before a House committee on 1 Dec. Moody's cut Nvidia's outlook to stable on 19 Nov over the leadership exit; two secondary sources now report S&P put Nvidia's AA on CreditWatch negative on 25 Nov (oversight, succession, key-man risk; possible one-notch cut within 90 days), not confirmed from S&P. StockAnalysis (25 Nov) cites S&P's research update for the CreditWatch placement (decision within 90 days, at most one notch unless probes widen); still not seen on S&P's own site. 1 Dec: Huang told closed-door House committees he did not believe a Megaspeed executive was a Chinese intelligence asset and that Nvidia complied with export controls; general counsel 2 Dec, public Senate Banking hearing 3 Dec. Nvidia ~+3% on 1 Dec (~$156.7) after $152.55 on 30 Nov (-25.5% in November); the President floated a possible US government stake in Nvidia (AP). Fed FSR (13 Nov) flags circular financing in the AI build-out.",
     "Supplier, investor and lender are the same party: one problem becomes two. The suppliers' IPO stake is now ~33% in the money, but the loop has not shrunk, the main guarantor faces probes and rating pressure, and lockups add supply from 15 Dec. Still RED. Watch the 3 Dec Senate hearing, S&P's CreditWatch outcome and the 15 Dec unlock.",
     "Anthropic S-1/A via Dataconomy 12 Nov; Fortune 18 Nov; Nvidia Q3 FY27 release and filings 17 Nov; Fed FSR 13 Nov; Reuters via Investing.com 20 Nov; FinanceFeeds 23 Nov; investingLive 19 Nov (Moody's); 456X Research 29 Nov (S&P CreditWatch, unconfirmed); Motley Fool 27 Nov; CEO Economy 29 Nov (closes, index and lockup calendar); Capp Notes 27 Nov; Chip Dispatch 30 Nov (30 Nov close, MSCI terms); The Company Chronicle 30 Nov; ai.lounge.ai 29 Nov (S&P CreditWatch, hearings, secondary); CNBC 17 Nov (hearing dates); StockAnalysis 25 Nov (citing S&P research update); TokenPost and 24/7 Wall St. 1 Dec (Anthropic); Vista Partners 1 Dec (Huang remarks); AP via The Library 1 Dec; Motley Fool 1 Dec", "1 Dec 2026", "-", True),
    ("ai_fin", "Debt-funded capex", "RED", "",
     "Fed FSR (13 Nov): advanced-computing debt issuance above $680bn by Oct 2026, ~5x 2023's $130bn; ~31% of non-financial IG issuance (under 6% in 2023); public advanced-computing debt outstanding above $1.1tn. Big-4 Q3 capex ~$203bn; capex exceeded operating cash flow at Alphabet, Amazon and Meta. Hyperscaler bonds ~$296bn this year to 9 Nov; Barclays sees $300-320bn for 2026. CoreWeave debt $46.9bn at Q3 (from $35.1bn); Nebius plans ~$40bn of 2027 capex, up to 85% from prepayments and ABS. Nvidia long-term debt $32.4bn at Q3 FY27, from $7.5bn.",
     "Each step up in capex now needs external funding, at rising coupons; the Fed says the build-out could soon surpass the 1990s telecom cycle.",
     "Fed Financial Stability Report 13 Nov 2026 (Box 2.2); company Q3 results; TokenPost 9 Nov; Barclays via The Next Web 15 Nov; TechCrunch 12 Nov; Nvidia Q3 FY27 release 17 Nov", "17 Nov 2026", "BBG: CAPEX / CF_CASH_FROM_OPER", False),
    # vol
    # spread_chg
    ("spread_chg", "US HY OAS (change)", "AMBER", "GREEN",
     "368bp on 27 Nov (-9bp; Equibles FRED mirror, not yet seen on FRED itself), in from the 52-week closing high of 377bp on 25 Nov (26 Nov 377bp, Thanksgiving, likely carried forward); the 30 Nov print is not yet out. Path: 323bp (13 Nov), 352bp (19 Nov), 376bp (20 Nov), 363bp (23 Nov), 372bp (24 Nov); 260bp on 28 Aug. CCC 1,409bp on 27 Nov (1,402bp on 20 Nov), after its widest since 2020 mid-week; IG 97bp and Baa 156bp (27 Nov, TheStreet citing FRED). HY flat against Treasuries on 30 Nov; still no 30 Nov or 1 Dec HY print. SoftBank 5y CDS 501bp (25 Nov), highest since Oct 2022.",
     "AMBER: ~32bp below the ~400bp RED line, +45bp since 13 Nov and +108bp from the Aug low; the 27 Nov print narrowed with the equity rally. A close above ~400bp would make it RED; back to GREEN only well inside ~320bp.",
     "ICE BofA via FRED BAMLH0A0HYM2 (25-26 Nov on FRED; 27 Nov via Equibles FRED mirror and TheStreet Pro 1 Dec citing FRED); TheStreet Pro 1 Dec (CCC, IG, Baa, citing FRED); GuruFocus via Yahoo Finance 25 Nov (SoftBank CDS)", "27 Nov 2026", "FRED: BAMLH0A0HYM2", True),
    ("spread_chg", "CDX IG / iTraxx Crossover", "GREEN", "GREEN",
     "CDX IG 61bp; iTraxx Crossover 308bp (27 Oct), +21bp m/m. Pre-selloff.", "Watch Crossover fallen-angel risk.",
     "irates.today 27 Oct", "27 Oct 2026", "CDX IG CDSI GEN 5Y Corp", False),
    ("spread_chg", "Sovereign spreads", "AMBER", "AMBER",
     "French-German 10y 147bp on 12 Nov (OAT 4.76%, Bund 3.29%), from 142bp on 10 Nov; Oct range 127-175bp. EM mostly contained, but Argentina 939bp (6 Nov), +152bp in a week.",
     "Sovereign-yield shock is an IMF headline risk.",
     "ideal-investisseur.fr OAT-Bund tracker 12 Nov (aggregator); Rio Times 6 Nov", "12 Nov 2026", "-", False),
    # curve
    ("curve", "2s10s spread", "AMBER", "AMBER",
     "1 Dec: 10y back above 5% (~5.02-5.05% per Vista Partners and FinScans, up ~10bp; one source has 4.93%, likely stale), 2y not found, so 2s10s not computed for 1 Dec; ISM manufacturing 55.4 (forecast 55) and Oct JOLTS 7.74m (highest since May 2024) kept hike bets alive; 9 Dec hike priced at ~92-94% (rest 50bp) or fully priced (LSEG via Reuters). 30 Nov: 10y 4.93% (4.94% on 27 Nov), 2y 4.74% (+5bp), 30y 5.31% (Treasury par curve via The Company Chronicle), so 2s10s ~+19bp, flatter as the front end prices the hike. A 25bp hike on 9 Dec priced as a near certainty (CME FedWatch via piqmarkets, no number; Robinhood market 94%); 27 Nov: FedWatch 97.4%; Fed at 3.75-4.00%. 27 Nov: 10y 4.94% (+9bp), 2y 4.69%, 2s10s ~+25bp. 25 Nov: 10y 4.85% (-6bp) despite hot Oct PCE (headline 3.8% y/y, core 3.3% vs 3.2% expected); Q3 GDP revised to 4.3%; 2s10s ~+24bp (approximate). 23 Nov: ~+24bp (2y 4.72%, 10y 4.96%). 20 Nov: ~+29bp (2y 4.63%, 10y 4.92%) in a flight to safety. FOMC minutes (18 Nov): almost all participants saw further hikes as likely appropriate. Next: Nov payrolls 4 Dec (forecast 90k, unemployment 4.1%), FOMC 8-9 Dec, Nov CPI 10 Dec; BoJ 17-18 Dec, with Ueda signalling more hikes.",
     "A hiking Fed into an AI-credit and equity rout is the combination to watch; the curve is flat and positive, not inverted. AMBER. Yields are newsletter figures, not the Treasury's own table.",
     "Vista Partners 1 Dec; FinScans 1 Dec (citing FXStreet); AP via The Library 1 Dec (LSEG, payrolls survey); Motley Fool 1 Dec; The Company Chronicle 30 Nov (Treasury par curve, calendar); piqmarkets and Tradingpedia 30 Nov (FedWatch, Ueda); Capp Notes closing look 27 Nov (Treasury curve, CME FedWatch, Polymarket); Au79 Macro 28 Nov; Investopedia via Yahoo Finance 27 Nov; Vista Partners and StockAnalysis (citing BEA) 25 Nov; rallies.ai 23 Nov; Capp Notes 20 Nov; Fed FOMC minutes 18 Nov", "1 Dec 2026", "FRED: T10Y2Y", True),
    ("curve", "3m10y (NY Fed model)", "AMBER", "AMBER",
     "+67bp on 6 Nov (+69bp on 4 Nov, +74bp on 3 Nov), positive since the early-2026 inversion ended.", "Recessions tend to start after the re-steepening.",
     "FRED T10Y3M", "6 Nov 2026", "FRED: T10Y3M", False),
    # ai_trig
    ("ai_trig", "AI credit repricing (single-name CDS)", "RED", "",
     "30 Nov close: Oracle 5y CDS a record ~371bp (ad-hoc-news 1 Dec, single source), even as its shares rose ~3%; Oracle reports on 14 Dec. CoreWeave's unsecured 2032 notes below 75c (~16.7% yield, The Inference 30 Nov); no newer CoreWeave CDS print. 25 Nov: CoreWeave 5y CDS a record ~1,314bp after its largest one-day rise on record, implying >70% five-year default probability (Reuters via ROIC.ai; Bloomberg via Benzinga); Oct 2031 notes a record low ~74c (yield ~18%). Polymarket odds of a CoreWeave bankruptcy by end-2027 21%, from 12% in Oct. Oracle 5y CDS a record ~356-371bp (24/7 Wall St. 26 Nov; 456X 27 Nov; sources differ), from ~76bp a year earlier; Oracle shares traded below $100 intraday on 25 Nov for the first time since Dec 2023. Reuters also reports record CDS at Alphabet (no level). 27 Nov: equity relief (CoreWeave +3.7%, Oracle +3.1%), no newer CoreWeave CDS print found. Earlier: CoreWeave ~1,233bp (20 Nov), ~1,135bp (10 Nov); SoftBank 466bp (6 Nov); Nvidia 139bp (12 Nov). Goldman (second-hand, 16 Nov): AI-related junk spreads ~425bp vs ~265bp for non-AI peers. Since end-June: Broadcom CDS ~+155%, Nvidia +130%, Oracle +80% (Groundbreaker via Naked Capitalism).",
     "RED: the weakest names are priced as distressed, Oracle is now through the ~350bp line flagged to watch, and record CDS has reached a top-rated hyperscaler. Equity bounces have not reached credit: Oracle CDS set a new record on a day its shares rose. Back towards AMBER only if CoreWeave CDS prints well inside 1,000bp.",
     "ad-hoc-news.de 1 Dec (Oracle CDS); The Inference 30 Nov (CoreWeave bonds); Investing.com and ROIC.ai 25 Nov (citing Reuters, Tradeweb); Benzinga via Yahoo Finance 27 Nov (citing Bloomberg, Polymarket); 24/7 Wall St. 26 Nov (Oracle); 456X Research 29 Nov; Capp Notes 27 Nov; The Private Banker 20 Nov (citing Bloomberg, Deutsche Bank); Bloomberg Tax 12 Nov; Walk-Squawk 16 Nov (citing Goldman); Naked Capitalism 23 Nov", "30 Nov 2026", "BBG: ORCL / CRWV CDS 5Y", True),
    ("ai_trig", "Demand, earnings and policy signals", "AMBER", "",
     "1 Dec: a third day of AI gains (Nasdaq +1.31%; AMD ~+8%, Broadcom ~+5%, Nvidia ~+3%; Vertiv +7.5%, Corning +7.3%, Dell, Quanta and Arista +6-7%), led by power, cooling, optical and networking names; the President floated a possible US government stake in Nvidia (AP). 30 Nov: AI stocks rebounded again (Broadcom +3.8% to $324.30, Nvidia +1.4% to $152.55, Nasdaq +1.45%), though Nvidia ended November -25.5%; Anthropic's CEO said pretraining of its next model is delayed by at least six weeks (to January), the first stated pause in frontier compute use. 27 Nov: chips rebounded (SOX +4.7%; Micron +7.6%, Marvell +7.3%, AMD +4.6%, Broadcom +3.8%, Nvidia +0.8% to $150.49), led by memory, storage and optical names; S&P tech +2.8%. Nvidia is ~37% below its early-Oct record. 25 Nov: Nvidia -3.9% to $149.30; new Section 301 tariff proposals of up to 20% (semiconductors excluded). New US chip rule (BIS, issued 16 Nov, effective 19 Nov): overseas data centres need a licence to supply compute above a threshold to China-headquartered firms; lenders froze a $480m GPU loan for a Malaysian site (Bloomberg, via 24/7 Wall St.). 20 Nov: Broadcom -12% on a report that Google cut 2027 TPU orders ~20% (unconfirmed by Google); Nvidia -14%. Nvidia Q3 FY27 (17 Nov): revenue $115.8bn (+103% y/y), Q4 guide ~$130bn, no China data-centre revenue assumed. Microsoft is cutting neocloud vendors (13 Nov); Nebius cut 2026 revenue guidance by $200m. No hyperscaler has cut capex guidance.",
     "AMBER, at the edge of RED: the market trades each order report as a demand scare and chip policy abroad is tightening, but end demand (Nvidia's guide) holds and no hyperscaler has cut capex guidance. A hyperscaler capex guidance cut would be RED; watch whether the Anthropic pretraining delay is read as slower compute demand.",
     "AP via The Library, Motley Fool and Vista Partners 1 Dec; The Company Chronicle and Motley Fool 30 Nov; Chip Dispatch 30 Nov (Amodei essay); Capp Notes and Investopedia via Yahoo Finance 27 Nov; 24/7 Wall St. 26 Nov (chip rule); Vista Partners and Motley Fool 25 Nov; StockAnalysis and 24/7 Wall St. 20 Nov; Nvidia Q3 FY27 release 17 Nov; Motley Fool 13 Nov (citing Bloomberg); TechCrunch 12 Nov", "1 Dec 2026", "-", True),
    ("ai_trig", "Project and software-credit stress", "RED", "",
     "Oracle-tied Project Jupiter (New Mexico, ~$18bn construction loan): Oracle sent a force majeure notice to Stack Infrastructure (Blue Owl-owned) and says the project remains on schedule; HSBC sold a ~$300m slice at ~85c (Bloomberg, 17 Nov). Lenders are selling down: ING's ~$500m data-centre loan pool drew no acceptable bids by 19 Nov and moved to one-on-one sales; Societe Generale is seeking buyers for ~$300m of Oracle-related debt (Wisconsin, Texas), quoted above 90c (ROIC.ai 25 Nov, people familiar). Asia: after the new US chip rule, lenders froze a $480m GPU loan for a Malaysian site and delayed an upsized $6.6bn Bridge Data Centres loan; a ~$1bn UOB risk transfer stalled (24/7 Wall St. 26 Nov, citing Bloomberg). Earlier: Microsoft winding down an Oracle AI capacity deal and not expanding Nscale (6 Nov); Applied Digital seeking tenant guarantees and capping junk-rated neocloud tenants (14 Nov); ~$13.4bn of fixed-rate data-centre debt matures in 2027 and would reprice ~2.85pp higher (BNEF, approximate).",
     "RED (from AMBER): the watch triggers set earlier are met: force majeure on a flagship project, a construction loan sold in the mid-80s, a failed loan auction and new loans frozen after a policy change. Back to AMBER if loan sales clear near par and the frozen deals close.",
     "ROIC.ai 25 Nov (citing Bloomberg); 24/7 Wall St. 26 Nov (two articles, citing Bloomberg); The Star (Bloomberg) and Bisnow 17 Nov; Bloomberg via ZeroHedge 6 Nov; The Next Web 15 Nov (citing Bloomberg); BusinessDay 9 Nov citing BloombergNEF", "26 Nov 2026", "narrative: ai_obs", False),
    # crowded
    ("crowded", "Crowded positioning", "RED", "AMBER",
     "1 Dec: S&P 500 +0.81% to 7,404.20, Nasdaq +1.31% to 24,800.05, Dow +0.22% to 50,935.33, Russell 2000 +0.54% to 2,766.06 (AP); VIX 19.39 (-11.7%; 19.26 in another source), the first close below 20 since the selloff; Anthropic +4.05% to a record $110.76; WTI ~+5% to ~$86.6. 30 Nov: S&P 500 +0.65% to 7,344.73, Nasdaq +1.45% to 24,479.21, Dow +0.10% to 50,823.73, Russell 2000 +0.03%; VIX 21.96 (-7.8%). November: S&P -3.1%, Nasdaq -3.8% (worst November since 2008 for both per Motley Fool), Dow -1.8%; S&P 6.1% below its 6 Oct record. Anthropic +15.9% on MSCI inclusion day. 27 Nov (holiday session, 1pm close): S&P 500 +1.60% to 7,297.49; Nasdaq +2.31% to 24,129.50; Dow +1.18% to 50,774.94, a record; Russell 2000 +1.71% to 2,750.30; 406 of 500 S&P stocks up, all 11 sectors higher. Week: S&P +5.6% (best since Apr 2025), Nasdaq +6.7%, Dow +5.5% (best since Oct 2022), after the prior week's -8.6% S&P and -10% Nasdaq; S&P still -3.7% for November. VIX 23.81 (-16%). Gold +3.7% to ~$3,669, silver +9%; bitcoin ~$59-60k with record November spot-ETF outflows ($5.4bn). Sources cite short covering in thin holiday trade. 25 Nov: Nasdaq-100 ~-4% intraday before closing -0.6%. 23 Nov: S&P +4.7%, Nasdaq +6.5% and Nvidia +31.5% on Huang's reinstatement. 20 Nov: S&P -3.7% into correction, VIX 35.89 (intraday 40.0). Margin debt $1.45tn at end-Oct, -2.1% from the Sep record (FINRA). USD/JPY ~159.5.",
     "Still RED: two weeks of 6-9% index swings in opposite directions, driven by single headlines and short covering, and margin debt is still near a record. Swings shrank on 30 Nov and 1 Dec and the VIX closed just below 20 on 1 Dec, but one close does not make it settled, margin debt is near a record and payrolls (4 Dec) and the FOMC (9 Dec) are ahead. Kept RED, at the edge: would move to AMBER if the VIX holds below ~20 through the FOMC with small daily swings.",
     "AP via The Library 1 Dec; ad-hoc-news.de 1 Dec (VIX, citing Cboe); Vista Partners 1 Dec; TokenPost 1 Dec; The Company Chronicle and Motley Fool 30 Nov; Capp Notes closing look 27 Nov; Motley Fool 27 Nov; Investopedia via Yahoo Finance 27 Nov; CEO Economy 28 Nov; Vista Partners and Investing.com 25 Nov; FinanceFeeds 23 Nov; Capp Notes and The Closing Print 20 Nov; Coinotag 18 Nov (FINRA Oct)", "1 Dec 2026", "-", True),
    # corr
    ("corr", "Cross-asset correlation", "AMBER", "GREEN",
     "1 Dec: S&P +0.81% while the 10y rose ~10bp back above 5% (one source has it slightly lower), the normal negative stock-bond link; gold -0.8% to ~$3,636 as stocks rose. 30 Nov: S&P +0.65% with the 10y ~1bp lower at 4.93% (sources differ on the level), gold -0.5% and bitcoin -0.2%: no joint move. 27 Nov: S&P +1.6% while the 10y rose ~9bp to 4.94%, the normal negative stock-bond link; gold +3.7% and silver +9% rose with stocks, bitcoin slipped ~1%. 25 Nov: S&P -0.25% with the 10y -6bp to 4.85%. 23 Nov: S&P +4.7% with the 10y +5bp. 20 Nov: S&P -3.7% with the 10y -12bp, while gold, bitcoin and Asian equities all fell 4-6% together. Joint stock-bond falls last seen 10-13 Nov.",
     "AMBER: Treasuries hedge properly again and gold decoupled on 30 Nov and 1 Dec, but gold and other risk assets moved with stocks in both directions over the prior fortnight, and hike pricing (~92-100% for 9 Dec) keeps the stock-bond link fragile. Return to RED if joint stock-bond falls resume; GREEN after several weeks of a stable hedge.",
     "Motley Fool, FinScans and Vista Partners 1 Dec; The Company Chronicle and Motley Fool 30 Nov; Capp Notes 27 Nov; Investopedia via Yahoo Finance 27 Nov; Vista Partners 25 Nov; rallies.ai and FinanceFeeds 23 Nov; The Closing Print and Capp Notes 20 Nov; The Wall Street Republic 17 Nov", "1 Dec 2026", "model: stock_bond", True),
    # sifi
    ("sifi", "G-SIB systemic footprint", "AMBER", "AMBER",
     "FSB 2026 G-SIB list (25 Nov, end-2025 data): the same 29 banks as in 2025, no additions or removals; BNP Paribas moved up a capital bucket and MUFG down one; new buffers apply from 1 Jan 2028. Size and cross-border activity remain structurally high.",
     "No change in the roster; one large European bank more systemic. Next list Nov 2027.",
     "FSB 2026 G-SIB list via WiseVoter 25 Nov; FSB / BCBS", "25 Nov 2026", "manual_overlay: gsib_score_max", False),
    ("sifi", "Interbank counterparty stress", "GREEN", "GREEN",
     "No elevated interbank stress; funding orderly.", "Data lag; read via money-market spreads.", "Composite", "Nov 2026", "-", False),
    # ai_amp
    ("ai_amp", "Index concentration", "RED", "",
     "Top 10 ~39% of the S&P 500 (Nov), top 15 a record ~47% (Oct); Nvidia alone ~7-8%.",
     "Passive and benchmarked money is one AI trade; losses correlate.", "Chartrow Nov 2026; Crypto Briefing 20 Oct", "Nov 2026", "model: concentration", False),
    ("ai_amp", "Leverage on AI exposure", "AMBER", "",
     "Leveraged ETFs more than doubled in assets over the past year; margin debt $1.45tn at end-Oct, only -2.1% from the $1.48tn Sep record (FINRA via Coinotag, 18 Nov); retail sold a net $358m of single stocks on 5 Nov. 19 Nov: Defiance 2x daily Anthropic ETFs listed for its first trading day (press-release headline); day two the stock fell to within 5 cents of its IPO price (20 Nov), closing -9% on the day, so a 2x daily fund lost ~18% (approximate, from the share price).",
     "Forced selling would hit the same names first; leverage is being added to the newest AI name on day one.", "TheStreet Sep 2026; Pomegra 5 Nov; FINRA; GlobeNewswire headline 19 Nov (Defiance); 24/7 Wall St. 20 Nov", "20 Nov 2026", "-", False),
    # bank_cap
    ("bank_cap", "CET1 and stress test", "GREEN", "GREEN",
     "Fed FSR (13 Nov): bank CET1 ratios remain high; fair value of AFS and HTM securities ~$330bn below book in Q2, with further pressure since late Oct as yields rose. Q3 standardized CET1: JPMorgan 13.9% (14.2% Q2), Citi 12.8%, Bank of America 10.9% (11.2%), Wells Fargo 10.0% (10.3%). All 32 banks passed DFAST 2026 (trough 11.2% vs 4.5% min). IMF Oct stress test: core banks hold under an AI + bond + energy shock.",
     "Comfortable, but unrealised losses grow with the 10y above 5%. Refresh with the FDIC aggregate (late Nov).",
     "Fed Financial Stability Report 13 Nov 2026; bank Q3 2026 results; Fed DFAST 2026; IMF GFSR Oct 2026", "13 Nov 2026", "manual_overlay: cet1_aggregate", False),
    ("bank_cap", "Liquidity (LCR / NSFR)", "GREEN", "GREEN",
     "Fed FSR (13 Nov): most domestic banks hold high levels of liquid assets; uninsured deposits well below the 2022 peaks and fewer banks rely heavily on them; funding risks moderate.",
     "Deposit stability better than 2023.",
     "Fed Financial Stability Report 13 Nov 2026", "13 Nov 2026", "-", False),
    # mm_spreads
    ("mm_spreads", "Cross-currency basis (EUR, JPY)", "GREEN", "GREEN",
     "Basis not refreshed (no public print). 30 Nov: USD/JPY 159.49 at the New York close (159.56 prior), dollar index 104.39 (+0.34%), near a 20-month high; BoJ Governor Ueda said the bank will keep raising rates (meeting 17-18 Dec); traders see 160 as a possible intervention trigger. 20 Nov: the yen firmed ~0.7% on safe-haven demand (no level reported); dollar index 103.84, just off Thursday's 19-month high. USD/JPY 159.31 on 18 Nov (159.94 on 12 Nov), close to 160 where Japan's Mimura warned moves are 'excessively rapid'; 163.9 high of 29 Jul; dollar index 103.80 on 18 Nov, a year-to-date high intraday.",
     "Basis widening + yen squeeze = stress trigger. A sharp yen rebound (e.g. after intervention) is the squeeze to watch.",
     "BBG (carried); Zhitong via Longbridge 30 Nov; piqmarkets and Tradingpedia 30 Nov; Reuters via NST 12 Nov; US Market Report (note.com) 19 Nov; Capp Notes 20 Nov (citing Barchart)", "30 Nov 2026", "BBG: .JYCCBS3M G Index", False),
    # repo
    # cb_fac
    # mkt_liq
    ("mkt_liq", "Treasury market depth", "AMBER", "GREEN",
     "Fed FSR (13 Nov, data to 28 Oct): Treasury price impact edged up; the 10y is close to its median since 2014, the 2y notably above it; equity market liquidity at the lower end of its range since 2019. Demand softer since: 10y auction (10 Nov) tailed 1.0bp, the most since Feb, foreign share 61.2% from 80.3% (lowest since Oct 2023); 30y (12 Nov) tailed 0.4bp, second tail in a row. 10y 5.10% on 17 Nov, easing on safe-haven demand. No reported dysfunction.",
     "AMBER on weak foreign demand at auctions and thinner front-end depth. Watch auction tails, dealer take-up and 10y above 5%.",
     "Fed Financial Stability Report 13 Nov 2026; TheStreet Pro 10 and 12 Nov (citing Treasury); The Wall Street Republic 17 Nov", "17 Nov 2026", "model: ust_liq", False),
    # ai_abs
    ("ai_abs", "Bank and insurer exposure", "AMBER", "",
     "Fed FSR (13 Nov): the largest US bank holding companies have close to $1tn of exposure to large tech firms, data-centre developers, advanced-computing SPEs, private-credit vehicles and utilities. The ECB puts data centres at ~1.2% of bank corporate exposures. Banks are selling down: ING (~$500m pool, no acceptable bids), HSBC (~$300m Jupiter slice at ~85c), Societe Generale (~$300m Oracle-related, >90c); MUFG Americas' CFO says lenders are more selective (24 Nov). Risk transfers: HSBC SRT on >$1bn; Barclays seeking insurance on >$10bn; Deutsche ~$2bn; a ~$1bn UOB SRT stalled after the new US chip rule. Some insurers near capacity. JPMorgan: $29bn of data-centre loans at end-Q3.",
     "Direct AI lending is small against capital (~0.8% of US bank assets per the Chicago Fed; ~1.2% of bank corporate exposure per the ECB), but the Fed's broader count is close to $1tn, much of it indirect via private credit and SPEs, and banks can only sell down at a discount. AMBER.",
     "Fed FSR 13 Nov 2026 (Box 2.2); ROIC.ai 25 Nov (citing Bloomberg, ECB); 24/7 Wall St. 26 Nov (UOB, citing Bloomberg); Bloomberg via Briefs 6 Nov; Insurance Journal 30 Oct", "26 Nov 2026", "-", False),
    ("ai_abs", "Credit supply to the AI build-out", "RED", "",
     "Shut to unsecured, open to secured. CoreWeave: 2031 notes at record lows (~74c, ~18% yield, 25 Nov) and CDS a record ~1,314bp; Morgan Stanley and MUFG began marketing a $4.3bn six-year amortising loan on 30 Nov (cut from the $4.5bn flagged a week earlier; orders due 3 Dec, not yet priced), secured on Nvidia GPUs in Dalton, Georgia and a Meta take-or-pay contract: SOFR+325bp at 98.5-99 (~7-7.5% yield), 90% loan-to-cost, DSCR 1.15-1.20x; lenders expect an investment-grade rating vs CoreWeave's B+/Ba3/BB- (TheStreet 30 Nov); its existing delayed-draw term loans trade near face; debt $47.5bn with ~$11bn due next year; management will not issue unsecured at current yields. Banks sell down only at a discount: ING's ~$500m auction drew no acceptable bids (19 Nov); HSBC sold a Jupiter slice at ~85c; SocGen offering ~$300m of Oracle-related debt above 90c. In Asia, lenders froze or delayed GPU and data-centre loans after the new US chip rule. Oracle says its OpenAI data-centre contract is fully funded (21 Nov) and it is 'one and done' after its $20bn stock and notes deal. Nvidia will be far more selective on AI financing; Apollo warns many neoclouds could lose access to capital without Nvidia support. Goldman (second-hand, 16 Nov): HY issuance for new AI infrastructure quiet for about a month.",
     "RED on the stated rule: banks cannot sell data-centre loans near par and the unsecured high-yield window is shut. Secured deals backed by top-tier contracts still launch (CoreWeave 30 Nov; not yet priced), so this is rationing, not a full stop; a clean pricing after the 3 Dec order deadline would be a first step back. CoreWeave shares rose ~9% on the launch (30 Nov). Back to AMBER if loan sales clear near par or new unsecured AI deals price.",
     "The Inference 30 Nov and Wisevoter 1 Dec (orders deadline, size, 2032 bonds); Trefis 1 Dec; TheStreet 30 Nov (CoreWeave loan terms); Benzinga via Yahoo Finance 27 Nov (citing Bloomberg); Investing.com and ROIC.ai 25 Nov (citing Reuters, Bloomberg); 24/7 Wall St. 26 Nov; Infraday 21 Nov (Oracle); Newsquawk 10 Nov; Constellation Research and CNBC 17 Nov; Walk-Squawk 16 Nov (citing Goldman)", "1 Dec 2026", "-", True),
]

SOURCES = ("FRED / St. Louis Fed; Federal Reserve (Z.1 Sep 2026, H.4.1, FOMC 28 Oct 2026); NY Fed; IMF GFSR & WEO (Oct 2026); "
           "FINRA via Advisor Perspectives; ICE BofA OAS; Cboe; Freddie Mac; S&P Cotality Case-Shiller; Shiller CAPE; "
           "SSGA / UBS EM notes; OFR; company Q3 2026 results; press coverage (CNBC, Bloomberg, Insurance Journal, investingLive). "
           "Signals apply judgement to illustrative thresholds and are not an official risk view.")

RANK = {"GREEN": 0, "AMBER": 1, "RED": 2}
# One scale for every row: 0-100, higher = riskier. Colour bands match the index levels.
BANDS = (40, 65)                                   # GREEN < 40 <= AMBER < 65 <= RED
JUDGEMENT_SCORE = {"GREEN": 25, "AMBER": 52, "RED": 80}   # analyst traffic light -> score (mid-band)
WEIGHTS = {"screened": 1.0, "context": 0.5, "judgement": 0.5}


def colour(score):
    if score is None:
        return ""
    score = round(score)                            # colour the number people see
    return "RED" if score >= BANDS[1] else "AMBER" if score >= BANDS[0] else "GREEN"


def _check():
    keys = {t[0] for t in THEMES}
    assert all(r[0] in keys for r in DETAIL), "detail row points to unknown theme"
    assert all(t[4] or any(d[0] == t[0] for d in DETAIL) for t in THEMES), "theme with no series"


_check()
