# Moneycontrol API endpoints (stock page)

Extracted 17-Dec-2026 from https://www.moneycontrol.com/india/stockpricequote/computers-software/tataconsultancyservices/TCS
(page HTML + 17 Moneycontrol scripts: stockdetails.js, pricechartPro.js, technicalsPro.js, stock_forecast.js, overviewGraph.js, ...).

- `{scId}` is Moneycontrol's own stock id, NOT always the NSE symbol (TCS = `TCS`, Tata Motors PV = `TEL`). Get it from the
  search API below, or from `var scid = "..."` in the stock page HTML.
- `ex` = `N` (NSE) or `B` (BSE). Calls work with a browser User-Agent and `Referer: https://www.moneycontrol.com/`; no cookie warm-up needed.
- ✅ = called with scId=TCS on 17-Dec-2026 and returned data. Pro-only fields come back with `displayLock`.

## Live price / quote (JSON)

| Endpoint | What it returns |
|---|---|
| `https://priceapi.moneycontrol.com/pricefeed/nse/equitycash/{scId}` ✅ | NSE live quote: LTP, OHLC, bid/ask, volume, delivery, 52W, returns, P/E, sector |
| `https://priceapi.moneycontrol.com/pricefeed/bse/equitycash/{scId}` ✅ | Same for BSE |
| `https://www.moneycontrol.com/mccode/common/get_pre_pricechart_json.php?classic=true&scid={scId}&nseid={nse}&bseid={bse}&bprevclose={x}&nprevclose={y}` | Pre-market price chart data |
| `https://api.moneycontrol.com/mcapi/v1/stock/get-stock-price` | Stock price (used by the Pro price panel) |
| `https://api.moneycontrol.com/mcapi/v1/stock/price-volume` | Price and volume |
| `https://www.moneycontrol.com/stocks/company_info/get_vwap_chart_data.php?classic=true&sc_did={scId}` | Intraday VWAP chart data |

## Charts: TradingView UDF feed (OHLCV)

| Endpoint | What it returns |
|---|---|
| `https://priceapi.moneycontrol.com/techCharts/indianMarket/stock/history?symbol={scId}&resolution=1D&from={unix}&to={unix}&countback={n}&currencyCode=INR` ✅ | OHLCV candles. resolution = 1, 5, 15, 60 (minutes), 1D, 1W, 1M. Returns arrays t,o,h,l,c,v |
| `https://priceapi.moneycontrol.com/techCharts/indianMarket/stock/{config|symbols|search|time|marks|timescale_marks|quotes}` | Other UDF endpoints of the same feed |
| `https://api.moneycontrol.com/swiftapi/v1/returns/stock/absolute/chart?scId={scId}&duration={1M|1Y|3Y|5Y}&exchange={N|B}&responseType=json` ✅ | Return-% chart |
| `https://api.moneycontrol.com/swiftapi/v1/returns/stock/absolute/sip` | SIP-returns calculator |

## Technicals

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/technicals/v2/details?scId={scId}&dur={D|W|M}&deviceType=W` ✅ | Bullish/bearish summary, oscillators (RSI, MACD...), SMA/EMA, pivot levels |
| `https://priceapi.moneycontrol.com/pricefeed/techindicator/{D|W|M}/{scId}?fields=sentiments,pivotLevels,sma,ema` ✅ | Older version of the above, still live |
| `https://api.moneycontrol.com/mcapi/technicalpicks/chart-patterns?deviceType=W&version=174&page=1&limit=10&pattern_type=all&sc_id={scId}` | Detected chart patterns (page uses stgapi. host) |
| `https://www.moneycontrol.com/mc/widget/historicalrating/ratingPro?classic=true&type=gson&sc_did={scId}&period={D|W|M}&dur={dur}` | Historical technical rating (Pro, needs auth-token header) |
| `https://www.moneycontrol.com/mc/widget/stockscans/seasonalityAnalysis?sc_id={scId}&device_type=W&ex={N|B}&classic=true` | Seasonality analysis (HTML) |

## Deals and corporate actions

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/v1/deals/list?start=0&limit=8&orderBy=deal_date&sortBy=DESC&deviceType=W&scId={scId}` ✅ | Bulk / block deals history |
| `https://api.moneycontrol.com/mcapi/v1/deals/list?start=0&limit=8&orderBy=deal_date&sortBy=DESC&deviceType=W&scId={scId}&dealType=Insider` ✅ | Insider deals (SAST/PIT) with quantities |
| `https://api.moneycontrol.com/mcapi/v1/stock/corporate-action?deviceType=W&scId={scId}&section={bm|d|b|s|r|agm}&start=0&limit=5` ✅ | Board meetings (bm), dividends (d), bonus (b), splits (s), rights (r), AGM |
| `https://api.moneycontrol.com/marketinsights/v1/markets/get-bse-reports?type=all&scId={scId}&limit=5` ✅ | Annual and quarterly reports (BSE filings) |
| `https://api.moneycontrol.com/mcapi/v1/extdata/mc-{section}-data?scId={scId}&page={n}` | Insider / other external-data tabs |

