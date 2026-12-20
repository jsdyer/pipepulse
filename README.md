# Pipe Pulse

Compare monthly historical Canadian oil pipeline records from the Canada Energy Regulator (CER). The initial catalogue includes Trans Mountain’s Burnaby, Sumas and Westridge reporting points, its separate system capacity record, and Keystone’s Haskett, Manitoba reporting point.

[Open Pipe Pulse](https://coolcode.ca/pipepulse/) · [Compare pipeline, ship and rail exports](https://coolcode.ca/pipepulse/oil-by-rail/) · [September 2026 Trans Mountain deliveries](https://coolcode.ca/pipepulse/trans-mountain-deliveries/) · [Official dataset and data dictionaries](https://open.canada.ca/data/en/dataset/dc343c43-a592-4a27-8ee7-c77df56afb34)

<!-- coolcode:guide -->
Start with 100 exported barrels. Highlight rail, ship or pipeline to see how the national mix changed in three selected years. Open a September to compare all Canadian rail exports with one Keystone crossing in Manitoba. For other months, use the pipeline explorer to inspect flows, capacity and individual product rows.
<!-- /coolcode:guide -->

## National exports and one border crossing

The illustrated comparison uses selected printed figures from the Canada Energy Regulator. Each annual grid uses a separate national denominator. [Canada’s Pipeline System 2026, figure 5](https://www.cer-rec.gc.ca/en/data-analysis/facilities-we-regulate/canadas-pipeline-system/2026/crude-oil/) supplies rounded export shares for 2021 and 2025. The [annual trade summary, figure 2](https://cer-rec.gc.ca/en/data-analysis/energy-markets/market-snapshots/2025/market-snapshot-annual-trade-summary-crude-oil.html) supplies 2024. A barrel delivered by pipeline to a marine terminal can leave by ship.

The September comparison reads the published cubic metres per day and barrels per day from selected September rows of the [CER rail table](https://www.cer-rec.gc.ca/en/data-analysis/energy-commodities/crude-oil-petroleum-products/statistics/canadian-crude-oil-exports-rail-monthly-data.html). These are Canadian export rates. They cannot isolate traffic serving an individual province, destination or domestic refinery. At build time each September is paired with southbound exports at Haskett from the latest retained Keystone edition. The chart requires both domestic heavy and light throughput and multiplies their sum by 1,000 to put both series in m³/day. A missing, duplicate or inconsistent component leaves a gap. A ratio compares the size of those flows. It cannot give a national share or establish why transport changed.

## Read a result

The date is the observation month. The source reports monthly average rates in thousands of cubic metres per day. The two readings default to the last month in the range. Choose another month with the chart, month selector or arrow buttons. The chart shows the corresponding block of up to twelve months, counted back from the end of the range. The link to the table jumps to both highlighted rows for that month. The comparison link retains a non-default month as `month=YYYY-MM`. The table and source-row export still cover the entire date range. An em dash indicates a figure unavailable for that scope, including a month without source rows. No interpolation or zero-filling is performed. Displayed rates and percentages are rounded to two decimal places.

The all-products view first uses reported total throughput when supplied. Otherwise, it can add a complete set of disjoint configured products reported once each for the same point, direction, trade and month. If coverage is incomplete or has multiple flows, the aggregate stays blank and the original rows remain available to inspect or download. For Trans Mountain, the three delivery points have product-level throughput and a separate system-level row provides available capacity. The explorer keeps these scopes apart.

At Keystone’s Haskett point, the monthly product breakdown uses domestic heavy and domestic light. The available capacity repeats on product rows. Pipe Pulse uses the capacity on the explicit point-wide total row once. When all products and a positive matching denominator are present, utilization equals 100 × total throughput / available capacity. A single product is never labelled as having its own capacity. Nameplate capacity and available capacity are distinct source columns. A missing nameplate value stays blank in CSV exports. A point may change products or coverage over time.

The browser downloads normalized, locally hosted data. Exported CSV includes the selected source, month, full point name, direction, trade, source product and reported measures without display rounding. Rows from different points are kept separate. The public CSV files contain the complete provider schema. Shared URLs refer to a specific retained edition; the interface identifies a fallback when that edition is no longer hosted. No visitor-selected filters are sent to CER.

## Coverage and source

- [Trans Mountain CSV](https://www.cer-rec.gc.ca/open/energy/throughput-capacity/trans-mountain-throughput-and-capacity.csv).
- [Keystone CSV](https://www.cer-rec.gc.ca/open/energy/throughput-capacity/keystone-throughput-and-capacity.csv).
- [CER overview](https://www.cer-rec.gc.ca/en/data-analysis/facilities-we-regulate/look-pipeline-flow-capacity/) and [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).

The initial two-source capture covers January 2006 through September 2026 for Trans Mountain and July 2010 through September 2026 for Keystone. CER publishes quarterly updates to these historical monthly oil measurements. The displayed observation period, capture timestamp and last successful source check mean different things. Pipe Pulse publishes selected historical measures and carries no live operating or route map data.

## Expand or customize

For the fixed national examples, edit `web/export-examples.json`. Keep years distinct and ascending. Add a source URL and label for each new report and use its published whole percentages only when they sum to 100. Add September examples using both daily rate columns as published. Review the edition label, review date, introductory copy, worked comparisons and page description together. Rebuild and publish the change on main. The weekly CSV check does not refresh these editorial examples. No export collector or additional watchdog target is required.

For the monthly pipeline explorer, edit `web/config.json`. A source needs a unique ID, display name and a slug that resolves to an official CER oil pipeline CSV in the same directory and schema. For example, the separately catalogued `trans-northern` file can be added as a source after verifying its units and categories. Start with empty `products` and `utilizationPoints` until the appropriate total and capacity scope are verified. The selectors discover every point and product actually present in an edition. Update `defaultPoints` to change the starting comparison. Keep the study’s fixed September 2026 month in agreement with its text and metadata when editing it.

The build reads the latest capture for each dataset’s dates and download URL. Before adding an entry to `VERIFIED_RESOURCES` in `scripts/build.py`, match the exact CSV URL and check its licence in the [federal catalogue](https://open.canada.ca/data/en/dataset/dc343c43-a592-4a27-8ee7-c77df56afb34). The build omits the licence from structured data for unverified files.

Run `python3 scripts/refresh.py` to download all configured CSVs. If any file is invalid, the published index remains intact. Each changed collection of files and source settings receives a SHA-keyed gzip JSON file with the source URLs, raw CSV SHA-256 digests, coverage and numeric fields. An unchanged source check updates only the check timestamp. The site retains eight editions by default; the `historyLimit` accepts 2–100. Older snapshots remain in Git history. Missing rows and additional products from a different capture stay specific to their edition.

## Test, publish and refresh

Run the following from the repository root.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 tests/browser_smoke.py
```

The browser check uses Playwright Chromium; to use an existing binary, set `CHROMIUM_PATH`. The static build uses the retained edition and requires no network. Pages builds and tests changes to main and publishes the application and worked comparison. To deploy a source/configuration change, validate the changes and capture together, commit and push to main, or dispatch **Pipe Pulse · Refresh CER CSVs** after the configuration has been published.

The collector runs Tuesdays at 09:41 UTC, on manual dispatch and after changes to its configuration, collector or workflow reach main. It validates both files before changing the index and commits successful checks to main. Completion triggers the Pages workflow. A separate allowlisted guard runs Wednesdays at 11:32 UTC and can re-enable a workflow disabled for inactivity. Actual freshness appears in `/pipepulse/data/index.json` at `checkedAt`. A delayed workflow leaves the previous checked edition in place.
