# Virginia Grid Intelligence Platform: Planning

A data pipeline that collects electricity and weather data for Dominion's part of the grid and the wider PJM grid, checks it, studies how demand is changing, and shows it on a public website.

**Status:** planning. Nothing is built yet.

**Service limits and prices last checked:** December 26, 2026. They can change.

## 1. Purpose

EIA reports that the Dominion zone has the world's largest concentration of data centers, and that its 2025 summer peak was [23% higher than in 2019](https://www.eia.gov/todayinenergy/detail.php?id=67664).

The project has three parts:

1. **A reliable data platform** that collects, checks and records what changes.
2. **An investigation of demand growth** in the Dominion zone.
3. **A checked AI feature** built on IBM Granite.

It answers four questions:

1. How has demand in the Dominion zone changed since 2019, compared with other PJM zones?
2. How much of that change does weather explain?
3. How good is PJM's day-ahead forecast, and how close can a simple model get?
4. How far can the data be trusted? What arrives late, what gets revised, what is missing?

It is a portfolio project, not an official or operational tool.

**Terms**

- **PJM** coordinates the power grid across all or part of 13 states and Washington, D.C.
- **DOM zone** is PJM's zone for Dominion's area, in Virginia and North Carolina. It is not all of Virginia. Much of Southwest Virginia, for example, is served by Appalachian Power, which is in PJM's AEP zone.

## 2. Priorities

| Level | What | Rule |
|---|---|---|
| **Must** | Thin slice, hourly collection, history load, star schema and tests, revision tracker, data health, demand growth analysis, website, CI/CD, README | The project is not finished without these |
| **Should** | Forecast, unusual days, Granite daily briefing, Terraform, incident report, one benchmark, memo and video | Start once the Must list works |
| **Could** | Granite on alert text, Docling on the PJM report, Power BI, second benchmark | Only if time is left |

**Left out on purpose**

| Not building | Why |
|---|---|
| Electricity price data | PJM's Data Miner terms stop non-members republishing its data, and prices are a second subject |
| "What if" scenario sliders | Mostly simple arithmetic, and a tree model cannot be trusted beyond temperatures it has seen |
| Isolation Forest | No labeled events to judge it against |
| Airflow, Kafka, Spark, a second cloud | The data is small; a timer and a warehouse are enough |
| Kubernetes in production | One small daily job does not justify a cluster. It runs on a laptop only, to learn how it works |
| Chatbot, deep learning forecasts | No clear problem for them to solve here |

## 3. System design

### Requirements

**What it does**

| Requirement | Level |
|---|---|
| Collects demand, generation, forecast, weather and alerts every hour | Must |
| Keeps every reply and records each change to a value | Must |
| Shows DOM zone demand growth beside other PJM zones | Must |
| Shows how complete and how old the data is | Must |
| Lets a visitor pick dates and download a CSV file | Must |
| Compares PJM's forecast, our model and a simple guess | Should |
| Writes a checked daily summary | Should |

**How well it does it** (targets, to be measured once built)

| Quality | Target |
|---|---|
| Freshness | PJM demand on the website is normally no more than about a day behind. Zone demand can be 1 to 30 days late at the source |
| Availability | One link, no sign-in, and the site stays up if the pipeline stops |
| Speed | A page appears within 3 seconds on an ordinary connection |
| Screens | Readable on a phone and a laptop |
| Correctness | New results are published only if the tests pass |
| Recovery | A failed collection run sends an email, and later runs refill recent hours |
| Cost | Stays within free tiers and trial credits |
| Security | No keys in the code, the saved files or the website |

### Architecture

![Architecture diagram: public data goes through AWS Lambda into S3, then Snowflake and dbt, then result files and a five-page website on GitHub Pages](planning-diagram.png)

**How the data moves**

