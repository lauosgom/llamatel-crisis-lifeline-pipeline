# Crisis lifeline calls pipeline

An end-to-end data pipeline for the call records of a crisis lifeline in Colombia. It started as a Data Engineering Zoomcamp final project.

## The problem
[Teléfono de la Esperanza](https://telefonodelaesperanza.org/) (Phone of Hope) is a non-governmental organisation dedicated to mental health. One of its main services is a crisis helpline, where people can call for psychological support or simply to be listened to. After every call, the counsellor (*orientador*) completes a form describing the call and the problem, with a brief summary of the conversation.

The organisation is moving to better software and data infrastructure. Keeping the old records meant downloading them by hand, one PDF per call, for what is presumed to be more than 20,000 calls since 2008. This pipeline automates that work and turns the forms into data that can be analysed.

## How it works
![Project architecture diagram](assets/diagram.png)

1. **Scrape:** a scraper signs in to the organisation's system and saves each call form as a PDF.
2. **Extract:** the fields are read from each PDF.
3. **Store:** the PDFs are kept in a private Cloud Storage bucket.
4. **Load:** the extracted fields go into a raw BigQuery table.
5. **Transform:** dbt applies the organisation's business rules and combines these records with those from its newer app.
6. **Report:** dashboards show the results.

The flow is orchestrated with Prefect and designed to run monthly.

## Dashboards
- [Looker Studio dashboard](https://lookerstudio.google.com/s/jtvbRpRUCZg)
- A Streamlit app (`dashboard/`)

They show call volumes over time, caller demographics and the most common types of problem.

## Technologies
Google Cloud (Compute Engine, Cloud Storage, BigQuery), Terraform, Prefect, dbt, Playwright, Python, Looker Studio and Streamlit.

## Repository layout
| Folder | Contents |
|---|---|
| `ingestion/` | Scraping, extraction and upload |
| `warehouse/` | Loading into BigQuery and backfills |
| `orchestration/` | Prefect flow, tasks and deployment |
| `transform/` | dbt project |
| `dashboard/` | Streamlit app |
| `terraform/` | Infrastructure |
| `tests/` | Extractor tests |

## Privacy
The records concern people's mental health. No call data, call forms or credentials belong in this repository. Setup and operating instructions are kept privately.

## License
See [LICENSE](LICENSE).
