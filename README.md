# 💊 Pharmacy Expiry Rescue
 
> Spot medicine batches likely to expire before they sell, and get an email alert while there is still time to act.
 
`Amazon S3` · `AWS Lambda` · `Amazon RDS (PostgreSQL)` · `Amazon SNS` · `Python`
 
## ✨ Features
 
- 📤 Upload stock and sales CSV files from a web portal
- 🔁 Re-uploading the same batch updates it instead of duplicating it
- 🧹 Invalid rows are skipped and logged
- 📊 See at-risk batches and the units likely to be left over
- 📧 Send an email alert with one click

  
<p align="center">
  <img src="https://github.com/user-attachments/assets/8f61fc6d-f6e6-41f2-bde3-67d08f2b0ecb" width="32%" />
  <img src="https://github.com/user-attachments/assets/014f3e02-efdf-43dc-9edf-d888845c2ae8" width="32%" />
  <img src="https://github.com/user-attachments/assets/000e79e8-a09e-4fd0-a603-b165a8bdad49" width="32%" />
</p>

 
## 🗺️ Architecture
 
```mermaid
flowchart LR
    U([👩‍⚕️ Pharmacist]) --> P[🌐 Portal<br/>Lambda Function URL]
    U -->|📤 upload CSV| S[(🪣 Amazon S3)]
    P -.->|upload link| U
    S -->|trigger| I[⚙️ Importer Lambda]
    I --> D[(🗄️ RDS PostgreSQL<br/>private)]
    P <--> D
    P -->|alert| N[🔔 Amazon SNS]
    N --> E([📧 Email])
```
 
## 🔄 How it works
 
```mermaid
flowchart TD
    A[📄 Upload CSV] --> B{✅ Valid row?}
    B -->|Yes| C[💾 Save to database]
    B -->|No| L[📝 Skip and log]
    C --> R[🧮 Calculate expiry risk]
    R --> Q{⚠️ Units left over?}
    Q -->|Yes| H[🔴 Highlight batch]
    Q -->|No| G[🟢 On track]
    H --> M[📧 Send email alert]
```
 
## 🧮 Risk formula
 
```
likely unsold = quantity − (average daily sales over 30 days × days until expiry)
```
 
Each batch is calculated separately, so sales are counted again for each batch of the same medicine.
 
## 📁 Project structure
 
```
├── importer/lambda_function.py   # CSV to database
├── portal/lambda_function.py     # web page, upload, risk and alerts
├── sample-data/                  # demo CSV files
├── schema.sql                    # database tables
└── requirements.txt
```
 
## 🚀 Setup
 
1. 🗄️ Create a private RDS PostgreSQL database named `pharmacy` and run `schema.sql`.
2. ⚙️ Deploy both Lambdas in the same VPC, with the packages in `requirements.txt`.
3. 🔌 Add an S3 gateway endpoint and an SNS interface endpoint.
4. 🪣 Trigger the importer on `.csv` uploads, and set S3 CORS for the portal URL.
5. ✏️ Change the bucket name and Region in `portal/lambda_function.py`.
 
| Environment variable | Used by |
 
