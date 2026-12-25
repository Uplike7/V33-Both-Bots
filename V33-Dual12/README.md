# V33 | Independent backtest package

The folder name and bot.json identify this strategy. Extract the ZIP fully and open a terminal in the folder containing run.py. Use Python 3.11 or 3.12. No compiler, API key, broker connection or internet access is needed after installing dependencies.

    python -m pip install -r requirements.txt
    python run.py --check

This replays all three scenarios from raw candles and checks every trade against the original V33 ledger. A successful run prints PASS three times. The audit files are read only after each replay, only with --check. To run from quotes with no reference comparison, use python run.py. Results go to results/standard, results/triple and results/joint. Re-running a scenario replaces its local result files.

    python run.py --scenario standard --start 2016-09-19 --end 2026-12-18 --cad 2000
    python run.py --scenario triple --start 2022-01-01 --cad 2000

To test both bots, run each ZIP in its own folder. Each has CA$2,000 starting equity by default. Do not add the results together as if the capital were shared. This is an offline strategy implementation with no order routing. It is not a NinjaTrader or MetaTrader plug-in.

## Suggested independent review for Muse

1. Keep the strategy frozen. Run the three scenarios and reconcile realized results, number of orders, stops, CAD conversion, margin use and maximum drawdown. The reference balances are in bot.json. Verify a few trades directly against candles, including gaps through a stop.
2. Review signals.py for time alignment, exclusions and warm-up. Verify that all sizing decisions in strategy.py use only completed bars and the entry quote. For a blind check temporarily remove audit/ and use run.py without --check.
3. Test different starting dates and realistic execution delays. Investigate sensitivity to the opening bar, early closes, conversion fees and news calendars. Check the May 4, 2022 missing 15:30 Toronto bar, which occurs after the modeled positions had already closed. The trend history omits that close.
4. Report disagreements with dates and inputs. Treat the full archive as previously explored. Reserve any newly collected data for independent validation.

## Rules and conventions

signals.py builds Nasdaq momentum and S&P signals from a completed 09:30–10:00 Toronto opening bar and prior history. A separate S&P continuation signal can enter at 11:00 when there is no primary signal. execution.py models side-specific quotes, initial stops, trailing stops decided at completed closes and flat positions by 15:30. Bar 0 starts at 09:30. Data files are gzip CSV without headers in UTC with timestamp followed by bid OHLC and ask OHLC. The clock and calendar are part of this archived research window. Replacing data with a different period also requires updating calendar coverage and date bounds.

HalfPlus30 scales back as drawdown from a prior close grows and enters defense at 10%. Dual12 enters defense at 8% drawdown with prior annualized Nasdaq volatility at least 25%. Both halve positions with less than 1% prior planned risk and may boost them by 25% for a qualifying wick. Estimated friction above 4% of stop distance gradually reduces size to half by 8%. Both retain the original planned risk and margin ceilings of 4.8% and 80%. Quantities round down to 0.01 unit increments. A reference account tracks the original stops for the defense check. USD gains and losses use hourly USD/CAD midpoint with a 1% deduction on absolute converted P&L. No withdrawals, deposits or tax.

Standard costs use archived spreads, assumed 12% margin and adverse slippage per fill of 0.5 Nasdaq or 0.1 S&P points. Triple multiplies that slippage by three. Joint also widens quotes, delays entry one half hour and uses assumed 20% margin. Friction estimates are frozen at the original entry quote for all scenarios. Historical margin schedules, broker liquidation, actual fills and market depth are unverified.

Daily CSV ratios are decimals. The summary reports percentages. maxDDpct tracks a previous high using sole open-position extremes and otherwise closes or fills. Within-day and within-month drawdowns conservatively order each bar's high before its low. Half-hour data cannot determine actual intrabar sequence. Matching the archived backtest checks implementation consistency only. It does not establish future performance.
