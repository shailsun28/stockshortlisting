# NSE (nseindia.in) API endpoints

Extracted 17-Dec-2026 from the site's JavaScript: 420 pages crawled (sitemap + linked market-data/quote/report pages),
82 Next.js chunks and 86 legacy page scripts. `{name}` = value the page fills in. Prefix every path with
`https://www.nseindia.in`. Calls need a session warm-up GET of `https://www.nseindia.in/` plus browser-like headers (User-Agent, Referer).

Endpoints marked ✅ were called on 17-Dec-2026 and returned HTTP 200 with data.

## Part 1 - New site: `/api/NextApi/...` (Next.js pages: home, get-quotes, index-tracker, market watch, option chain)

### apiClient (14) - general: market snapshot, turnover, statistics, IPO, Gift Nifty, all-index data
```
/api/NextApi/apiClient?functionName=getActiveContracts
/api/NextApi/apiClient?functionName=getCorporateInfo&&type=null&&noOfRecords={}&&flag={}
/api/NextApi/apiClient?functionName=getCurrencySnapshot&&type=W&&flag={}
/api/NextApi/apiClient?functionName=getGiftNifty
/api/NextApi/apiClient?functionName=getGraphChart&&type=${e?e.toUpperCase():
/api/NextApi/apiClient?functionName=getIndexData&&type=All ✅
/api/NextApi/apiClient?functionName=getIpoTracker
/api/NextApi/apiClient?functionName=getListingData
/api/NextApi/apiClient?functionName=getMarketSnapshot&&type={}
/api/NextApi/apiClient?functionName=getMarketStatistics ✅
/api/NextApi/apiClient?functionName=getMarketTurnover ✅
/api/NextApi/apiClient?functionName=getMarketTurnoverSummary
/api/NextApi/apiClient?functionName=getMarqueData
/api/NextApi/apiClient?functionName=getReferenceRates&&type=null&&flag={}
```

### apiClient/GetQuoteApi (99) - per-stock quote page: price, derivatives, corporate info, filings, historical data
```
/api/NextApi/apiClient/GetQuoteApi?functionName=getAnnouncementXBRL&symbol={symbol}&annType={}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getAuditQualification&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getBlockDealSession
/api/NextApi/apiClient/GetQuoteApi?functionName=getBondsData&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getBondsInfo&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCompanyDirectories&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpAction&compName={companyName}&type=W&marketApiType=debt
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpAction&symbol={symbol}&marketApiType={marketApiType}&noOfRecords=3
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpAction&symbol={symbol}&type=W&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpAction&symbol={symbol}&type=W&marketApiType={marketApiType}&ex_from_date={fromDate}&ex_to_date={toDate}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpAnnualReport&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpAnnualReport&symbol={symbol}&marketApiType={marketApiType}&noOfRecords=6
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpBoardMeeting&symbol={symbol}&marketApiType=equities&type=W ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpBoardMeeting&symbol={symbol}&marketApiType={marketApiType}&type=W ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpBoardMeeting&symbol={}&marketApiType={}&type=W&noOfRecords={} ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpBrsr&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpEventCalender&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpEventCalender&symbol={symbol}&noOfRecords=3&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpGovernance&symbol={symbol}&marketApiType={marketApiType}&type=W
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpGovernanceDetails&symbol={symbol}&type=W&recordId={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpShareTransfers&symbol={symbol}&type=W&series={market}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpShareholdingData&index={get(t.key)}&ndsId={}&attach_url={}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpShareholdingData&index={get(t.key)}&subindex=shareholders&ndsId={}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorpShareholdingData&index={get(t.key)}&subindex=sharesdata&ndsId={}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorporateAnnouncement&compName={}&marketApiType=debt
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorporateAnnouncement&symbol={symbol}&marketApiType={marketApiType}&noOfRecords=3
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorporateAnnouncement&symbol={symbol}&marketApiType={marketApiType}&subject={C}&fromDate={}&toDate={N}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorporateAnnouncement&symbol={symbol}&marketApiType={marketApiType}&subject={C}&fromDate={}&toDate={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getCorporateAnnouncementSubject&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getDTDisclosures&comp_name={companyName}&dt_name={}&ISIN={N}&subject={}&from_date={}&to_date={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getDailyBuyBack&symbol={symbol}&noOfRecords=100
/api/NextApi/apiClient/GetQuoteApi?functionName=getDerivativesHistoricalData&symbol={symbol}&instrumentType={}&year={}&expiryDate={}&strikePrice={}&optionType={}&fromDate={}&toDate={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getDerivativesHistoricalData&symbol={symbol}&instrumentType={}&year={}&expiryDate={}&strikePrice={}&optionType={}&fromDate={}&toDate={}&csv=true
/api/NextApi/apiClient/GetQuoteApi?functionName=getDerivativesHistoricalYearList&symbol={symbol}&fromDate={}&toDate={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getDerivativesMostActive ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getFinancialResultComparison&symbol={symbol}&type=W&noOfRecords=5
/api/NextApi/apiClient/GetQuoteApi?functionName=getFinancialResultData&symbol={symbol}&marketApiType={marketApiType}&noOfRecords=5
/api/NextApi/apiClient/GetQuoteApi?functionName=getFinancialResultDataBonds&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getFinancialStatus&symbol={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getGetQuoteSLBMData&symbol={symbol}&series={}&month={N}
/api/NextApi/apiClient/GetQuoteApi?functionName=getGetQuoteSLBMSeriesData
/api/NextApi/apiClient/GetQuoteApi?functionName=getHistoricalBulkAndBlockData&symbol={symbol}&fromDate={fromDate}&toDate={toDate} ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getHistoricalPeriodic52WeekHighLow&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getHistoricalPeriodicData&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getHistoricalPeriodicDataYears&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getHistoricalTradeData&symbol={symbol}&series={activeSeries||r.debtSerie}&fromDate={fromDate}&toDate={toDate}
/api/NextApi/apiClient/GetQuoteApi?functionName=getHistoricalTradeData&symbol={symbol}&series={}&fromDate={fromDate}&toDate={toDate}&csv=true
/api/NextApi/apiClient/GetQuoteApi?functionName=getIndexList&symbol={metaData.symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getIndexList&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getInsiderTrading&symbol={symbol}&marketApiType={marketApiType} ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getInsiderTradingPIT&cname={companyName}
/api/NextApi/apiClient/GetQuoteApi?functionName=getInsiderTradingPlan&symbol={symbol}&type=mf&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getIntegratedFilingData&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getIntradayGraphDerivative&identifier={identifier}&type=W&token=1
/api/NextApi/apiClient/GetQuoteApi?functionName=getInvestorComplaints&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getMetaData&symbol={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getOfferDocs&companyName={companyName}&symbol={symbol}&marketApiType={marketApiType}&offerdoctype={}&market={market}&rightqiptype={}&ISDType={N}
/api/NextApi/apiClient/GetQuoteApi?functionName=getOptionChainData&symbol={symbol}&params={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getOptionChainDropdown&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getOptionChainGraph&identifier={}&type=W&token=1
/api/NextApi/apiClient/GetQuoteApi?functionName=getPeerComparisonAboutCompany&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getPeerComparisonData&symbol={symbol}&type={}&quarter={}&param=${p? ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getPeerComparisonQuaters&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getPreOpenMarketStatus
/api/NextApi/apiClient/GetQuoteApi?functionName=getPromoterEnc&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getQuoteIndexData
/api/NextApi/apiClient/GetQuoteApi?functionName=getRPT&symbol={}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getRegDetails&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSASTRegulations&symbol={symbol}&regulationType={}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSLBHistoricalData&symbol={symbol}&fromDate={fromDate}&toDate={toDate}&csv=false
/api/NextApi/apiClient/GetQuoteApi?functionName=getSLBHistoricalData&symbol={symbol}&fromDate={fromDate}&toDate={toDate}&csv=true
/api/NextApi/apiClient/GetQuoteApi?functionName=getSecretarialCompliance&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSecretarialCompliance&symbol={symbol}&type=W&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getShareHoldersMeeting&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getShareHoldingPatternCorp&symbol={symbol}&type=W
/api/NextApi/apiClient/GetQuoteApi?functionName=getShareHoldingPatternCorp&symbol={symbol}&type=W&noOfRecords=5
/api/NextApi/apiClient/GetQuoteApi?functionName=getShareHoldingPatternSDD&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getShareholdingPattern&symbol={}&noOfRecords=5 ✅
/api/NextApi/apiClient/GetQuoteApi?functionName=getStatementDeviationVariation&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getStrPriceExpiryBySymbol&symbol={symbol}&fromDate={}&toDate={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getStrPriceExpiryBySymbol&symbol={symbol}&year={}&expiryDate={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolChartData&symbol={symbol}{series}{marketType}&days=${
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolChartData&symbol={symbol}{series}{marketType}&days=1D
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolData&marketType={}&series={}&symbol={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolDerivativesFilter&isSymbolIndex={}&symbol={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolName&symbol={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getSysDrivenDisclosure&symbol={symbol}&marketApiType={marketApiType}&regType={}
/api/NextApi/apiClient/GetQuoteApi?functionName=getTopTenStock
/api/NextApi/apiClient/GetQuoteApi?functionName=getTradeInfoBonds&symbol={symbol}&series={series}&marketType={marketType}
/api/NextApi/apiClient/GetQuoteApi?functionName=getTradeInfoDerivative&symbol={underlying}&identifier={identifier}&type=W
/api/NextApi/apiClient/GetQuoteApi?functionName=getUnderlyingInfo&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=getVotingResult&symbol={symbol}&series_type={KeyMapper[e.series]}
/api/NextApi/apiClient/GetQuoteApi?functionName=getVotingResultDetails&seqId={vrSeqID}&vraId={vrAgendaId}
/api/NextApi/apiClient/GetQuoteApi?functionName=getXBRLFilling&symbol={symbol}&corpType={}&filling_type={}&type=W
/api/NextApi/apiClient/GetQuoteApi?functionName=getYearwiseData&symbol=${encodeURIComponent(e?.symbol||
/api/NextApi/apiClient/GetQuoteApi?functionName=getintegratedFilingWebGov&symbol={symbol}&marketApiType={marketApiType}
/api/NextApi/apiClient/GetQuoteApi?functionName=histTradeDataSeries&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?functionName=newCorpInfo&symbol={symbol}
/api/NextApi/apiClient/GetQuoteApi?{toString()}
```

