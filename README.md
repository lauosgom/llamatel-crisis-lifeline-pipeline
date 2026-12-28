# Crisis lifeline calls pipeline
## Project Overview
This project builds an End-to-End Data Pipeline to collect and analyze the data from a crisis lifeline in Colombia. The primary objective is to download unstructured data from a webpage, extract information and load it into a clean, performant table in a warehouse to provide actionable business insights regarding demographics of the caller, types of problems, and call outcomes.
## Problem Statement
The Telefono de la Esperanza (Phone of Hope) is a non-governmental organisation dedicated to mental health. One of their main services is a crisis helpline, where people can call for psychological support or simply to be listened to. All calls are answered by an expert who listens and offers advice on next steps. After every call, the expert, or 'orientador', completes a form detailing the nature of the call and the problem, and provides a brief summary of the conversation.

Currently, they are trying to transition to better software and data infrastructure. However, to preserve the old data on their servers, they must download it manually, with each call producing a single PDF. This process is time-consuming as it requires downloading each call individually from 2008 onwards and it is presumed to be more than 20000 calls during the time frame. To facilitate this process, I have designed a web scraper that logs in to the website with the correct credentials and downloads the data in PDF format. The data is stored in a data lake in the form of a Google Cloud Storage bucket. Next, the call information is extracted and a table is built. The data is merged into a raw BigQuery table. The table undergoes through a series of transformation following business rules provided by members of the organization and finaly it serves a a source for a reporting dashboard. The whole process is orchestrated in Prefect and is scheduled to run the first day of every month.

More information about Telefono de la Esperanza here https://telefonodelaesperanza.org/

## Architecture and Technologies
- __Cloud-based Development Environment:__ Codespaces
- __Cloud Platform:__ Google Cloud Platform (GCP)
- __Infrastructure as Code:__ Terraform
- __Workflow Orchestration:__ Prefect
- __Data Lake:__ Google Cloud Storage (GCS)
- __Data Warehouse:__ BigQuery
- __Transformation Layer:__ dbt (Data Build Tool)
- __Visualization:__ Looker Studio

## Project Architecture
![Project architecture diagram](assets/diagram.png)

The whole application is hosted in a e2-micro virtual machine in Google Compute Engine. This is the smallest machine they offer, but it is avaible in the Google Cloud Platform free tier. The load is not vey hard because the flow will only run the first of each month moving forward. The data is aquired using a scraper that logs in the webpage, authenticates and download the pdf for each call in a time frame. The pdf is stored in a temporary folder, but is imediately uploaded to a Google Cloud Storage bucket. Simultaneously, the information in the pdf is extracted usign regular expressions and the resulting dataframe is ingested into a data lake in BigQuery.

After the ingestion, the raw table goes through some transformations in dbt to generate a final table that will be used for the dashboard in Google Looker Studio. The whole pipeline is orchestrated using prefect.

## Project structure
```bash
my-project/  
│ 
├── config/                           # Shared config & secrets references  
│   └── settings.py                   # Env vars, GCS bucket names, BQ IDs, etc.
│
├── ingestion/                        # Steps 1–3: download, extract, upload  
│   ├── scraper.py                    # (1) Download PDFs from webpage  
│   ├── extractor.py                  # (2) Extract data from PDFs → DataFrame  
│   └── uploader.py                   # (3) Upload PDFs to GCS
│ 
├── orchestration/                    # Step 6: Prefect flows & tasks  
│   ├── flows/  
│   │   └── main_flow.py              # Master flow wiring everything together  
│   ├── tasks/  
│   │   ├── scrape_task.py  
│   │   ├── extract_task.py  
│   │   ├── upload_task.py  
│   │   ├── load_task.py  
│   │   └── dbt_task.py  
│   └── deployments/  
│       └── deployment.py             # Prefect deployment config
│ 
├── terraform/                        # Cloud infrastructure  
│   ├── main.tf  
│   ├── variables.tf  
│   ├── outputs.tf  
│  
├── tests/                            # Unit & integration tests - Coming soon  
│   ├── test_scraper.py  
│   ├── test_extractor.py  
│   └── test_loader.py
│
├── transform/                        # Step 5: dbt transformations  
│   ├── dbt_project.yml  
│   ├── profiles.yml  
│   ├── models/  
│   │   ├── staging/                  # Raw → cleaned models  
│   │   └── marts/                    # End table(s) for dashboard  
│ 
├── warehouse/                        # Step 4: BigQuery loading  
│   └── loader.py                     # Merge DataFrame into BQ table  
│  
├── .env.example                      # Template for required env vars  
├── uv.lock  
├── .gitignore
└── README.md  
```
## How to run the project

Before committing, install the secret scanner hook: `uvx pre-commit install`.

### Prerequisites
- GCP account with billing enabled
- A GCP identity allowed to create the resources in `terraform/` (including service accounts and IAM bindings), used only for Terraform
- The pipeline itself runs as the `llamatel-worker` service account created by Terraform, with access limited to its bucket and datasets