## Analyst estimates and forecasts

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/price-forecast?scId={scId}&ex=N&deviceType=W` ✅ | Analyst target price: high / mean / low |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/consensus?scId={scId}&ex=N&deviceType=W` ✅ | Buy/hold/sell consensus over time |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/analyst-rating?deviceType=W&scId={scId}&ex=N` ✅ | Analyst ratings and count |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/earning-forecast?scId={scId}&ex=N&deviceType=W&frequency={12|3}&financialType={C|S}` ✅ | EPS / net profit / revenue forecasts (C=consolidated, S=standalone) |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/valuation?deviceType=W&scId={scId}&ex=N&financialType=C&appVersion=190` ✅ | Forward valuation |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/hits-misses?deviceType=W&scId={scId}&ex=N&type={eps|revenue}&financialType=C` ✅ | Earnings beats / misses vs estimates |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/forecast-tab?deviceType=W&scId={scId}&ex=N` | Forecast tab summary |
| `https://api.moneycontrol.com/mcapi/v1/stock/estimates/check-forecast?deviceType=W&scId={scId}&ex=N` | Whether forecasts exist |
| `https://api.moneycontrol.com/mcapi/v1/stock/broker-research` | Broker research reports |

## Financials and valuation

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/v1/stock/financial-historical/overview?scId={scId}&ex={N|B}` ✅ | TTM EPS, P/E, P/B |
| `https://api.moneycontrol.com/mcapi/v1/stock/financial/get-eps?scId={scId}&type={C|S}&ex=N` ✅ | EPS bars |
| `https://api.moneycontrol.com/mcapi/v1/stock/financial/graph/pe?scId={scId}&duration={1Y|3Y|5Y}&type=C&ex=N` ✅ | Historical P/E chart |
| `https://api.moneycontrol.com/mcapi/v1/stock/financial/graph/pb?scId={scId}&duration={1Y|3Y|5Y}&type=C&ex=N` | Historical P/B chart |
| `https://www.moneycontrol.com/mc/widget/mcfinancials/getFinancialData?classic=true&device_type=W  (params: referenceId, requestType, scId, frequency)` | Quarterly / annual results tables (HTML) |
| `https://www.moneycontrol.com/mc/widget/stockdetails/ttmgraph?sc_id={scId}&type={C|S}&graph={type}&ex=N&dur={dur}&graphColor={c}` | TTM graphs |
| `https://api.moneycontrol.com/mcapi/swot/v2/details?deviceType=W&scId={scId}&type={?}` | SWOT (needs a 'type' value: not identified) |
| `https://api.moneycontrol.com/mcapi/extdata/v2/mc-essentials` | MC Essentials score |
| `https://api.moneycontrol.com/mcapi/extdata/v2/mc-insights` | MC Insights |
| `https://www.moneycontrol.com/mc/widget/stockshareholding/topholdingspopup?classic=true&sc_did={scId}` | Top shareholders (HTML) |

## Futures and options

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/v1/fno/{futures|options}/getExpDts?id={scId}` ✅ | Expiry dates |
| `https://api.moneycontrol.com/mcapi/v1/fno/futures/getFuturesData?fut=FUTSTK&id={scId}&expirydate={yyyy-mm-dd}` | Stock futures quote |
| `https://api.moneycontrol.com/mcapi/v1/fno/futures/getOIAnalysis?id={scId}&fut=FUTSTK&tab={?}` | OI analysis (tab value not identified: returned 204 for tab=1) |
| `https://api.moneycontrol.com/mcapi/v1/fno/options/getStrikePrice?id={scId}&expirydate={d}&optiontype={CE|PE}` | Strike list |
| `https://api.moneycontrol.com/mcapi/v1/fno/options/getOptionsData?opt=OPTSTK&id={scId}&expirydate={d}&optiontype={CE|PE}&strikeprice={k}` | Option quote |
| `https://www.moneycontrol.com/stocks/fno/view-option-chain/{scId}/{expiry}` | Option chain page |

## Search and lists

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/v1/stock/search?query={text}&type=all` ✅ | Search: returns Moneycontrol id (scId) for a name/symbol |
| `https://www.moneycontrol.com/mccode/common/autosuggestion_solr.php` | Older autosuggest |
| `https://www.moneycontrol.com/commonstore/commonfiles/trending_stocks.json?classic=true` ✅ | Trending stocks |
| `https://appfeeds.moneycontrol.com/jsonapi/pf/chat?status={live|upcoming}` | Expert chats |

## Login-only / user actions (not useful for data)

| Endpoint | What it returns |
|---|---|
| `https://api.moneycontrol.com/mcapi/watchlist/v5/... , v1/fys/api/v1/follow-lists, v2/mmb/{post-message|set-message-like|...}` | Watchlist, follow lists, forum posting |
| `https://www.moneycontrol.com/monitoring/mc_user_entitlements.php?user_token=` | Pro entitlement check |