### apiClient/OptionGreekApi (4) - option greeks
```
/api/NextApi/apiClient/OptionGreekApi?functionName=getOptionGreekSymbolFilter&isSymbolIndex=I&symbol=${encodeURIComponent( ✅
/api/NextApi/apiClient/OptionGreekApi?functionName=getOptionGreekSymbolFilter&isSymbolIndex=S&symbol=${encodeURIComponent( ✅
/api/NextApi/apiClient/OptionGreekApi?functionName=getOptionGreekSymbolFilter&isSymbolIndex={}&symbol={U} ✅
/api/NextApi/apiClient/OptionGreekApi?functionName=getOptionGreekTableData&symbol={U}&params={}
```

### apiClient/casApi (2) - closing auction session
```
/api/NextApi/apiClient/casApi?functionName=getAllFnoIndexData
/api/NextApi/apiClient/casApi?functionName=getCASData
```

### apiClient/cmPreOpenApi (10) - pre-open market (CM and F&O)
```
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenCategory
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenCategoryFNO
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenData&category={N}&symbol=
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenData&category={N}&symbol={}
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenDataFNO&category={}&symbol={}
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenDeafultGraph&indentifier={}
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenGraph&indentifier={}
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenGraphFNO&indentifier={graphIdentifier}&type=W
/api/NextApi/apiClient/cmPreOpenApi?functionName=getPreOpenGraphFNO&indentifier={}
/api/NextApi/apiClient/cmPreOpenApi?{toString()}
```

### apiClient/commonApi (1) - misc
```
/api/NextApi/apiClient/commonApi?functionName=getLatencyNanoSec
```

### apiClient/historicalGraph (2) - historical charts
```
/api/NextApi/apiClient/historicalGraph?functionName=getGraphChart&&type=${e?e.toUpperCase():
/api/NextApi/apiClient/historicalGraph?functionName=getIndexChart&&index={}&flag={}
```

### apiClient/homeApi (4) - home page
```
/api/NextApi/apiClient/homeApi?functionName=getCMSAdvertisementBannerTop
/api/NextApi/apiClient/homeApi?functionName=getCMSHeaderListingTop
/api/NextApi/apiClient/homeApi?functionName=getCMSPopUpBanner
/api/NextApi/apiClient/homeApi?functionName=getIndicesData ✅
```

