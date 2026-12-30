# eTenders 2025 data-quality review (AI-assisted analysis)

**Repo:** [github.com/vaneijkl/etenders-2025-review](https://github.com/vaneijkl/etenders-2025-review)

A reproducible review of the award records in South Africa's National Treasury 2025 eTenders open data, built in DuckDB SQL with an AI agent, plus a Power BI summary.

## Problem

The open data publishes award values for public tenders. Before anyone uses those values, can they be trusted?

## How it works

```mermaid
flowchart LR
    A[Raw open-data CSVs] --> B[DuckDB SQL pipeline<br/>stage, clean, flag]
    B --> C[85 automated checks<br/>run stops if any fails]
    B --> D[Spot checks against<br/>the eTenders portal<br/>and buyers' own documents]
    C --> E[clean_awards.csv]
    E --> F[Power BI dashboard]
    D --> G[FINDINGS.md]
```

- **I directed, the AI built.** I chose the questions, questioned results that looked wrong, and decided what counted as a finding. The AI agent wrote most of the SQL and the first drafts, and ran the queries.
- **Nothing rests on trusting the AI.** 85 assertions in `sql/check_expected.sql` check every key number. The whole analysis rebuilds from raw data with one command and gives byte-identical output.

## Tools

DuckDB SQL, an AI coding agent (Claude), Power BI, Git/GitHub.

## Result

- Found that the open data **dropped the decimal point from 97% of award values** (1,961 of 2,022 checked against the portal are exactly 10× or 100× too high). This explains most of a R287.0bn vs R3.8bn gap between awards and contracts.
- Found **deleted awards still in the file** (including the largest, R96.5bn) and **awards missing** from it.
- 38.4% of awards carry at least one data-quality flag. That falls to 16.0% once portal amounts are used.

## Cost

Free tools (DuckDB, Power BI Desktop) plus an AI subscription.