1. Every hour, a Python function on AWS Lambda asks EIA, Open-Meteo and the National Weather Service for data.
2. It saves each reply to Amazon S3 as received, plus a short log of the run.
3. Once a day, GitHub Actions loads new files into Snowflake. dbt cleans, joins and tests them.
4. The same job saves small result files in the GitHub repo and publishes the website. Once built, the Granite briefing is written here too.
5. The website's pages read those files in the visitor's browser, so the site still opens after the free trials end.

Data is **collected hourly** and the website is **refreshed daily**.

### What each part hands to the next

| From and to | What is passed | Rule |
|---|---|---|
| Sources to Lambda | JSON over HTTPS | EIA arrives in pages of up to 5,000 rows |
| Lambda to S3 | One compressed file per reply, holding the reply, the fetch time and the request; plus a run log | Never edited after saving. The EIA key is stripped out first if a reply repeats it |
| S3 to Snowflake | New files, loaded with `COPY INTO` | Loading a file twice changes nothing |
| Snowflake to model and back | The model reads `marts` and writes to `ml_outputs` | Every prediction records its model and run time |
| Snowflake to website | JSON files for charts and CSV files for download, each saying when it was made and how far the data goes | Written only after the tests pass |
| Daily job to GitHub Pages | The pages and the result files | The daily job publishes the site itself, because a commit made with its built-in token does not start another workflow |

### CI/CD

GitHub Actions runs three workflows.

| Workflow | Runs when | What it does |
|---|---|---|
| Check (CI) | A pull request is opened or updated | Checks style and scans for keys; runs the Python and React tests; builds the website; builds and tests the dbt models in a separate CI schema |
| Deploy (CD) | A change is merged to `main` | Runs the checks again, then deploys the Lambda and publishes the website with the latest saved result files |
| Daily data | Once a day, or by hand | Loads new files, runs dbt and its tests, saves the result files, then builds and publishes the website |

- `main` is protected: a change cannot be merged until the checks pass.
- The daily job saves result files to a separate `data` branch, because that protection would block it from committing to `main`. Both publishing workflows read the files from there.
- A failed check or test stops the workflow, so the live site keeps its last good version.
- Only one website publish runs at a time, so the deploy and daily jobs cannot overwrite each other.
- Only workflows on `main` can deploy to AWS.
- To undo a bad release, revert the change on `main`; that deploys the earlier version again.

### Trade-offs

| Choice | Instead of | Why | What we give up |
|---|---|---|---|
| A static website | Streamlit | Does not fall asleep, and the design is ours | More front-end code to write |
| Result files | An API server | Data changes once a day; nothing extra to run or pay for | Visitors can only explore what the files hold |
| React with Vite | Plain HTML and JavaScript | The menu, charts and filters are written once and reused on all five pages | A build step and more packages to keep up to date |
| A timer (EventBridge) | Airflow | One collection job does not justify a server | No visual run graph |
| Hourly batches | Streaming with Kafka | The main data is hourly | Not real time |
| Snowflake | A free local database | A common cloud warehouse, worth showing | The trial ends, so the numbers stop updating |

## 4. Tech stack