### apiClient/indexTrackerApi (23) - index tracker page: constituents, contribution, heatmap, returns, board meetings
```
/api/NextApi/apiClient/indexTrackerApi?functionName=getAdvanceDecline&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getAllIndices
/api/NextApi/apiClient/indexTrackerApi?functionName=getAllIndicesSymbols&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getAnnouncementsIndices&flag=CAN&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getBoardMeeting&&flag=BM&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getCasBtnStatus
/api/NextApi/apiClient/indexTrackerApi?functionName=getConstituents&&index={}&&noofrecords=0
/api/NextApi/apiClient/indexTrackerApi?functionName=getConstituents&&index={}&&noofrecords=7
/api/NextApi/apiClient/indexTrackerApi?functionName=getContributionData&&index={}&&flag=0
/api/NextApi/apiClient/indexTrackerApi?functionName=getContributionData&&index={}&&noofrecords=0&&flag=1
/api/NextApi/apiClient/indexTrackerApi?functionName=getCorporateAction&&flag=CAC&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getFinancialResultGraph&&symbol={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getHeatMapGraphChart&&identifier={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndexChart&&index=${e?e.toUpperCase():
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndexChart&&index={}&flag=1D
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndexChart&&index={}&flag={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndexData&&index={} ✅
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndexFacts&&index={} ✅
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndicesHeatMap&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getIndicesReturn&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getMostActiveContracts&&index={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getShareHoldingData&&symbol={}
/api/NextApi/apiClient/indexTrackerApi?functionName=getTopFiveStock&&flag={}&&index={}
```

### apiClient/marketWatchApi (16) - market watch: indices, SME, ETF, SGB, REITs, block deals, T+0
```
/api/NextApi/apiClient/marketWatchApi?functionName=getBlockDealsData ✅
/api/NextApi/apiClient/marketWatchApi?functionName=getETFData&parent={}&child=${t||
/api/NextApi/apiClient/marketWatchApi?functionName=getETFList
/api/NextApi/apiClient/marketWatchApi?functionName=getETFListChild&parent={}
/api/NextApi/apiClient/marketWatchApi?functionName=getIndexChart&&identifier={activeIndex}&flag=1D
/api/NextApi/apiClient/marketWatchApi?functionName=getIndexChart&&identifier={}&flag=1M
/api/NextApi/apiClient/marketWatchApi?functionName=getIndexChart&&identifier={}&flag=1Y
/api/NextApi/apiClient/marketWatchApi?functionName=getIndexList
/api/NextApi/apiClient/marketWatchApi?functionName=getIndicesData&symbol={} ✅
/api/NextApi/apiClient/marketWatchApi?functionName=getReitsInvitsData&symbol={}
/api/NextApi/apiClient/marketWatchApi?functionName=getSGBData
/api/NextApi/apiClient/marketWatchApi?functionName=getSmeData
/api/NextApi/apiClient/marketWatchApi?functionName=getSymbolgraphData&&identifier={identifier}&flag=1D
/api/NextApi/apiClient/marketWatchApi?functionName=getSymbolgraphData&&identifier={}&flag=1M
/api/NextApi/apiClient/marketWatchApi?functionName=getSymbolgraphData&&identifier={}&flag=1Y
/api/NextApi/apiClient/marketWatchApi?functionName=getT0Data
```

### apiStatic (12) - page notes / navigation (static CMS)
```
/api/NextApi/apiStatic?functionName=getNavbarData&refkey=footer
/api/NextApi/apiStatic?functionName=getNavbarData&refkey=mainNavigation
/api/NextApi/apiStatic?functionName=getNotesData&url=/get-quote-derivatives
/api/NextApi/apiStatic?functionName=getNotesData&url=/get-quote-equity
/api/NextApi/apiStatic?functionName=getNotesData&url=/get-quote-optionchain
/api/NextApi/apiStatic?functionName=getNotesData&url=/get-quote-slb
/api/NextApi/apiStatic?functionName=getNotesData&url=/home-footer-quick-link
/api/NextApi/apiStatic?functionName=getNotesData&url=/market-data/closing-auction-session
/api/NextApi/apiStatic?functionName=getNotesData&url=/market-data/option-greek
/api/NextApi/apiStatic?functionName=getNotesData&url=/market-data/pre-open-market-cm-and-emerge-market
/api/NextApi/apiStatic?functionName=getNotesData&url=/market-data/pre-open-market-fno
/api/NextApi/apiStatic?functionName=getNotesData&url={}
```

### cmsHandler (3) - CMS banners
```
/api/NextApi/cmsHandler?functionName=getAdvertisementBannerBottom
/api/NextApi/cmsHandler?functionName=getHomePageMarqueeCMS
/api/NextApi/cmsHandler?functionName=getNotificationList
```

### dynamicApi (2) - index graph, server time
```
/api/NextApi/dynamicApi?functionName=getCurrentTime
/api/NextApi/dynamicApi?functionName=getIndexGraph&symbol={}
```

### globalSearch/{} (1) - symbol search
```
/api/NextApi/globalSearch/{}?symbol=${encodeURIComponent(e?.toLowerCase()||
```

### other (corporate-filing tabs on the new site, relative paths) (9)
```
/api/beneficial-owners
/api/clarification
/api/declaration
/api/foreign-ownership
/api/non-promoter
/api/promoter-group
/api/public-shareholder
/api/summary
/api/trading-members
```

## Part 2 - Legacy site: `/api/<name>` (jQuery pages: market-data live analysis, snapshots, corporate filings, IPOs, debt, currency)

