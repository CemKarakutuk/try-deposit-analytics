# TRY Deposit Returns & Dollarization Analytics

*TL Mevduat Getirileri ve Dolarizasyon Analizi*

**Live site: [cemkarakutuk.github.io/try-deposit-analytics](https://cemkarakutuk.github.io/try-deposit-analytics/)** · Türkçe ve İngilizce · *Site is bilingual (TR/EN); use the language button in the top-right corner.*

An interactive, open-data study of how much return was paid on Turkish lira deposits — measured in foreign currency terms — to shift resident savers out of FX and FX-protected (KKM) deposits and to attract foreign carry trade inflows.

The measure is the **net return, in the original currency, of foreign exchange converted into TL deposits**, after withholding tax and exchange rate movement. Weekly, from January 2002 to the present (1,300 observations as of the latest update).

![Preview](assets/og-preview.png)

## What the site does

The main chart plots, for every start week since 2002, the 12-month net deposit carry return realised over the following year. Each point answers a single question: if an investor had converted foreign currency into TL deposits that week, what would they have had twelve months later, back in the same currency?

Everything below the chart is configurable:

| Setting | Options |
| --- | --- |
| Base currency | USD, EUR, GBP, gold (TL/gram) |
| TL rate series | Total (all maturities), up to 1 / 3 / 6 months, up to 1 year, 1 year and longer |
| Term (rollover) | 1, 3, 6 months, 1 year, longer — shown only for the total series |
| Withholding tax | Rates in force at the time, a fixed rate, or gross (no tax) |
| Inflation measure | CPI (TÜFE) or domestic PPI (Yİ-ÜFE) |
| Display | FX spread, TL nominal return, real TL return, policy rate, event markers, and four deposit dollarization indicators on a secondary % axis (off by default) |

Clicking a week — or zooming into a range — opens a period analysis with cumulative and annualised returns, the closing value, the FX move, total withholding tax paid, and a deposit-by-deposit breakdown of interest, tax and balance. Chart data and the combined dataset can be downloaded as CSV.

## Method

Interest accrues on each deposit as `balance × annual rate × days / 365` and is rolled over at the rate prevailing in the week the deposit is renewed. The withholding tax rate in force on the date the deposit is opened or renewed is deducted from gross interest, using the bracket that matches the selected term. With the FX spread enabled, entry uses the CBRT foreign exchange **buying** rate and exit uses the **selling** rate.

The default view applies the total TL savings deposit rate (`TP.TRYTAS.MT06`) annually: a single 52-week deposit opened at the start week's rate, with interest accruing once at maturity.

Real returns are `(1 + nominal TL return) ÷ (1 + period inflation) − 1`. Periods shorter than 52 weeks are annualised as `(1 + r)^(52/h) − 1`; the main chart shows only periods of at least 13 weeks (5 weeks for the 1-month term), because exchange rate volatility inflates annualised figures over very short windows.

Full methodology, assumptions and limitations are documented on the site.

### Why deposit rates rather than TLREF

TLREF, commonly used in institutional carry trade models, has no history before 2018/2019. To extend the series back to the early 2000s and compare different macroeconomic regimes, this study uses the CBRT's weighted-average TL savings deposit rates (`TP.TRYTAS.MT` series) instead. These capture both the actual opportunity cost faced by residents deciding whether to switch out of FX and KKM deposits, and the cash carry dynamics realised through deposit liabilities in the financial account of the balance of payments.

### Deposit dollarization indicators

Computed weekly from the CBRT Weekly Money and Banking Statistics (deposits of residents, Friday stock, thousand TL); the letters are the columns of `data/raw/weekly.xlsx`:

| Indicator | Formula |
| --- | --- |
| Deposit Dollarization / Mevduat Dolarizasyonu | `P / N × 100` |
| Deposit Dollarization (Incl. KKM) / Mevduat Dolarizasyonu (KKM Dahil) | `(P + Q) / N × 100` |
| Individual Deposit Dollarization / Gerçek Kişi Mevduat Dolarizasyonu | `T / (R + T) × 100` |
| Corporate Deposit Dollarization / Tüzel Kişi Mevduat Dolarizasyonu | `U / (S + U) × 100` |

N total (`TP.HPBITABLO2.2`), P FX (`.6`), Q KKM, R / S TL households / corporates (`.4` / `.5`), T / U FX households / corporates (`.7` / `.8`). Precious metals are already inside FX deposits and KKM is already inside total (TL) deposits, so neither is counted twice. The KKM-inclusive series (dashed) starts in December 2021; after KKM's last observation (14 August 2026) KKM counts as zero, so the series equals plain dollarization. Household and corporate breakdowns start in June 2024. Missing observations are gaps; if EVDS has not yet published the latest one or two weeks, the previous week's value is shown and flagged in the tooltip (`dollarization.carried` in `dataset.json`).

## Context: deposit dollarisation

The chart below shows why the question matters. Foreign currency deposits held between 40% and 55% of total deposits for most of the 2010s, peaked above 70% in mid-2022 once FX-protected deposits (KKM) are counted, and have since fallen back to around 39%. The period in which carry returns turned sharply negative — 2021 through mid-2023 — is the same period in which dollarisation accelerated.

![Deposit dollarisation: FX and KKM share of total deposits](assets/dolarizasyon.png)

*FX deposits are converted at their TL equivalent; KKM data begin in February 2022. Banking sector total (groups 2+5+8). Source: BDDK. Last observation: 11 September 2026.*

## Data sources

| Series | Source | Frequency |
| --- | --- | --- |
| TL savings deposit rates, `TP.TRYTAS.MT01`–`MT06` (flow) | CBRT EVDS | Weekly |
| USD / EUR / GBP buying and selling rates | CBRT EVDS | Weekly |
| CPI (`TP.GENENDEKS.T1`), domestic PPI (`TP.TUFE1YI.T1`) | TurkStat, via CBRT EVDS | Monthly |
| Policy rate (`TP.BISPOLFAIZ.TUR`) | BIS, via CBRT EVDS | Monthly |
| Resident deposits, `TP.HPBITABLO2.2`–`.8` (total, TL, FX; households, corporates) | CBRT EVDS | Weekly |
| KKM stock (column Q) | Entered manually; scheme ended, new weeks are 0 | Weekly, Dec 2021 – Aug 2026 |
| Gold, XAU/TRY per gram (close) | ICE, via TradingView | Weekly |
| Withholding tax rates | Council of Ministers and Presidential decisions, Official Gazette | 12 regimes since 2002 |

## Repository layout

```
index.html                       Site
assets/css/styles.css            Styling
assets/js/app.js                 Calculation engine, charts, bilingual UI
assets/og-preview.png            Social preview image
data/dataset.json                Processed dataset the site reads
data/dataset.csv                 Same data as CSV
data/events.json                 Event markers on the chart
data/raw/                        Source files (see below)
data/baseline/                   Locked historical observations (integrity baseline)
scripts/update_data.py           Builds dataset.json and dataset.csv from data/raw/
scripts/evds_update.py           Appends new EVDS observations to weekly.xlsx / monthly.xlsx
scripts/check_baseline.py        Verifies that locked historical observations are unchanged
scripts/xlsx_sheet.py            Minimal xlsx reader/appender (keeps the files' formatting)
.github/workflows/               Weekly and monthly EVDS updates; rebuild on manual uploads
```

## Updating the data

| File | Contents | Updated by |
| --- | --- | --- |
| `weekly.xlsx` | EVDS: `TP.TRYTAS.MT01`–`MT06` (B–G), USD/EUR/GBP buying and selling (H–M), resident deposits `TP.HPBITABLO2.2/.3/.6` (N–P), KKM (Q), `TP.HPBITABLO2.4/.5/.7/.8` (R–U) | `evds-haftalik.yml`, every Saturday 09:00 TRT |
| `monthly.xlsx` | EVDS: CPI, domestic PPI, policy rate (codes are read from the file) | `evds-aylik.yml`, on the 5th and 20th of each month |
| `gold.csv` | TradingView XAU/TRY weekly bars (the `close` column is used) | You, by upload |
| `stopaj.xlsx` | Withholding tax schedule; add a row when a new regime takes effect | You, by upload |

**Append-only.** The EVDS workflows only add rows for finished weeks/months and fill cells that were empty because EVDS had not yet published them (rates and deposits arrive with a lag; the policy rate too). Existing values are never overwritten, resampled or interpolated, and missing historical cells stay missing. New weekly rows get `0` in the KKM column. Only the worksheet XML is edited, so styles, column widths and the EVDS notes block below the data are preserved. Each run re-reads a few overlapping periods from EVDS and compares them with the stored history; a systematic mismatch (wrong code, unit, aggregation or date label) stops the run before anything is written. Archived history is not downloaded again.

**Historical baseline.** `data/baseline/weekly.json` (locked through 20-11-2026) and `monthly.json` (through 2026-10) record every locked cell, blanks included. `scripts/check_baseline.py` runs before and after every update and on every upload to `data/raw/`; if a locked observation, the column order or the date sequence has changed, the workflow stops and nothing is committed. To lock a later date deliberately (for example after you knowingly upload a revised EVDS export), run locally:

```bash
python scripts/check_baseline.py weekly --lock-through 27-11-2026
```

The workflows read the API key from the `EVDS_API_KEY` repository secret. Both EVDS workflows can be started from the Actions tab, with a *dry run* option that shows what would change without writing. Uploading `gold.csv` or `stopaj.xlsx` triggers `veri-guncelle.yml`, which checks the baseline and rebuilds the dataset.

To run locally:

```bash
pip install pandas openpyxl
python scripts/check_baseline.py
EVDS_API_KEY=... python scripts/evds_update.py weekly --dry-run
python scripts/update_data.py
```

## Notes and limitations

Deposit rate series are flow-based weighted averages across banks, so the rate an individual investor obtains may differ. Transaction taxes on foreign currency purchases and bank fees are not modelled, and bank spreads are typically wider than the CBRT spread used here. EVDS weekly exchange rates are downloaded as weekly averages, so entry and exit rates can deviate from actual transaction rates, most visibly in weeks of currency shocks. The policy rate series is monthly and end-of-month, so each week shows the rate in force at the start of its month; it is displayed for context only and does not enter any calculation.

## License

MIT — see [LICENSE](LICENSE). The underlying data belongs to its respective publishers.

## Contact

Cem Karakutuk · [cemkarakutuk@hotmail.com](mailto:cemkarakutuk@hotmail.com)

This project is for academic purposes and does not constitute investment advice.
