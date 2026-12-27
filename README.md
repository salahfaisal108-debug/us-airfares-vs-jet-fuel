# Who pays for jet fuel? US air fares against the price of jet fuel, 2019 to 2026

## The question

Fuel is the one input an airline cannot renegotiate, redesign or substitute. When it doubles,
somebody has to absorb it: the passenger through higher fares, or the airline through a thinner
margin. The same question turns up in any business with a volatile input cost, which is why I
wanted a case where the input price is published monthly and the customer price is published
monthly too.

So: **when jet fuel moves, how much of it reaches the ticket price, and how long does it take
to get there?**

## The data

Three monthly series from the US Bureau of Labor Statistics, pulled from the BLS public API
(v2 endpoint, no key needed) on **27 December 2026**. The raw API responses are saved in
`data/raw/` exactly as returned.

| Series ID | What it measures | Seasonal adjustment |
|---|---|---|
| WPU0561 | PPI, jet fuel | Not adjusted |
| CUSR0000SETG01 | CPI, airline fares | Seasonally adjusted |
| CUUR0000SA0 | CPI, all items | Not adjusted |

Coverage: January 2019 to November 2026. One series is a producer price (what the airline pays
for fuel) and one is a consumer price (what the passenger pays), so the two are on different
index bases; everything below is expressed as change from each series' own 2019 average.

## What I did

1. Indexed each series to its 2019 average, so the two can be compared as percentage change.
2. Smoothed with a trailing 12-month mean. Air fares have a strong seasonal shape and jet fuel
   is not seasonally adjusted, so the raw monthly lines cross and re-cross for reasons that have
   nothing to do with pricing.
3. Measured year-on-year change, where seasonality cancels out, and computed the correlation
   between fuel inflation and fare inflation at lags of 0 to 12 months.
4. Estimated a distributed-lag regression: fare inflation on fuel inflation for the current
   month and the previous six. The sum of those coefficients is the share of a fuel move that
   shows up in fares within about half a year.

Everything is in `build.py`, plain Python with pandas, numpy and matplotlib.

## What I found

**1. Fuel rose 59%. Fares rose 24%. General prices rose 31%.**

| | Change since the 2019 average, to November 2026 |
|---|---|
| Jet fuel (PPI) | **+59%** |
| All items (CPI) | +31% |
| Air fares (CPI) | +24% |

Jet fuel peaked in June 2022 at 107% above its 2019 average. Air fares did not peak until
October 2026, at 24% above 2019, which is barely above their June 2022 peak of 22%. Four years
after the fuel shock, the ticket price has only just caught up with where it briefly was.

![The three indices since 2019](chart_1_index.png)

**2. Fares follow fuel, with a lag of one to two months.** The correlation between year-on-year
fuel inflation and year-on-year fare inflation peaks at 0.57, two months out (0.57 at one month
too, then falling away). The relationship is real but loose: fuel explains about a third of the
movement in fares, not most of it.

![Correlation by lag](chart_3_lag.png)

**3. Passthrough is partial: roughly a quarter.** Summing the regression coefficients over the
current month and the previous six gives 0.24 (R² = 0.35, 75 monthly observations). Read
plainly: a 10% rise in jet fuel is associated with about a 2.4% rise in fares within six months.
The other three quarters went somewhere else, into margin, hedging, load factors or the fare
structure.

![Year-on-year change in both series](chart_2_yoy.png)

**4. A unit of fuel buys a quarter less fare revenue than it did in 2019.** Dividing the fare
index by the fuel index gives the coverage ratio. It peaked at 128 in December 2020, when fuel
had collapsed and fares had not, fell to 61 by August 2022 as fuel spiked, and has recovered to
76. The recovery since 2023 is real, and it is still well short of where it started.

![Fare revenue per unit of fuel cost](chart_4_coverage.png)

**What this means if you price anything with a volatile input.** Two things I would take into a
pricing review. First, a lag of one to two months is short enough that the pass-through decision
is a monthly decision, not an annual one, and a business that reviews price once a year is
guaranteeing itself a margin swing. Second, a quarter passthrough is a choice as much as a
constraint: it says the operator would rather hold the fare and lose margin than lose the
booking, which only works while demand holds up.

## The honest limitation

The PPI for jet fuel is the price before hedging, before contract discounts and before the
airline's own purchasing, so it is not what any particular airline actually paid. The CPI for
air fares is quality-adjusted and includes the fare component only, not baggage or seat fees,
and airlines moved a lot of revenue into those fees over this period. And correlation is not
causation: demand shocks move both series, and 2020 to 2022 was a period of unusual demand
swings as well as unusual fuel prices. What this shows is how closely the two moved and how much
of a fuel move reached the ticket within six months, not a causal estimate of airline pricing.

## Files

| File | What it is |
|---|---|
| `build.py` | Rebuilds every number and chart from the raw API responses |
| `data/raw/bls_*.json` | The three BLS API responses, unedited |
| `us_airfares_vs_jet_fuel_2019_2026.csv` | Monthly long format: value, index (2019 = 100), 12-month trailing index |
| `yoy_change.csv` | Year-on-year change of each index, by month |
| `chart_1_index.png` | The three indices since 2019 |
| `chart_2_yoy.png` | Year-on-year change, fuel and fares |
| `chart_3_lag.png` | Correlation between fuel and fares at each lag |
| `chart_4_coverage.png` | The fare index divided by the jet fuel index |

To rebuild: `pip install pandas numpy matplotlib`, then `python build.py`. It reads only the
files in `data/raw/`, makes no network calls, and runs in about a second.

## Data source

US Bureau of Labor Statistics, series WPU0561, CUSR0000SETG01 and CUUR0000SA0, retrieved
27 December 2026 from the BLS public API:
`https://api.bls.gov/publicAPI/v2/timeseries/data/<series id>?startyear=2019&endyear=2026`

Public data. Nothing personal or private in this repository.