### Live analysis (gainers/losers, volume, 52-week, band hitters, OI spurts, most active) (42)
| Endpoint | Used by page script |
|---|---|
| `/api/eqsurvactions` ✅ | price-band-changes |
| `/api/live-analysis-52Week-hlsummary` | market-snapshot |
| `/api/live-analysis-52Week/search?sym=` | 52week-high,52week-low |
| `/api/live-analysis-52weekhighstock` ✅ | 52week-high,52week-low |
| `/api/live-analysis-advance` ✅ | advance |
| `/api/live-analysis-advance?symbol=` ✅ | advance |
| `/api/live-analysis-data-52weekhighstock` | 52week-high |
| `/api/live-analysis-data-52weeklowstock` | 52week-low |
| `/api/live-analysis-most-active-etf-csv?index=` | most-active-equities |
| `/api/live-analysis-most-active-etf?index=` | market-snapshot,most-active-equities |
| `/api/live-analysis-most-active-securities?index=` ✅ | market-snapshot,most-active-equities |
| `/api/live-analysis-most-active-sme-csv?index=` | most-active-equities |
| `/api/live-analysis-most-active-sme?index=` | market-snapshot,most-active-equities |
| `/api/live-analysis-most-active-underlying` | most-active-underlying |
| `/api/live-analysis-most-active-underlying?csv=true` | most-active-underlying |
| `/api/live-analysis-oi-spurts-contracts` ✅ | market-snapshot-derivatives,oi-spurts |
| `/api/live-analysis-oi-spurts-contracts?type=` ✅ | oi-spurts |
| `/api/live-analysis-oi-spurts-underlyings` ✅ | market-snapshot-derivatives,oi-spurts |
| `/api/live-analysis-oi-spurts-underlyings?type=` ✅ | oi-spurts |
| `/api/live-analysis-price-band-hitter` ✅ | both-band-hitters,lower-band-hitters,market-snapshot,upper-band-hitters |
| `/api/live-analysis-slb-series-master` | liveMarketSLB |
| `/api/live-analysis-slb?series=` | liveMarketSLB |
| `/api/live-analysis-slb?symbol=` | liveMarketSLB |
| `/api/live-analysis-slb?symbol=${symbol}` | liveMarketSLB |
| `/api/live-analysis-stocksTraded` | stocks-traded |
| `/api/live-analysis-stocksTraded?symbol=` | stocks-traded |
| `/api/live-analysis-variations?` ✅ | top-gainers-loosers |
| `/api/live-analysis-variations?index=gainers` ✅ | market-snapshot,top-gainers-loosers |
| `/api/live-analysis-variations?index=gainers&key=` ✅ | market-snapshot,most-active-equities |
| `/api/live-analysis-variations?index=gainers&key=SecGtr20` ✅ | most-active-equities |
| `/api/live-analysis-variations?index=gainers&key=SecGtr20&limit=10` ✅ | market-snapshot |
| `/api/live-analysis-variations?index=loosers` ✅ | market-snapshot,top-gainers-loosers |
| `/api/live-analysis-volume-gainers` ✅ | most-active-equities,volume-gainers |
| `/api/live-analysis-volume-gainers?csv=true` ✅ | most-active-equities |
| `/api/live-analysis-volume-gainers?limit=10` ✅ | market-snapshot |
| `/api/live-analysis-volume-gainers?mode=laVolumeGainer&csv=true` ✅ | volume-gainers |
| `/api/reportASM` ✅ | asm |
| `/api/reportASM?csv=true` ✅ | asm |
| `/api/reportGSM` | gsm |
| `/api/reportGSM?csv=true` | gsm |
| `/api/rumourVerification` | rumour-verification |
| `/api/rumourVerification?csv=true` | rumour-verification |

### Market snapshot / derivatives / large deals (39)
| Endpoint | Used by page script |
|---|---|
| `/api/allIndices` ✅ | index-performances,liveMarketIndices,market-snapshot |
| `/api/allIndices?csv=true` ✅ | liveMarketIndices |
| `/api/allIndices?csv=true&key=` ✅ | market-snapshot-derivatives,market-snapshot |
| `/api/allIndices?type=` ✅ | index-performances |
| `/api/chart-databyindex-dynamic?index=` | heatmap |
| `/api/chart-databyindex?index=` | option-chain-v3,option-chain |
| `/api/equity-stockIndex?index=NIFTY 50&nometa=true` ✅ | market-snapshot,quick-links |
| `/api/facts-n-figures` | facts-n-figures |
| `/api/getNifty50VsindiaVix` ✅ | market-snapshot |
| `/api/heatmap-index-catergory-list` | heatmap |
| `/api/heatmap-index?type=` ✅ | heatmap |
| `/api/heatmap-symbols?type=` | heatmap |
| `/api/historical-chart/snapshot/getNifty50IndiaVixFetchData` | market-snapshot |
| `/api/liveEquity-derivatives?index=` | equityDerivatives |
| `/api/snapshot-capital-market-ews` ✅ | market-snapshot |
| `/api/snapshot-capital-market-largedeal` ✅ | large-deals,market-snapshot |
| `/api/snapshot-capital-market-largedeal?objName=BLOCK_DEALS_DATA&fileName=BLOCK&csv=true` ✅ | large-deals |
| `/api/snapshot-capital-market-largedeal?objName=BULK_DEALS_DATA&fileName=BULK&csv=true` ✅ | large-deals |
| `/api/snapshot-capital-market-largedeal?objName=SHORT_DEALS_DATA&fileName=SHORT&csv=true` ✅ | large-deals |
| `/api/snapshot-capital-market-platform` | market-snapshot |
| `/api/snapshot-capital-market-tbg` | market-snapshot |
| `/api/snapshot-derivatives` | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=calls&limit=10` ✅ | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=calls-index` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=calls-stocks` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=contracts&limit=10` ✅ | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=contracts&limit=20` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=futures` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=futures&limit=10` ✅ | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=oi` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=oi&limit=10` ✅ | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=options&limit=10` ✅ | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=options&limit=20` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=puts&limit=10` ✅ | market-snapshot-derivatives |
| `/api/snapshot-derivatives-equity?index=puts-index` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=puts-stocks` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=underlying` ✅ | most-active-contracts |
| `/api/snapshot-derivatives-equity?index=underlying&limit=10` ✅ | market-snapshot-derivatives |

### Option chain (14)
| Endpoint | Used by page script |
|---|---|
| `/api/all-cd-symbols` | option-chain-v3,option-chain |
| `/api/irf-option-contracts` | option-chain-v3,option-chain |
| `/api/master-quote` | option-chain-v3,option-chain |
| `/api/option-chain-com?symbol=` | option-chain-v3,option-chain |
| `/api/option-chain-com?symbol=GOLDM` | option-chain |
| `/api/option-chain-contract-info?symbol=` | option-chain-v3 |
| `/api/option-chain-contract-info?symbol=${encodeURIComponent(selectedContract)}` | option-chain-v3 |
| `/api/option-chain-currency?symbol=` | option-chain-v3,option-chain |
| `/api/option-chain-equities?symbol=` | option-chain |
| `/api/option-chain-indices?symbol=` | option-chain |
| `/api/option-chain-irf?symbol=` | option-chain-v3,option-chain |
| `/api/option-chain-v3?type=Equity&symbol=` ✅ | option-chain-v3 |
| `/api/option-chain-v3?type=Indices&symbol=` ✅ | option-chain-v3 |
| `/api/quotes-commodity-derivatives-master` | option-chain-v3,option-chain |