| Job | Tool | Why |
|---|---|---|
| Languages | Python 3.12, SQL, JavaScript | Collection and models in Python, transformation in SQL, website in JavaScript (React) |
| Packages | uv with dependency groups | Keeps the Lambda package small and tool versions locked |
| Code quality | ruff, sqlfluff, ESLint, pre-commit, gitleaks | Catches style errors and leaked keys before a commit |
| Scheduled collection | AWS Lambda, Amazon EventBridge | Runs every hour with no server and no laptop left on |
| Raw storage | Amazon S3 | Cheap place to keep every reply |
| Keys | AWS SSM Parameter Store, GitHub Actions secrets | Keeps keys out of the code |
| Data warehouse | Snowflake | Cloud warehouse that data engineering postings often name |
| Transform, test, document | dbt Core 1.x with dbt-snowflake | Tests, lineage and a data dictionary in one tool |
| Automation and CI/CD | GitHub Actions, pytest, Vitest | Tests each change, deploys the Lambda and website, runs the daily job |
| Packaging the daily job | Docker | The job runs the same way on a laptop and in GitHub Actions |
| Learning | Kubernetes in Docker Desktop | Runs the same Docker image on a schedule, at no cost |
| Monitoring | Amazon CloudWatch and SNS | Email when a collection run fails |
| Infrastructure as code | Terraform | The AWS setup is written down and repeatable. Terraform is now an [IBM product](https://newsroom.ibm.com/2025-02-27-ibm-completes-acquisition-of-hashicorp,-creates-comprehensive,-end-to-end-hybrid-cloud-platform) |
| Forecasting | scikit-learn | A standard model is enough |
| Generative AI | IBM Granite 4.1 (3B) through Ollama | Free to run |
| PDF reading | Docling | Turns report tables into data |
| Website | React, Vite, React Router, Recharts | Reusable parts, five pages, charts, and no server |
| Website hosting | GitHub Pages | One free public link that does not fall asleep |
| Extra | Power BI Desktop | A second view, if time allows |

**Two details**

- uv locks all groups together by default. If two groups need clashing versions (dbt and Docling, say), declare them as conflicting or give one its own environment.
- A secret scanner may not notice a plain API key or email address. Add custom rules, test them with a fake value, and keep GitHub's push protection on.

## 5. Data sources

| Source | What we take | How fresh (typical) | Watch out for |
|---|---|---|---|
| EIA API v2 (free key) | PJM demand, day-ahead forecast, total generation and fuel mix; demand for every PJM zone | PJM demand: about 1 hour. Today's forecast and yesterday's fuel mix: by 11 a.m. Eastern. Zone demand: **1 to 30 days late** | Fuel mix and forecast are for all of PJM, not one zone |
| Open-Meteo | Past weather, forecasts and older forecasts for several cities | Hourly | Free for non-commercial use; credit must be shown |
| National Weather Service | Alerts for Virginia and North Carolina | Live | Serves only the past 7 days; requests must identify the app |
| PJM Load Forecast Report (PDF) | Long-term peak forecasts for the DOM zone | Yearly | A long-range outlook, not a day-ahead forecast |

- **Weather cities:** Northern Virginia, Richmond and Norfolk for the DOM zone. Add cities such as Chicago, Columbus, Pittsburgh, Philadelphia, Newark and Baltimore for PJM.
- **History:** load demand and weather from 2019 once, at the start.
- **Alerts:** they carry county codes (the `SAME` field), whether issued by county or by forecast zone. Filter on those codes with a DOM county list, labeled approximate. Do not match on county names.

## 6. Data model

**Layers**

| Layer | One row is | Identified by |
|---|---|---|
| S3 `raw/source/dataset/date/` | One reply, unchanged, compressed | File name with fetch time and run id |
| Snowflake `raw` | One file's reply | File name |
| `staging` | One value as fetched | Hour, area, measure, fuel type, fetch time |
| `history` | One value each time it **changes** | Hour, area, measure, fuel type, fetch time |
| `marts` | The latest value | Hour, area, measure, fuel type |
| `ml_outputs` | One prediction | Hour, area, model, run time |
| `ops` | One source in one run | Run id, source |

- **Hour** means the UTC time at which the hour ends. Fuel type is `ALL` where it does not apply.
- `history` powers the revision tracker. Raw already keeps every fetch, so history stores only changes.
- The model writes to `ml_outputs`, which dbt reads as a source. That keeps predictions in the lineage and under test.
- Development and production use separate schemas. CI never writes to production.

**Star schema in `marts`**

| Fact table | One row per | Joins to |
|---|---|---|
| `fct_demand` | Hour and area | `dim_datetime`, `dim_region` |
| `fct_generation` | Hour and fuel type | `dim_datetime`, `dim_fuel_type` |
| `fct_forecast` | Hour, area and forecaster (PJM, our model, simple guess) | `dim_datetime`, `dim_region`, `dim_model` |
| `fct_weather` | Hour and city | `dim_datetime`, `dim_location` |

- A quality flag is a column, not its own table.
- Snowflake's standard tables do not enforce foreign keys, so dbt `relationships` tests do it.
- Publish the dbt documentation on the same site, under `/dbt/`, since a repository gets one Pages site.

## 7. Keeping the data accurate

**Rules**

- Raw files are never edited. Each one records when it was fetched and what was asked for.
- Hourly runs ask again for the last 3 days. One run a day asks for the last 35, which covers late zone data. Corrections older than that are not caught, which is a known limit.
- The newest version wins. Loading a file twice changes nothing.
- Times are stored in UTC and shown in Eastern. A UTC day always has 24 hours; an Eastern day has 23 or 25 when the clocks change.
- EIA's value covers the whole hour, while a weather temperature is a reading at one moment. Each demand hour gets the average of the temperatures at its start and end.
- EIA sends at most 5,000 rows per request, so large pulls are fetched in pages. If rows received do not match the total EIA reports, the run fails.
- One source failing does not stop the others, but the run is still marked as failed.

**Tests**

| Test | Rule |
|---|---|
| Complete | 24 rows per series per UTC day, checked only for days old enough to be complete |
| Unique | No repeated hour, area, measure and fuel type in `marts` |
| Sensible | Demand is above zero. Odd values are flagged, not deleted. Some fuel values, such as storage, can rightly be negative |
| Adds up | Fuel types sum to total generation, within a stated tolerance |
| Matches source | Daily totals agree with EIA's daily totals for the same time zone |

**Cross-checks against outside numbers**

The tests above catch broken data. These checks catch data that looks fine but is wrong.

| Check | Compare our result with | Pass if |
|---|---|---|
| Collection | EIA's downloadable six-month CSV files, for sample weeks | Same values, apart from hours EIA has since revised |
| Calculation | The same totals worked out a second way, in Python instead of SQL | Same values, apart from rounding |
| Known answers | EIA's published DOM zone peaks: 23,905 MW in summer 2025 (23% above 2019) and 25,413 MW in winter 2025-26 | Within 1% |
| Outside source | Dominion's own monthly peak file: 23,825.654 MW on June 24, 2025, hour ending 6 p.m. | Within 1%, and the same day and hour |
| Weather | Airport weather station readings for a sample of days | Average gap under about 3°F |
| Forecast | PJM's forecast and a simple guess, on days the model has not seen | Reported as it is, win or lose |
| Website | Ten numbers on the pages, looked up in Snowflake | Same values |

- The two published 2025 summer peaks differ from each other by 0.3%, so a small gap is normal and an exact match is not expected.
- EIA's DOM zone data comes from PJM. Matching EIA shows that our processing is right, not that the original meter readings are.
- The limits are starting points. If a check fails, find the reason before changing the limit, and write it down.
- Run every check after the history load and again before sharing the link. The collection and calculation checks also run monthly.
- The Data health page shows the latest result of each check.

**Revision tracker, with made-up numbers:** demand for Monday 3 p.m. first arrives as 98,400 MWh. The next morning EIA shows 99,100 MWh. Both are kept. The website uses 99,100 and records one revision of +0.7%.

## 8. Analysis

### Demand growth

| Measure | How it is worked out |
|---|---|
| Peak | Highest hour of the year |
| Base load | The level demand stays above 95% of the time. One bad value cannot move it much |
| Overnight demand | Average from midnight to 5 a.m. Eastern |
| Load factor | Average divided by peak. Made-up example: 15,000 / 20,000 = 75% |
| Growth | Change from one full year to the next |
| Weather-adjusted growth | Learn how 2019 demand depended on temperature, apply that to later weather, and compare with what really happened |

- Run all but the weather-adjusted measure for every PJM zone, so the DOM zone has something to be compared with.
- If overnight and base load grow faster than in other zones, that **fits** the data center story. These totals cannot **prove** the cause, other zones may be gaining data centers too, and the website will say so.

### Forecast

- **Two models:** one for PJM and one for the DOM zone (gradient-boosted trees).
- **Inputs:** temperature, hour, weekday, holiday, month and earlier demand.
- **Testing:** train on the past, forecast the next month, move forward and repeat, starting in 2024.
- **No peeking:** when testing, each hour uses only what was known 24 hours earlier, including the weather *forecast* from then.
- **Score:** mean absolute percentage error (the average size of the miss, in percent).
- **PJM model:** compared with PJM's forecast and a simple guess (same hour last week). We do not know exactly when PJM made its forecast, so the comparison is not perfectly equal.
- **DOM model:** compared with the simple guess only. Zone demand arrives late and this test ignores that, so read it as a study of what drives demand, not a live forecast.
- Not beating PJM is a fine result. Report it as it is.

### Unusual days

- Flag a day when actual demand is far from expected, using a limit set from past misses.
- **Bad data and unusual demand are different things.** Data must pass the quality tests before it can be called unusual demand.
- Show the weather and alerts for each flagged day. Call these possible reasons, not causes.
- This is a look back, not a live alarm: the website updates daily and zone data is late.

## 9. AI features

### Daily briefing (Should)

SQL works out every number. Granite only puts them into sentences.

> **Made-up example**
>
> Input: `{"date": "July 15", "peak_hour": "5 p.m.", "peak_mwh": 142000, "above_week_average_peak_pct": 8.4}`
>
> Output: "On July 15, PJM demand peaked at 5 p.m. with 142,000 MWh, 8.4% above the past week's average peak."

- **Checks:** every number in the text must be in the input, "above" or "below" must match the sign, and no causes may be claimed.
- If a check fails, publish a fixed template sentence instead.
- Report how often it fails, and whether it reads better than the template at all.
- These checks cannot catch every wrong sentence, so label the text as machine-written.
- Runs inside the daily GitHub Actions job (4 CPUs and 16 GB of memory on public repos). If that is too slow, run it on the laptop and show the date.

### Alert details and the PDF (Could)

Alerts already arrive with type, severity, area and times. Granite would pull only what is written in sentences, such as the lowest wind chill.

- Label about 50 alerts by hand and compare Granite with a simple pattern-matching rule. Weather alert wording is repetitive, so the rule may well do as well. If so, say so.
- When a detail is not in the text, the answer is "not stated".
- Check every number Docling extracts against the PDF. Do not add the PDF to the repo.

## 10. Website

Anyone can open it from one link, such as `https://yourname.github.io/virginia-grid-intelligence/`. There is no sign-in and no invite.

| Page | Shows |
|---|---|
| Overview | Main numbers, daily briefing, "data up to" date |
| Demand growth | The measures in section 8, with a zone selector |
| Forecast and unusual days | Model against PJM and the simple guess; flagged days |
| Data health | Run success, completeness, duplicates, failed tests, revisions, age of the data |
| Method and limits | Sources, assumptions, what the numbers cannot show |

- Every page has the same menu at the top, a "data up to" date, and a footer with source credits (Open-Meteo requires one) and a note that this is not an official tool.
- The data pages have a date range picker and a CSV download.
- Shared React components: menu, chart, zone selector, date picker, footer.
- Two GitHub Pages settings to get right: Vite's `base` must be the repository name, and page addresses use React Router's hash style (`/#/demand-growth`), so opening or refreshing a page directly does not give a "not found" error.
- Charts load daily totals, with hourly detail only for recent weeks, so pages stay fast.

## 11. Build plan

**First, test the risky parts** (throwaway scripts; about an hour each, two for the storage connection)

| Test | Question |
|---|---|
| EIA | Do the pages add up to the reported total? |
| Weather and alerts | Do real replies have the timestamps and county codes this plan expects? |
| AWS to Snowflake | Does the storage connection work within 2 hours? If not, upload files to a Snowflake internal stage for now. Use DuckDB only if Snowflake itself is blocked |
| Granite and Docling | Is Granite fast enough on a GitHub runner? Can Docling read one table page? |

**Then build**

| Step | Work | Done when |
|---|---|---|
| 0. Set up | Repo with the Check workflow, EIA key, AWS account with a $1 budget alert, the tests above | Each risky part has an answer |
| 1. Thin slice | PJM demand all the way through: Lambda, S3, Snowflake, one dbt model, one chart on a live React page, deployed by GitHub Actions. Start saving raw files for the other sources | It runs for a day with no one touching it |
| 2. Widen | Load the other sources; history from 2019 | Files hold the hours expected |
| 3. Warehouse | Star schema, tests, history, revision tracker, dbt tests added to CI | A deliberately bad row makes the run fail |
| 4. Show | Website pages: overview, demand growth, data health and method; README | The link opens on a phone and someone else understands it without help |
| 5. Predict | Forecast and unusual days | The accuracy table is on the website, win or lose |
| 6. Strengthen | Briefing, Terraform, incident report, benchmark | Each has a result written down |
| 7. Present | Memo and 2-minute video | A stranger gets the point in two minutes |
| 8. Extras | Alert details, Docling, Power BI | Each one checked by hand |

### Working steps

Work through these in order. Steps marked **(by hand)** need the owner's accounts or keys.

**0. Set up**

- [ ] Install Git, Python 3.12, uv and Node.js **(by hand)**
- [ ] Create a public GitHub repo with a README, `.gitignore` and `.env.example` **(by hand)**
- [ ] Put the EIA key in the local `.env` file **(by hand)**
- [ ] Turn on the pre-commit checks and test the key scanner with a fake key
- [ ] Add the Check workflow and protect `main`
- [ ] Open an AWS account on the Free plan, turn on two-step sign-in and set a $1 budget alert **(by hand)**
- [ ] Run the EIA, weather and alert tests listed above
- [ ] Start the Snowflake trial only when these work, because its clock starts at sign-up **(by hand)**
- [ ] Run the AWS to Snowflake test

**1. Thin slice**

- [ ] Write the EIA collector and its tests, and run it on the laptop
- [ ] Create the S3 bucket and store the EIA key in Parameter Store
- [ ] Deploy the Lambda, start it hourly, and add the failure email
- [ ] Save raw files for the other sources too
- [ ] Load PJM demand into Snowflake and build one dbt model
- [ ] Put the daily job in a Docker image
- [ ] Export one result file and show it as one chart in React
- [ ] Add the Deploy and Daily data workflows and publish the site
- [ ] Leave it alone for a day, then compare 24 hours with EIA's website

**2. Widen**

- [ ] Load zone demand, fuel mix, PJM's forecast, weather and alerts
- [ ] Load history from 2019 in small pieces that can be restarted
- [ ] Run the collection and weather cross-checks

**3. Warehouse**

- [ ] Build the staging, history and marts layers, then the star schema
- [ ] Add every test in section 7, and the revision tracker
- [ ] Put a bad row in the CI schema and confirm that the run fails
- [ ] Run the calculation, known answer and outside source checks

**4. Show**

- [ ] Work out the demand growth measures
- [ ] Build the shared React components, then the overview, demand growth, data health and method pages
- [ ] Test on a phone and a laptop, and run the website check
- [ ] Write the README and ask someone else to try the link

**5. Predict**

- [ ] Build the simple guess first, then the PJM model and the DOM model
- [ ] Test them on past months and save the results to `ml_outputs`
- [ ] Flag unusual days and publish the forecast page

**6. Strengthen**

- [ ] Add the Granite briefing with its checks and template fallback
- [ ] Describe the AWS setup in Terraform
- [ ] Run the daily job on local Kubernetes, to learn how it works
- [ ] Break something on purpose and write the incident report
- [ ] Run the benchmark

**7. Present**

- [ ] Run every cross-check again
- [ ] Write the memo, record the video and add the link to a resume

**8. Extras, only if time is left**

- [ ] Alert details, Docling, Power BI, second benchmark

### Timing

- **Time:** thin slice in 1 to 3 days. All Must items in roughly 1 to 2 weeks part-time, likely nearer 2 with a custom website.
- **Start collecting early.** As soon as the Lambda works, save raw files for every source, even before they are modeled. Old versions of values and alerts older than 7 days cannot be fetched from these services later.

## 12. When things fail

| Failure | Noticed by | Automatic response | By hand |
|---|---|---|---|
| EIA error or timeout | Run log, email alarm | Retry with growing waits; save the other sources | Re-run for the missed window |
| Lambda runs out of time | Email alarm | Next run covers the same 3 days | Split large pulls into smaller ones |
| Same file loaded twice | Unique test | Loaded files are skipped; models remove duplicates | None expected |
| Tests fail in the daily job | Failed job notice | Website keeps the last good data | Fix and run the job again |
| Collector down for a while | Gap in run log | Daily pull refills recent days | Alerts older than 7 days are lost; record the gap |
| Snowflake credit limit hit | Monitor notice, failed daily job | Warehouse stops; collection to S3 continues | Raise the limit or wait, then load |

Exact replay commands are added once the code exists.

## 13. Size, cost and keys

**Rough size** (estimates to check against real runs; they assume about 10 fuel types and 20 zones)

| Item | Estimate |
|---|---|
| History from 2019 | About 2.3 million EIA rows |
| New raw rows per day | About 50,000, mostly repeats from asking again |
| Raw EIA storage | About 10 MB a day, under 4 GB a year before compression |
| Lambda runs | About 720 a month |
| Warehouse use | About 2.5 credits a month if the daily job takes 5 minutes, plus development work |

Alerts could be the largest files, since each carries long text. Ask only for recent ones each hour and the full 7 days once a day, then measure.

**Cost and limits**

The expected cost is $0 while the free plans last. No paid service is needed.

| Item | Cost and limits |
|---|---|
| EIA, National Weather Service | Free (EIA needs a free key) |
| Open-Meteo | Free for non-commercial use, under 10,000 calls a day |
| AWS | New accounts get $100 in credits and can earn up to $100 more. The free plan ends after 6 months or when credits run out, and the account then closes unless upgraded. The Free plan does not charge. AWS may ask for a payment method to confirm identity |
| Snowflake | Standard trial: 30 days with $400 of usage. A 120-day student trial is advertised; check that you qualify |
| GitHub Actions | Free on standard runners for public repositories |
| GitHub Pages | Free for public repositories. Site up to 1 GB, with a soft limit of 100 GB of traffic a month |
| Terraform, Granite, Docling, Power BI Desktop | Free for this use |

- Smallest warehouse, auto-suspend after 60 seconds, and a resource monitor set to about 20 credits a month.
- To stay at $0: choose the AWS Free plan and do not upgrade it, and do not add a card to Snowflake. A budget alert only warns; it does not stop spending.
- Put Snowflake on AWS in the same region as the S3 bucket.

**Keys**

- No keys in code or in the repo. On the laptop they live in a file that git ignores. `.env.example` shows the names only.
- GitHub Actions signs in to Snowflake with a key pair, and to AWS with short-lived credentials (OIDC).
- The S3 bucket stays private. The contact email sent to the Weather Service stays out of the code.

**Before the free trials end:** download a copy of the raw files, turn off the scheduled jobs, keep only the tests that do not need Snowflake, and delete the AWS resources. The repo, the video and the website stay. The site shows its last data and the date of it.

## 14. Risks

| Risk | Plan |
|---|---|
| Too much scope | Follow the Must, Should, Could order |
| AWS permissions for Snowflake are fiddly | Time limit and fallback in section 11 |
| Zone demand arrives late | Show "data up to" dates; use PJM for recent views |
| GitHub scheduled jobs can start late, and are switched off after 60 days with no repo activity | Nothing depends on exact timing; check that jobs still run |
| Daily result files make the repo grow | Save totals and summaries, not every raw row |
| A custom website takes longer than Streamlit | One chart library; finish one page, then reuse its components |
| Numbers stop updating after the free trials | The site stays up and shows the "data up to" date |
| Someone treats it as official grid information | Say on the website that it is not |

## 15. Proof for the portfolio

- **Incident report:** break something on purpose in development, such as loading duplicates on a retry. Write up how it was noticed, the timeline, rows affected, cause, recovery, prevention, a test that stops it recurring, and time to recover.
- **Benchmark:** rebuild all dbt tables against adding only new rows. Report time, rows processed and credits, even if the gain is small.
- **Second benchmark (Could):** JSON against Parquet for loading and storage.
- **Decision records:** half a page each in `docs/decisions/` (context, choice, alternatives, cost of the choice), written when the choice is made. Start with: no Airflow or Spark; result files in the repo; UTC and hour-ending; where models run.
- **One real finding**, stated no more strongly than the data supports.
- **Run report:** uptime, failed runs and cost.

**Repo layout** (folders are added when they have something in them)

```text
virginia-grid-intelligence/
  .github/workflows/
  collector/         Lambda code
  warehouse/         dbt project
  ml/                forecast and unusual days
  ai/                Granite and Docling
  website/           React app (result files are on the data branch)
  infrastructure/    Terraform
  tests/
  docs/              decisions, incidents, benchmarks
  README.md
  .env.example
  pyproject.toml
```

## 16. Skills it shows

| Data engineering work | Where it appears |
|---|---|
| Pipelines, ETL and ELT | Lambda to S3 to Snowflake to dbt |
| Python and SQL | Collector, models and tests |
| Data warehouse design | Star schema and layered model |
| Cloud and infrastructure as code | AWS, Snowflake, Terraform |
| Data quality and monitoring | dbt tests, revision tracker, data health page |
| Automation and CI/CD | EventBridge; GitHub Actions checks, deploys and daily job |
| Structured and unstructured data | API data, alert text and a PDF |
| Analytics and visualization | Demand growth study and website |
| Front end | Five-page React website |
| Machine learning and generative AI | Forecast, unusual days, Granite |
| Communication | README, memo, video, incident report |
| Industry knowledge | Electricity demand and grid data |

**Not covered:** Java, commercial tools such as Informatica or Talend, and teamwork unless a teammate joins.

## Sources

- [EIA-930: what is published and when](https://www.eia.gov/electricity/930-content/about.html)
- [EIA open data API documentation](https://www.eia.gov/opendata/documentation.php)
- [Open-Meteo forecast documentation](https://open-meteo.com/en/docs)
- [National Weather Service API](https://www.weather.gov/documentation/services-web-api)
- [National Weather Service: county and zone codes in alerts](https://www.weather.gov/media/documentation/docs/NWS_Geolocation.pdf)
- [EIA: Dominion zone peaks since 2019](https://www.eia.gov/todayinenergy/detail.php?id=67664)
- [Dominion: monthly zone peaks](https://www.dominionenergy.com/legacy/data/elec-transmission/pjm/domedc_load_submission_hourly_load_metered_monthly_peaks.txt)
- [PJM Data Miner terms of use](https://pjm.com/-/media/etools/edatafeed/data-license-agreement-edata-feed-data-miner-2.ashx)
- [PJM 2026 Load Forecast Report](https://www.pjm.com/-/media/DotCom/library/reports-notices/load-forecast/2026-load-report.pdf)
- [AWS Free Tier](https://aws.amazon.com/free/)
- [Snowflake student trial](https://signup.snowflake.com/?trial=student)
- [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [GitHub Pages limits](https://docs.github.com/pages/getting-started-with-github-pages/github-pages-limits)
- [Vite: deploying to GitHub Pages](https://vite.dev/guide/static-deploy.html)
- [GitHub Actions built-in token](https://docs.github.com/en/actions/concepts/security/github_token)
