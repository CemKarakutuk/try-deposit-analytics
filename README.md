# TRY Deposit Returns & Dollarization Analytics

*TL Mevduat Getirileri ve Dolarizasyon Analizi*

**Live site: [cemkarakutuk.github.io/try-deposit-analytics](https://cemkarakutuk.github.io/try-deposit-analytics/)** · Türkçe ve İngilizce · *Site is bilingual (TR/EN); use the language button in the top-right corner.*

An open-data model of the return on Turkish lira deposits, measured in foreign currency. It aims to capture two things: the actual opportunity cost residents face when deciding whether to move from FX deposits and KKM into Turkish lira, and the cash carry dynamics that run through deposit liabilities in the financial account of the balance of payments (non-resident deposit inflows).

The measure is the **net return on foreign currency placed in TL deposits**, after withholding tax and exchange rate movements, in that same currency. It is not a carry trade position funded by borrowing; for that, see [Global Unhedged TRY Carry Trade](https://cemkarakutuk.github.io/try-unhedged-carry/). It is the return savers earn by putting their own foreign currency (or gold) into TL deposits: deposit carry. Weekly, from January 2002.

![Preview](assets/og-preview.png)

## What the site does

The main chart shows, for every start week since July 1996, the 12-month net deposit carry return: foreign currency converted into TL deposits that week and converted back twelve months later. The solid line shows completed 12-month periods. The dashed line shows the annualised (compound) return for periods that have not yet reached 52 weeks and have run for 13–51 weeks (5–51 weeks for the 1-month term).

The settings above the chart:

| Setting | Options |
| --- | --- |
| Base currency | USD, EUR, GBP, gold (TL/gram) |
| TL rate series | Total (all maturities), up to 1 / 3 / 6 months, up to 1 year, 1 year and longer |
| Term (rollover) | 1, 3, 6 months, 1 year, longer; shown only for the total series (other series use their own maturity) |
| Withholding tax | Rates in force at the time, a fixed rate, or gross (no tax) |
| Inflation measure | CPI (TÜFE) or domestic PPI (Yİ-ÜFE) |
| Display | FX spread, TL nominal return, real TL return, policy rate, event markers, and four deposit dollarization indicators on a secondary % axis (off by default) |

Clicking a week opens the period analysis from that date to today; zooming in opens it for the visible range. It shows cumulative and annualised returns, the closing value, the FX move, total withholding tax paid, and a deposit-by-deposit breakdown of interest, tax and balance. Chart data and the combined dataset can be downloaded as CSV.

## Method

Interest accrues on each deposit as `balance × annual rate × days / 365` and is rolled over at the rate prevailing in the week the deposit is renewed. The withholding tax rate in force on the date the deposit is opened or renewed is deducted from gross interest, using the bracket that matches the selected term. With the FX spread enabled, entry uses the CBRT foreign exchange **buying** rate and exit uses the **selling** rate.

The default view applies the total TL savings deposit rate (`TP.TRYTAS.MT06`) annually: a single 52-week deposit opened at the start week's rate, with interest accruing once at maturity.

Real returns are `(1 + nominal TL return) ÷ (1 + period inflation) − 1`, using the index values of the months in which the start and end weeks fall (CPI or domestic PPI).

Periods shorter than 52 weeks are annualised as `(1 + r)^(52/h) − 1` (h: weeks). Over short periods exchange rate volatility inflates the annualised figure, so the main chart shows only periods of at least 13 weeks (5 weeks for the 1-month term). The dashed line is always annualised this way; there is no cumulative mode on the main chart.

The model assumes no interest on the foreign currency or gold side. The comparison is with what savers hold instead (FX deposits and gold), not with a funding rate.

Full methodology, assumptions and limitations are documented on the site.

### Why deposit rates rather than TLREF

TLREF, widely used in studies of institutional derivative models, has no history before 2018/2019. To extend the series without gaps back to the early 2000s and compare different macroeconomic regimes, this study uses the CBRT's weighted average TL savings deposit rates (`TP.TRYTAS.MT` series).

### Deposit dollarization indicators

Computed weekly from the CBRT Weekly Money and Banking Statistics (deposits of residents, Friday stock, thousand TL); the letters are the columns of `data/raw/weekly.xlsx`:

| Indicator | Formula |
| --- | --- |
| Deposit Dollarization / Mevduat Dolarizasyonu | `P / N × 100` |
| Deposit Dollarization (Incl. KKM) / Mevduat Dolarizasyonu (KKM Dahil) | `(P + Q) / N × 100` |
| Individual Deposit Dollarization / Gerçek Kişi Mevduat Dolarizasyonu | `T / (R + T) × 100` |
| Corporate Deposit Dollarization / Tüzel Kişi Mevduat Dolarizasyonu | `U / (S + U) × 100` |

N total (`TP.HPBITABLO2.2`), P FX (`.6`), Q KKM, R / S TL households / corporates (`.4` / `.5`), T / U FX households / corporates (`.7` / `.8`). Precious metals are already inside FX deposits and KKM is already inside total (TL) deposits, so neither is counted twice. The KKM-inclusive series (dashed) starts in December 2021; after KKM's last observation (14 August 2026) KKM counts as zero, so the series equals plain dollarization. Household and corporate breakdowns start in March 2003; until the end of 2012 they cover deposit banks only and exclude gold accounts. Missing observations are gaps; if EVDS has not yet published the latest one or two weeks, the previous week's value is shown and flagged in the tooltip (`dollarization.carried` in `dataset.json`).

## Context: deposit dollarization

On the site's own EVDS series, FX deposits were about 30–40% of residents' total deposits in the early 2010s and around 50% by 2019–2020, peaking at 66.4% in December 2021. Counting KKM as FX, the share peaked at 72.3% in June 2022. It has since fallen back to about 37%. Start weeks from 2020 to mid-2023 mostly produced negative deposit carry returns, the same years in which dollarization rose.

## Data sources

| Series | Source | Frequency |
| --- | --- | --- |
| TL savings deposit rates, `TP.TRYTAS.MT01`–`MT06` (flow) | CBRT EVDS | Weekly |
| USD / EUR / GBP buying and selling rates | CBRT EVDS | Weekly |
| CPI (`TP.GENENDEKS.T1`), domestic PPI (`TP.TUFE1YI.T1`) | TurkStat, via CBRT EVDS | Monthly |
| Policy rate (`TP.BISPOLFAIZ.TUR`) | BIS, via CBRT EVDS | Monthly |
| Resident deposits, `TP.HPBITABLO2.2`–`.8` (total, TL, FX; households, corporates) | CBRT EVDS | Weekly |
| KKM stock (column Q) | Entered manually; scheme ended, new weeks are 0 | Weekly, Dec 2021 – Aug 2026 |
| Gold, TL per gram (close) | ICE, entered by hand | Weekly |
| Withholding tax rates | Council of Ministers and Presidential decisions, Official Gazette | 18 regimes since 1995 |

Rows before 2002 come from the EVDS archive:

| Columns | Archive series |
| --- | --- |
| `MT01`–`MT04` | `TP.FA.F04`–`F07`, weighted average deposit rates for 1, 3, 6 and 12 months. Published monthly; spread over weeks linearly between month ends. The February 2001 value is used only for the crisis week, the March value for all of March |
| `MT05` | Not published, blank |
| `MT06` | Maturity rates weighted by deposit stock divided by term (`TP.KM.G16`, `G23`, `G30`, `G37`). In 2002–2005 the same calculation stays within 0.4 points of the published total |
| EUR before 1999 | German mark × 1.95583 |
| Total, TL and FX deposits | `TP.KM.I002`, `TP.KM.I049`, deposit banks, weekly |
| Households and corporates, March 2003 – June 2024 | `TP.KM.I*` (deposit banks) until 2012, then `TP.MEVDUAT.I*` (banking sector) |
| CPI before 2003, domestic PPI before 2002 | 1987- and 1994-based indices linked to 2003=100 |
| Withholding tax before 2002 | CBRT thesis (Artukoğlu, 2005) and tax circulars, surcharge included. From 18 August 2001 to the end of 2005 deposits of 3–6 months had their own rate, in the last column of `stopaj.xlsx` |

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
| `gold.csv` | Gram gold in TL, weekly closes, two columns: `time` (Monday of the week) and `close` | You, by upload |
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

Deposit rate series are flow-based weighted averages across banks, so the rate an individual investor obtains may differ. Taxes on buying foreign currency and bank fees are not included, and bank spreads are usually wider than the CBRT spread used here. Because EVDS weekly exchange rates are downloaded as weekly averages, entry and exit rates can differ from the rates actually traded, especially in weeks with currency shocks. The policy rate series is monthly and end-of-month, so each week shows the rate in force at the start of its month; it is displayed for context only and does not enter any calculation.

## Related tools

- **[TradingView indicator](https://www.tradingview.com/script/lSSCF2wR-TRY-Deposit-Carry-Trade-vs-Asset-USD-W/)**: compares this model's US dollar deposit carry return with any asset you open on TradingView (global indices, any stock on the platform, gold, cryptocurrencies and more). On the weekly chart, for each start week it sets the asset's 12-month US dollar return beside the return on dollars put into TL deposits that week.
- **[Global Unhedged TRY Carry Trade](https://cemkarakutuk.github.io/try-unhedged-carry/)**: the classic carry trade funded by borrowing in foreign currency, without hedging the exchange rate risk, calculated daily with TLREF and the funding currency's overnight reference rate. The [EM comparison](https://cemkarakutuk.github.io/try-unhedged-carry/em.html) page compares TRY carry with seven emerging-market currencies.

## License

MIT — see [LICENSE](LICENSE). The underlying data belongs to its respective publishers.

## Contact

Cem Karakutuk · [cemkarakutuk@hotmail.com](mailto:cemkarakutuk@hotmail.com)

This project is for academic purposes and does not constitute investment advice.