### Corporate filings (announcements, board meetings, results, actions, shareholding, insider, pledges...) (228)
| Endpoint | Used by page script |
|---|---|
| `/api/Alignmentofinterestdata` | corporate-filings |
| `/api/OffmarketTranctiondata` | corporate-filings |
| `/api/TradingPlandata` | corporate-filings |
| `/api/XBRL-announcements?index=equities&from_date=` | corporate-filings |
| `/api/XBRL-announcements?index=equities&type=` | corporate-filings |
| `/api/XBRL-announcements?index=sme&from_date=` | corporate-filings |
| `/api/XBRL-announcements?index=sme&type=` | corporate-filings |
| `/api/announcements-sse-company-names` | corporate-filings |
| `/api/annual-reports-xbrl?index=` | corporate-filings |
| `/api/annual-reports?index=` | corporate-filings |
| `/api/company-directory?index=` | corporate-filings |
| `/api/corp-bond-details?isin=` | nse-min |
| `/api/corp-encumbrance` | corporate-filings |
| `/api/corporate-IT-PIT-Annual?` | corporate-filings |
| `/api/corporate-announcements-cradisclosures-subject` | corporate-filings |
| `/api/corporate-announcements-dtdisclosures-subject` | corporate-filings |
| `/api/corporate-announcements?index=craDisclosures` | corporate-filings |
| `/api/corporate-announcements?index=debt` | corporate-filings |
| `/api/corporate-announcements?index=dtDisclosures` | corporate-filings |
| `/api/corporate-announcements?index=equities` | corporate-filings |
| `/api/corporate-announcements?index=invitsreits` | corporate-filings |
| `/api/corporate-announcements?index=mf` | corporate-filings |
| `/api/corporate-announcements?index=municipalBond` | corporate-filings |
| `/api/corporate-announcements?index=sme` | corporate-filings |
| `/api/corporate-announcements?index=sse` | corporate-filings |
| `/api/corporate-board-meetings?index=debt` ✅ | corporate-filings |
| `/api/corporate-board-meetings?index=debt&type=companyName` ✅ | corporate-filings |
| `/api/corporate-board-meetings?index=debt&type=isin` ✅ | corporate-filings |
| `/api/corporate-board-meetings?index=equities` ✅ | corporate-filings |
| `/api/corporate-board-meetings?index=mf` ✅ | corporate-filings |
| `/api/corporate-board-meetings?index=sme` ✅ | corporate-filings |
| `/api/corporate-bussiness-sustainabilitiy?` | corporate-filings |
| `/api/corporate-complaints-debt-dates` | corporate-filings |
| `/api/corporate-complaints-equities-dates` | corporate-filings |
| `/api/corporate-complaints-sme-dates` | corporate-filings |
| `/api/corporate-credit-rating?` | corporate-filings |
| `/api/corporate-default-payment?` | corporate-filings |
| `/api/corporate-filing-summary` | corporate-filings |
| `/api/corporate-further-issues-adr?index=FIADRIP` | corporate-filings |
| `/api/corporate-further-issues-adr?index=FIADRLS` | corporate-filings |
| `/api/corporate-further-issues-fccb?index=FIFCCBIP` | corporate-filings |
| `/api/corporate-further-issues-fccb?index=FIFCCBLS` | corporate-filings |
| `/api/corporate-further-issues-gdr?index=FIGDRIP` | corporate-filings |
| `/api/corporate-further-issues-gdr?index=FIGDRLS` | corporate-filings |
| `/api/corporate-further-issues-pref?index=FIPREFIP` | corporate-filings |
| `/api/corporate-further-issues-pref?index=FIPREFLS` | corporate-filings |
| `/api/corporate-further-issues-qip?index=FIQIPIP` | corporate-filings |
| `/api/corporate-further-issues-qip?index=FIQIPLS` | corporate-filings |
| `/api/corporate-further-issues-ri?index=FIRIIP` | corporate-filings |
| `/api/corporate-further-issues-ri?index=FIRILS` | corporate-filings |
| `/api/corporate-furtherIssues-adrip-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-adrls-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-fccbip-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-fccbls-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-gdrIp-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-gdrLs-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-prefip-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-prefls-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-qipIp-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-qipLs-details?app_id=` | corporate-filings |
| `/api/corporate-furtherIssues-rightIp-details?app_id=` | corporate-filings |
| `/api/corporate-governance-master?index=equities` | corporate-filings |
| `/api/corporate-governance-master?index=sme` | corporate-filings |
| `/api/corporate-governance?recId=` | corporate-filings |
| `/api/corporate-interest-payment?` | corporate-filings |
| `/api/corporate-listing-directory?index=equity` | corporate-filings |
| `/api/corporate-mutual-funds-updates` | corporate-filings |
| `/api/corporate-mutual-funds-updates?type=companyname` | corporate-filings |
| `/api/corporate-mutual-funds-updates?type=subject` | corporate-filings |
| `/api/corporate-pledge-holding` | corporate-filings |
| `/api/corporate-pledgedata-sast3132?` | corporate-filings |
| `/api/corporate-pledgedata-sast3132?index=sme` | corporate-filings |
| `/api/corporate-pledgedata?` | corporate-filings |
| `/api/corporate-redemption-payment?` | corporate-filings |
| `/api/corporate-reg60?` | corporate-filings |
| `/api/corporate-sast-reg29?` | corporate-filings |
| `/api/corporate-sast-reg29?index=sme` | corporate-filings |
| `/api/corporate-share-holdings-` | corporate-filings |
| `/api/corporate-share-holdings-master?index=equities` | corporate-filings |
| `/api/corporate-share-holdings-master?index=sme` | corporate-filings |
| `/api/corporate-shareholding-disclosure?index=sme&type=reg29` | corporate-filings |
| `/api/corporate-shareholding-disclosure?index=sme&type=reg29npr` | corporate-filings |
| `/api/corporate-shareholding-disclosure?index=sme&type=reg30` | corporate-filings |
| `/api/corporate-shareholding-disclosure?index=sme&type=reg31` | corporate-filings |
| `/api/corporate-shareholding-disclosure?index=sme&type=reg7` | corporate-filings |
| `/api/corporate-shareholding-disclosure?index=sme&type=reg7npr` | corporate-filings |
| `/api/corporate-shareholding-disclosure?type=reg29` | corporate-filings |
| `/api/corporate-shareholding-disclosure?type=reg29npr` | corporate-filings |
| `/api/corporate-shareholding-disclosure?type=reg30` | corporate-filings |
| `/api/corporate-shareholding-disclosure?type=reg31` | corporate-filings |
| `/api/corporate-shareholding-disclosure?type=reg7` | corporate-filings |
| `/api/corporate-shareholding-disclosure?type=reg7npr` | corporate-filings |
| `/api/corporate-sharetransfer-equities-dates` | corporate-filings |
| `/api/corporate-sharetransfer-sme-dates` | corporate-filings |
| `/api/corporate-unit-holdings-` | corporate-filings |
| `/api/corporate-unit-holdings-master?index=invits` | corporate-filings |
| `/api/corporate-unit-holdings-master?index=reits` | corporate-filings |
| `/api/corporate-voting-results-details?vrSeqID=` | corporate-filings |
| `/api/corporate-voting-results?` | corporate-filings |
| `/api/corporate-voting-results?index=sme` | corporate-filings |
| `/api/corporatefilingsapplication?index=debt` | corporate-filings-application |
| `/api/corporatefilingsapplication?index=mf` | corporate-filings-application |
| `/api/corporatefilingsapplication?index=municipalbond` | corporate-filings-application |
| `/api/corporatefilingsapplication?index=reit` | corporate-filings-application |
| `/api/corporatefilingsapplication?index=sme` | corporate-filings-application |
| `/api/corporatefilingsapplication?index=sse` | corporate-filings-application |
| `/api/corporates-announcements-mfdebtcompany` | corporate-filings |
| `/api/corporates-buyback-redemption?` | corporate-filings |
| `/api/corporates-corporateActions-debtcompany` | corporate-filings |
| `/api/corporates-corporateActions?index=debt` | corporate-filings |
| `/api/corporates-corporateActions?index=equities` | corporate-filings |
| `/api/corporates-corporateActions?index=mf` | corporate-filings |
| `/api/corporates-corporateActions?index=sme` | corporate-filings |
| `/api/corporates-daily-buyback?` | corporate-filings |
| `/api/corporates-financial-results-data?` | corporate-filings |
| `/api/corporates-financial-results?` ✅ | corporate-filings |
| `/api/corporates-financial-results?index=debt&fo_sec=true&period=Quarterly&csv=true` ✅ | corporate-filings |
| `/api/corporates-financial-results?index=equities&fo_sec=true&period=Quarterly&csv=true` ✅ | corporate-filings |
| `/api/corporates-financial-results?index=insurance&fo_sec=true&period=Quarterly&csv=true` ✅ | corporate-filings |
| `/api/corporates-financial-results?index=reitsinvits&period=Quarterly&csv=true` ✅ | corporate-filings |
| `/api/corporates-financial-results?index=sme&fo_sec=true&period=Half-Yearly&csv=true` ✅ | corporate-filings |
| `/api/corporates-furtherIssues-adr_ip_company` | corporate-filings |
| `/api/corporates-furtherIssues-adr_ip_isin` | corporate-filings |
| `/api/corporates-furtherIssues-adr_ls_company` | corporate-filings |
| `/api/corporates-furtherIssues-adr_ls_isin` | corporate-filings |
| `/api/corporates-furtherIssues-fccb_ip_company` | corporate-filings |
| `/api/corporates-furtherIssues-fccb_ip_isin` | corporate-filings |
| `/api/corporates-furtherIssues-fccb_ls_company` | corporate-filings |
| `/api/corporates-furtherIssues-fccb_ls_isin` | corporate-filings |
| `/api/corporates-furtherIssues-gdr_ip_company` | corporate-filings |
| `/api/corporates-furtherIssues-gdr_ip_isin` | corporate-filings |
| `/api/corporates-furtherIssues-gdr_ls_company` | corporate-filings |
| `/api/corporates-furtherIssues-gdr_ls_isin` | corporate-filings |
| `/api/corporates-furtherIssues-pref_ip_company` | corporate-filings |
| `/api/corporates-furtherIssues-pref_ip_isin` | corporate-filings |
| `/api/corporates-furtherIssues-pref_ls_company` | corporate-filings |
| `/api/corporates-furtherIssues-pref_ls_isin` | corporate-filings |
| `/api/corporates-furtherIssues-qip_ip_company` | corporate-filings |
| `/api/corporates-furtherIssues-qip_ip_isin` | corporate-filings |
| `/api/corporates-furtherIssues-qip_ls_company` | corporate-filings |
| `/api/corporates-furtherIssues-qip_ls_isin` | corporate-filings |
| `/api/corporates-furtherIssues-ri_ip_company` | corporate-filings |
| `/api/corporates-furtherIssues-ri_ip_isin` | corporate-filings |
| `/api/corporates-furtherIssues-ri_ls_company` | corporate-filings |
| `/api/corporates-furtherIssues-ri_ls_isin` | corporate-filings |
| `/api/corporates-pit` | corporate-filings |
| `/api/corporates-pit-gg?index=equities` | corporate-filings |
| `/api/corporates-pit-gg?index=invitsreits` | corporate-filings |
| `/api/corporates-pit-gg?index=sme` | corporate-filings |
| `/api/corporates/offerdocs/QIP/master` | corporate-filings |
| `/api/corporates/offerdocs/arrangementscheme` | corporate-filings |
| `/api/corporates/offerdocs/arrangementscheme/infomemo` | corporate-filings |
| `/api/corporates/offerdocs/arrangementscheme/infomemo/master` | corporate-filings |
| `/api/corporates/offerdocs/arrangementscheme/master` | corporate-filings |
| `/api/corporates/offerdocs/equity/companylist` | corporate-filings |
| `/api/corporates/offerdocs/qip/master` | corporate-filings |
| `/api/corporates/offerdocs/qip?index=equities` | corporate-filings |
| `/api/corporates/offerdocs/ridata/master` | corporate-filings |
| `/api/corporates/offerdocs/rights?index=equities` | corporate-filings |
| `/api/corporates/offerdocs/rights?index=qip` | corporate-filings |
| `/api/corporates/offerdocs/sme/companylist` | corporate-filings |
| `/api/corporates/offerdocs?index=debt` | corporate-filings |
| `/api/corporates/offerdocs?index=equities` | corporate-filings |
| `/api/corporates/offerdocs?index=sme` | corporate-filings |
| `/api/corpreg7?index=equities` | corporate-filings |
| `/api/corpreg7?index=sme` | corporate-filings |
| `/api/credit-rating-company` | corporate-filings |
| `/api/credit-rating-isin` | corporate-filings |
| `/api/credit-rating-sdd-esg-isin` | corporate-filings |
| `/api/credit-rating-sdd-esg-isin?type=debt` | corporate-filings |
| `/api/credit-rating-sdd-esg-rated-issuer-name-provider` | corporate-filings |
| `/api/credit-rating-sdd-esg-rating-provider` | corporate-filings |
| `/api/credit-rating-sdd-esg-rating-provider?type=debt` | corporate-filings |
| `/api/credit-rating-sdd-esg?index=debt` | corporate-filings |
| `/api/credit-rating-sdd-esg?index=equities` | corporate-filings |
| `/api/credit-rating-sdd-esg?index=invitsreits` | corporate-filings |
| `/api/credit-rating-sdd-esg?index=sme` | corporate-filings |
| `/api/credit-rating-sdd-reg30-credit-agency` | corporate-filings |
| `/api/credit-rating-sdd-reg30-isin` | corporate-filings |
| `/api/credit-rating-sdd-reg30?index=equities` | corporate-filings |
| `/api/credit-rating-sdd-reg30?index=sme` | corporate-filings |
| `/api/default-payment-company` | corporate-filings |
| `/api/default-payment-isin` | corporate-filings |
| `/api/details-sod?sodId=` | corporate-filings |
| `/api/equity-metainfo?symbol=` | corporate-filings |
| `/api/event-calendar` ✅ | corporate-filings |
| `/api/event-calendar?` ✅ | corporate-filings |
| `/api/event-calendar?index=sme` ✅ | corporate-filings |
| `/api/eventCalender-equities` | corporate-filings |
| `/api/eventCalender-sme` | corporate-filings |
| `/api/holiday-master?type=trading` | corporate-filings |
| `/api/integrated-filing-results?` | corporate-filings |
| `/api/integrated-filing-results?index=sme` | corporate-filings |
| `/api/interest-payment-company` | corporate-filings |
| `/api/interest-payment-isin` | corporate-filings |
| `/api/investor-complaints?index=debt` | corporate-filings |
| `/api/investor-complaints?index=equities` | corporate-filings |
| `/api/investor-complaints?index=sme` | corporate-filings |
| `/api/last-quarter-details?upto=16` | corporate-filings |
| `/api/last-quarter-details?upto=6` | corporate-filings |
| `/api/master-mf?symbol=` | corporate-filings |
| `/api/offer-documents?pan_no=` | corporate-filings |
| `/api/postal-ballot?index=equities` | corporate-filings |
| `/api/postal-ballot?index=sme` | corporate-filings |
| `/api/redemption-payment-company` | corporate-filings |
| `/api/redemption-payment-isin` | corporate-filings |
| `/api/reg60-company` | corporate-filings |
| `/api/reg60-isin` | corporate-filings |
| `/api/reg60-purpose` | corporate-filings |
| `/api/related-party-transactions-details?seqNum=` | corporate-filings |
| `/api/related-party-transactions-master?index=equities` | corporate-filings |
| `/api/related-party-transactions-master?index=sme` | corporate-filings |
| `/api/results-comparision?` | corporate-filings |
| `/api/rpt-period-ending-dates` | corporate-filings |
| `/api/rpt-sme-period-ending-dates` | corporate-filings |
| `/api/secretarial-camp?index=equities` | corporate-filings |
| `/api/secretarial-camp?index=sme` | corporate-filings |
| `/api/secretarial-report?index=equities` | corporate-filings |
| `/api/secretarial-report?index=sme` | corporate-filings |
| `/api/shareholding-patterns-sdd?index=equities` | corporate-filings |
| `/api/shareholding-patterns-sdd?index=sme` | corporate-filings |
| `/api/sod-period-ending-dates` | corporate-filings |
| `/api/sod-sme-period-ending-dates` | corporate-filings |
| `/api/statement-deviation-master?index=equities` | corporate-filings |
| `/api/statement-deviation-master?index=sme` | corporate-filings |
| `/api/statement-deviation?sodId=` | corporate-filings |
| `/api/upsidata` | corporate-filings |
| `/api/xbrl/` | announcements-csp,nse-min |

