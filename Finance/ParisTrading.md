**Library installation**

Install all required packages so the notebook runs end to end without dependency surprises. We use pip to pull market data, statistical tests, and plotting tools in one step.

[![Interfaz de usuario gráfica, Texto, Aplicación  El contenido generado por IA puede ser incorrecto.](data:image/png;base64...)](https://substackcdn.com/image/fetch/%24s_%212ZIS%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/e3d5cb02-188c-4e16-bd4c-ca8d905382b4_1360x416.png%22%20%5Ct%20%22_blank)

Installing dependencies up front makes notebooks reproducible and reduces time lost to environment drift. statsmodels provides the Engle–Granger cointegration test we rely on, yfinance supplies prices, and matplotlib/seaborn handle visualization. With these in place, we can focus on the cointegration workflow instead of tooling issues.

**Imports and setup**

We import matplotlib and seaborn for plotting, numpy for numerical arrays, and pandas for time series data handling. We use yfinance to download historical prices and statsmodels.tsa.stattools.coint to run the Engle–Granger cointegration test.

[![Texto  El contenido generado por IA puede ser incorrecto.](data:image/png;base64...)](https://substackcdn.com/image/fetch/%24s_%21eD3A%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/8f069c71-cb1d-4909-a238-f8520c9b63e9_1360x566.png%22%20%5Ct%20%22_blank)

These are standard, well-supported libraries for quant research, which keeps our code concise and readable. The coint function gives us a direct statistical test for a stationary spread, which is the point of this workflow. Keeping imports minimal and purpose-driven helps beginners see which tools matter at each step.

**Download market data for theme universe**

Pull a theme-linked renewable energy universe and a training window of daily closes from yfinance, then align dates by dropping missing values.

[![Una captura de pantalla de una computadora  El contenido generado por IA puede ser incorrecto.](data:image/jpeg;base64...)](https://substackcdn.com/image/fetch/%24s_%21oVmd%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/b79487d6-25a1-4692-a73c-6b6e5b2934a9_1360x1198.png%22%20%5Ct%20%22_blank)

Working within a coherent theme (renewables) raises the odds of stable relationships without relying on raw correlation. For production, prefer adjusted prices and log transforms to handle splits and dividends consistently; the post’s workflow assumes that. We keep the window short here for a quick demo, but you’d retest across rolling windows or monthly updates to avoid stale conclusions.

**Run cointegration scan and select pair**

Run Engle–Granger cointegration tests across all unique pairs, store scores and p-values, and collect pairs that pass a loose 10% level for initial screening.

[![Texto  El contenido generado por IA puede ser incorrecto.](data:image/jpeg;base64...)](https://substackcdn.com/image/fetch/%24s_%21GevO%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/97792bfc-bce6-4648-a21b-b5c63c6e28ab_1360x752.png%22%20%5Ct%20%22_blank)

A permissive threshold helps us find candidates, not trades. Because multiple testing inflates false positives, we treat this as a shortlist to retest on new data rather than a signal. The bigger lesson is we screen for a stationary spread instead of trusting correlation that often shifts with regime.

Pick the most significant pair by the lowest p-value, extract the two series, and print the result for reference.

[![Texto  El contenido generado por IA puede ser incorrecto.](data:image/jpeg;base64...)](https://substackcdn.com/image/fetch/%24s_%21ZlI5%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/f09d6f8e-0ca6-441f-8d17-aea7c4a634d5_1360x826.png%22%20%5Ct%20%22_blank)

Selecting the minimum p-value pair gives us the strongest statistical candidate in-sample, which we can monitor going forward. In a robust workflow we’d estimate the hedge ratio via a regression (S1 ~ beta\*S2) and validate on a rolling or out-of-sample window. Treat this as a starting point for a watchlist you re-check periodically.

**Build spread and visualize signals**

Build a simple 1:1 spread and compute a 21-day rolling z-score to standardize deviations the way many pairs traders frame entries and exits.

[![Texto  El contenido generado por IA puede ser incorrecto.](data:image/jpeg;base64...)](https://substackcdn.com/image/fetch/%24s_%21BgQa%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/65917846-f8df-4f38-88bf-0ea3dc059300_1360x528.png%22%20%5Ct%20%22_blank)

Standardizing with a rolling window uses only past data (min\_periods prevents lookahead), and 21 days approximates a trading month. A proper hedge ratio often improves stationarity, but this 1:1 view shows the mechanics cleanly for learning. If you later switch to adjusted log prices, you’ll usually get a cleaner, more stable spread.

Plot a p-value heatmap that hides the lower triangle and any non-significant pairs so we can quickly see where cointegration evidence clusters.

[![Texto  El contenido generado por IA puede ser incorrecto.](data:image/png;base64...)](https://substackcdn.com/image/fetch/%24s_%217emt%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/64e12c4b-456d-4ee3-9880-dce5db650cc4_1360x1050.png%22%20%5Ct%20%22_blank)

The result is something that looks like this.

[![Interfaz de usuario gráfica  El contenido generado por IA puede ser incorrecto.](data:image/jpeg;base64...)](https://substackcdn.com/image/fetch/%24s_%21AZhO%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/b5012eaf-ee7e-4b25-aca4-1078663a42ea_735x589.png%22%20%5Ct%20%22_blank)

Heatmaps help us triage a universe fast and keep a concise watchlist instead of overfitting everything that “looks” aligned. Remember this is an evidence map, not a trading signal; we still retest stability over time and account for costs and borrow. Keeping the focus on cointegration avoids the correlation trap the post warns about.

Visualize the spread and its z-score so we can judge whether extremes align with plausible entries and mean reversion toward zero.

[![Texto  El contenido generado por IA puede ser incorrecto.](data:image/png;base64...)](https://substackcdn.com/image/fetch/%24s_%21H6ZO%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/ac9c66d5-147d-4a78-8b7d-d81124f4be9c_1360x1534.png%22%20%5Ct%20%22_blank)

The result looks something like this:

[![Gráfico  El contenido generado por IA puede ser incorrecto.](data:image/png;base64...)](https://substackcdn.com/image/fetch/%24s_%21M8xz%21%2Cf_auto%2Cq_auto%3Agood%2Cfl_progressive%3Asteep/https%3A//substack-post-media.s3.amazonaws.com/public/images/7fc05d38-f023-4e4c-8868-151845c77c4c_1390x789.png%22%20%5Ct%20%22_blank)

Lines at ±1 are illustrative thresholds; your entries and exits should be tuned and validated out-of-sample, with time stops and cost assumptions. The suptitle is hard-coded and may not match the selected pair, but the plot still demonstrates how standardized spread extremes set clear actions. This closes the loop from screening to a testable, rules-based reversion setup.