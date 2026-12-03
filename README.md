# Pipe Pulse

Compare monthly historical Canadian oil pipeline records from the Canada Energy Regulator (CER). The initial catalogue includes Trans Mountain’s Burnaby, Sumas and Westridge reporting points, its separate system capacity record, and Keystone’s Haskett, Manitoba reporting point.

[Open Pipe Pulse](https://coolcode.ca/pipepulse/) · [September 2026 Trans Mountain deliveries](https://coolcode.ca/pipepulse/trans-mountain-deliveries/) · [Official dataset and data dictionaries](https://open.canada.ca/data/en/dataset/dc343c43-a592-4a27-8ee7-c77df56afb34)

<!-- coolcode:guide -->
Choose two reporting points and compare the same month and product. September 2026 has a reported zero for Burnaby heavy oil and a missing refined-product row at Sumas. Keystone utilization uses a complete point-wide flow and a single reported available capacity. Download the matching source rows or select a retained edition to revisit a comparison.
<!-- /coolcode:guide -->

## Read a result

The date is the observation month. The source reports monthly average rates in thousands of cubic metres per day. The cards use the last selected month, the chart shows up to twelve months, and the table covers every calendar month in the selected interval. An em dash indicates a figure unavailable for that scope, including a month without source rows. No interpolation or zero-filling is performed. Displayed rates and percentages are rounded to two decimal places.

The all-products view first uses reported total throughput when supplied. Otherwise, it can add a complete set of disjoint configured products reported once each for the same point, direction, trade and month. If coverage is incomplete or has multiple flows, the aggregate stays blank and the original rows remain available to inspect or download. For Trans Mountain, the three delivery points have product-level throughput and a separate system-level row provides available capacity. The explorer keeps these scopes apart.

At Keystone’s Haskett point, the monthly product breakdown uses domestic heavy and domestic light. The available capacity repeats on product rows. Pipe Pulse uses the capacity on the explicit point-wide total row once. When all products and a positive matching denominator are present, utilization equals 100 × total throughput / available capacity. A single product is never labelled as having its own capacity. Nameplate capacity and available capacity are distinct source columns. A missing nameplate value stays blank in CSV exports. A point may change products or coverage over time.

The browser downloads normalized, locally hosted data. Exported CSV includes the selected source, month, full point name, direction, trade, source product and reported measures without display rounding. Rows from different points are kept separate. The public CSV files contain the complete provider schema. Shared URLs refer to a specific retained edition; the interface identifies a fallback when that edition is no longer hosted. No visitor-selected filters are sent to CER.

## Coverage and source

- [Trans Mountain CSV](https://www.cer-rec.gc.ca/open/energy/throughput-capacity/trans-mountain-throughput-and-capacity.csv).
- [Keystone CSV](https://www.cer-rec.gc.ca/open/energy/throughput-capacity/keystone-throughput-and-capacity.csv).
- [CER overview](https://www.cer-rec.gc.ca/en/data-analysis/facilities-we-regulate/look-pipeline-flow-capacity/) and [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).

The initial two-source capture covers January 2006 through September 2026 for Trans Mountain and July 2010 through September 2026 for Keystone. CER publishes quarterly updates to these historical monthly oil measurements. The displayed observation period, capture timestamp and last successful source check mean different things. Pipe Pulse publishes selected historical measures and carries no live operating or route map data.

## Expand or customize

Edit `web/config.json`. A source needs a unique ID, display name and a slug that resolves to an official CER oil pipeline CSV in the same directory and schema. For example, the separately catalogued `trans-northern` file can be added as a source after verifying its units and categories. Start with empty `products` and `utilizationPoints` until the appropriate total and capacity scope are verified. The selectors discover every point and product actually present in an edition. Update `defaultPoints` to change the starting comparison. Keep the study’s fixed September 2026 month in agreement with its text and metadata when editing it.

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