### IPO / OFS / rights / new listings / REITs / InvITs / tenders (51)
| Endpoint | Used by page script |
|---|---|
| `/api/all-upcoming-issues?category=forthcoming` | upcoming-ipo |
| `/api/all-upcoming-issues?category=forthcomingIssues` | upcoming-ipo |
| `/api/all-upcoming-issues?category=gsec` | upcoming-ipo |
| `/api/all-upcoming-issues?category=invits` | upcoming-ipo |
| `/api/all-upcoming-issues?category=ipo` | upcoming-ipo |
| `/api/all-upcoming-issues?category=ipp` | upcoming-ipo |
| `/api/all-upcoming-issues?category=reits` | upcoming-ipo |
| `/api/all-upcoming-issues?category=tender` | upcoming-ipo |
| `/api/invits-current-issues` | upcoming-ipo |
| `/api/invits-past-issues` | upcoming-ipo |
| `/api/invits-past-issues?` | upcoming-ipo |
| `/api/ipo-current-issue` | upcoming-ipo |
| `/api/ipo-past-issue/?` | upcoming-ipo |
| `/api/ipo-past-security-type` | upcoming-ipo |
| `/api/live-ofs-active-issues` | upcoming-ipo |
| `/api/live-ofs-past-issues` | upcoming-ipo |
| `/api/live-ofs-past-issues?index=GENERAL` | upcoming-ipo |
| `/api/live-ofs-past-issues?index=RETAIL` | upcoming-ipo |
| `/api/liveIppActive-issues` | upcoming-ipo |
| `/api/liveIppPast-issues` | upcoming-ipo |
| `/api/liveTenderActive-issues` | upcoming-ipo |
| `/api/liveTenderPast-issues` | upcoming-ipo |
| `/api/liveWatchRights-issues?index=activeIssues` | upcoming-ipo |
| `/api/liveWatchRights-issues?index=pastIssues` | upcoming-ipo |
| `/api/lwf-companylist` | upcoming-ipo |
| `/api/lwf-past-issues?` | upcoming-ipo |
| `/api/lwf?type=activeIssues` | upcoming-ipo |
| `/api/lwf?type=forthcoming` | upcoming-ipo |
| `/api/mfss-new-fund` | upcoming-ipo |
| `/api/mfss-new-fund?` | upcoming-ipo |
| `/api/mfss-other-data` | upcoming-ipo |
| `/api/mfss-securities?search=%QUERY` | upcoming-ipo |
| `/api/ncbgsec-pastissues?index=pastissues` | upcoming-ipo |
| `/api/ncbgsec-pastissues?index=pastissues&` | upcoming-ipo |
| `/api/new-listing-today-ipo?index=NewListing` | liveMarketNewListingToday |
| `/api/new-listing-today?index=ForthListing` | liveMarketNewListingToday |
| `/api/new-listing-today?index=RecentListing` | liveMarketNewListingToday |
| `/api/newlisting-ipo-timestamp` | liveMarketNewListingToday |
| `/api/noncompbid-issue?index=activeissues` | upcoming-ipo |
| `/api/noncompbid-issue?index=pastissues` | upcoming-ipo |
| `/api/public-past-issues` | upcoming-ipo |
| `/api/public-past-issues?` | upcoming-ipo |
| `/api/reits-current-issues` | upcoming-ipo |
| `/api/reits-past-issues` | upcoming-ipo |
| `/api/reits-past-issues?` | upcoming-ipo |
| `/api/special-preopen-listing` | liveMarketNewListingToday |
| `/api/zczp-active-issue` | upcoming-ipo |
| `/api/zczp-forthcoming` | upcoming-ipo |
| `/api/zczp-past-issue` | upcoming-ipo |
| `/api/zczp-past-issue?` | upcoming-ipo |
| `/api/zczppast-company-name` | upcoming-ipo |