### 1. Clone the repository
```bash
git clone https://github.com/lauosgom/llamatel-crisis-lifeline-pipeline.git
cd llamatel-crisis-lifeline-pipeline
```
### 2. Store GCP service account keys
```bash
cd terraform/keys/
touch credentials.json
nano credentials.json # Paste your keys
```
## Terraform (Infrastructure as Code)

### 1. Configure Terraform
```bash
cd ..
# Edit terraform.tfvars with your GCP project ID and region
```
### 2. Run Terraform
```bash
terraform init
terraform plan
terraform apply
```
Terraform will create a GCS Bucket (Datalake) named "singular-arbor-401018-calls-bucket" and Bigquery Datasets (Data Warehouse) named "raw", "intermediate" and "marts"
Once your infrastructure is in place, you can move forward and connect to the virtual machine

## VM Setup Guide

Security rules for this VM:
- No inbound port other than SSH through Identity-Aware Proxy (IAP). Never expose port 4200: the Prefect server has no authentication.
- No service account key files on the VM. It uses its attached service account.

### 1. Connect to the VM (local machine)
Your account needs the IAP-secured Tunnel User, Compute OS Admin Login and Service Account User roles.
```bash
gcloud compute ssh prefect-worker-v2 --zone us-east1-c --tunnel-through-iap
```
### 2. Install system dependencies (VM)
```bash
sudo apt-get update -y
sudo apt-get install -y git curl tmux postgresql postgresql-contrib
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env
```
### 3. Clone the repo and check out the commit to deploy (VM)
```bash
cd ~
git clone https://github.com/lauosgom/llamatel-crisis-lifeline-pipeline.git
cd llamatel-crisis-lifeline-pipeline
git checkout <full-commit-sha>
```
### 4. Install project dependencies (VM)
```bash
uv sync
uv run playwright install chromium
uv run playwright install-deps chromium
uv add asyncpg
(cd transform && uv sync)
```
### 5. Create .env (VM)
It holds only the web login. Use a new password, not one used before the incident.
```bash
install -m 600 .env.example .env
nano .env
```
### 6. Set up the dbt profile (VM)
```bash
mkdir -p ~/.dbt
cat > ~/.dbt/profiles.yml << 'EOF'
llamatel_calls:
  outputs:
    dev:
      type: bigquery
      method: oauth
      project: singular-arbor-401018
      dataset: marts
      location: US
      priority: interactive
      threads: 1
      job_execution_timeout_seconds: 300
      job_retries: 1
  target: dev
EOF
```
### 7. Set up PostgreSQL for Prefect (VM)
```bash
sudo systemctl enable --now postgresql
DB_PASS=$(openssl rand -hex 24)
sudo -u postgres psql -c "CREATE USER prefect WITH PASSWORD '$DB_PASS';"
sudo -u postgres psql -c "CREATE DATABASE prefect OWNER prefect;"
.venv/bin/prefect config set PREFECT_API_DATABASE_CONNECTION_URL="postgresql+asyncpg://prefect:$DB_PASS@localhost/prefect"
chmod 600 ~/.prefect/profiles.toml
unset DB_PASS
```
### 8. Start the Prefect server, on localhost only (VM)
```bash
tmux new-session -d -s prefect-server '.venv/bin/prefect server start --host 127.0.0.1'
sleep 10
```
### 9. Create the work pool and start the worker (VM)
```bash
export PREFECT_API_URL=http://127.0.0.1:4200/api
.venv/bin/prefect work-pool create my-work-pool --type process
tmux new-session -d -s prefect-worker 'PREFECT_API_URL=http://127.0.0.1:4200/api .venv/bin/prefect worker start --pool my-work-pool'
```
### 10. Deploy the flow (VM)
```bash
DEPLOY_COMMIT=$(git rev-parse HEAD) .venv/bin/python orchestration/deployments/deployment.py
```
To release a change, check out the reviewed commit in `~/llamatel-crisis-lifeline-pipeline` (dbt runs from there) and run this step again.

### 11. Open the UI (local machine)
```bash
gcloud compute ssh prefect-worker-v2 --zone us-east1-c --tunnel-through-iap -- -L 4200:127.0.0.1:4200
```
Then browse to http://127.0.0.1:4200

If everything work, you can see the deployment in your browser
<img width="3801" height="631" alt="image" src="https://github.com/user-attachments/assets/1c750ee4-6088-425f-afaa-5014752a2464" />

Then you can run the pipeline with the range of dates you want. A general pipeline looks like this:
<img width="3804" height="761" alt="image" src="https://github.com/user-attachments/assets/6c664d16-fb80-45ca-8c5b-b18a536b17c4" />
Each pdf information is extracted and merged to the warehouse, the pdf is then uploaded to the GCS bucket

You can verify that the tables exist in the bigquery datasets and can make any query to check the data.
<img width="3675" height="1827" alt="image" src="https://github.com/user-attachments/assets/78c0e658-5b93-43ca-808e-0d134c2ffde2" />

## Dashboard - Google Looker Studio

View Dashboard: https://lookerstudio.google.com/s/jtvbRpRUCZg

<img width="944" height="719" alt="image" src="https://github.com/user-attachments/assets/252c72ad-0207-48b9-9e8a-d0b34e7105d4" />