### Currency / commodity / interest-rate / bonds / debt / SLB (45)
| Endpoint | Used by page script |
|---|---|
| `/api/commodity-futures` | commodity-derivatives,most-active-contracts |
| `/api/commodity-futures?limit=10` | market-snapshot-derivatives |
| `/api/commodity-futures?type=` | most-active-contracts |
| `/api/currency-derivatives?index=` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_call` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_call&limit=10` | market-snapshot-derivatives |
| `/api/currency-derivatives?index=most_act_cont` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_cont&limit=10` | market-snapshot-derivatives |
| `/api/currency-derivatives?index=most_act_cross` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_cross&limit=10` | market-snapshot-derivatives |
| `/api/currency-derivatives?index=most_act_futs` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_futs&limit=10` | market-snapshot-derivatives |
| `/api/currency-derivatives?index=most_act_oi&limit=10` | market-snapshot-derivatives,most-active-contracts |
| `/api/currency-derivatives?index=most_act_opt` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_opt&limit=10` | market-snapshot-derivatives |
| `/api/currency-derivatives?index=most_act_puts` | most-active-contracts |
| `/api/currency-derivatives?index=most_act_puts&limit=10` | market-snapshot-derivatives |
| `/api/debt-rfq` | debt-rfq |
| `/api/irf-derivatives?index=most_act` | most-active-contracts |
| `/api/irf-derivatives?index=most_act&type=` | most-active-contracts |
| `/api/liveBonds-traded-on-cm?type=` | bonds-traded |
| `/api/liveCorp-bonds?index=` | debt-corporate,debt-negotiated,debt-rfq |
| `/api/liveCorp-bonds?index=${corpBondIdx}&csv=true` | debt-corporate |
| `/api/liveCurrency-derivatives?index=live_market_currency_spread` | currency-derivatives |
| `/api/liveDebt-trade-repo?csv=true&index=` | debt-trade-repository |
| `/api/liveDebt-trade-repo?csv=true&selectValFormat=` | debt-trade-repository |
| `/api/liveDebt-trade-repo?index=` | debt-trade-repository |
| `/api/liveInterest-rate-future?index=` | bond-futures |
| `/api/liveInterest-rate-future?index=nbf&limit=10` | market-snapshot-derivatives |
| `/api/liveInterest-rate-future?index=refrates` | bond-futures |
| `/api/liveInterest-rate-future?index=spread` | bond-futures |
| `/api/negotiated-trade-details?isin=` | nse-min |
| `/api/online-trading-statistics-cd` | currency-derivatives |
| `/api/online-trading-statistics-cd?cross=true` | currency-derivatives |
| `/api/othermarketStatus?market=CMOT` | bonds-traded |
| `/api/othermarketStatus?market=NDM` | tri-party |
| `/api/price-watch-slb?series=` | liveMarketSLB |
| `/api/quote/suggest/equity/slb` | liveMarketSLB |
| `/api/refrates` | commodity-derivatives,currency-derivatives |
| `/api/refrates?index=commodityspotrates` | commodity-derivatives,option-chain-v3,option-chain |
| `/api/refrates?index=currencyspotrates` | currency-derivatives |
| `/api/trade-settlement` | debt-rfq |
| `/api/triParty` | tri-party |
| `/api/triParty?csv=true&selectValFormat=` | tri-party |
| `/api/tripartyRecData?token=` | tri-party |

### Reports / archives / circulars / market status (18)
| Endpoint | Used by page script |
|---|---|
| `/api/allMarketStatus` ✅ | all-reports |
| `/api/call-auction-timings` | liveMarketSCA |
| `/api/circulars` | quick-links |
| `/api/daily-reports?key=` | all-reports |
| `/api/getNotes20?url=/facts-and-figures-` | facts-n-figures |
| `/api/getNotes20?url=equity-derivatives-watch` | equityDerivatives |
| `/api/historical-spot-price-master` | asm |
| `/api/historicalOR/SASeries` | security-wise-archives |
| `/api/historicalOR/generateSecurityWiseHistoricalData` | security-wise-archives |
| `/api/latest-circular` | quick-links |
| `/api/live-watch-call-auction` | liveMarketSCA |
| `/api/live-watch-call-auction?csv=true&selectValFormat=` | liveMarketSCA |
| `/api/merged-daily-reports?key=` | quick-links |
| `/api/monthly-reports?key=` | all-reports |
| `/api/regulatorymodulestatus` | corporate-filings,liveMarketSCA |
| `/api/reports?archives=` | quick-links |
| `/api/syncDailyReport?files=` | quick-links |
| `/api/zipem?fileURLs=` | quick-links |

### Other (2)
| Endpoint | Used by page script |
|---|---|
| `/api/liveCurrency-derivatives?csv=true&index=` | currency-derivatives |
| `/api/liveCurrency-derivatives?index=` | currency-derivatives |

