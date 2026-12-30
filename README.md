![STRATUM AI V6 — Business Digital Twin. Emerald towers rise as a line traces the skyline.](./emerald-skyline.gif)

<div align="center">
    
[![Live Application](https://img.shields.io/badge/STRATUM_AI-Live_Demo-059669?style=for-the-badge)](https://stratum-digital-twin.onrender.com/)

[**Quick start**](#quick-start) · [**Explore the 3D skyline**](./skyline.stl) · [**Architecture**](#architecture) · [**Technical guide**](./stratum-ai/README.md)

![Python](https://img.shields.io/badge/Python-3.12-163b34?style=flat-square&logo=python&logoColor=84efcb)
![FastAPI](https://img.shields.io/badge/FastAPI-0b5546?style=flat-square&logo=fastapi&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-163b34?style=flat-square&logo=scikitlearn&logoColor=84efcb)
![Redis](https://img.shields.io/badge/Redis-0b5546?style=flat-square&logo=redis&logoColor=white)
![WebLLM](https://img.shields.io/badge/WebLLM-WebGPU-163b34?style=flat-square)

</div>

# STRATUM AI V6

**Why did profit fall when sales went up?** STRATUM builds a digital twin of a business from its sales and expense records. Trace a change in profit back to individual transactions, then test a decision without changing the original records.

![Three V6 canvas illustrations showing the sign-in skyline, welcome ring and Business Pulse towers for revenue, costs and profit](./stratum-views.png)

<sub>Rendered with the V6 interface code using illustrative proportions. New workspaces start empty. [Rotate the 49-tower sign-in model in GitHub’s 3D viewer →](./skyline.stl)</sub>

## Follow the money

Imagine a café owner who sold more drinks this month but earned less. Here’s how they could investigate.

| Question | Where to look |
| --- | --- |
| What changed? | Filter **Business Pulse** by date and compare revenue, costs and profit across recorded months. |
| Where did the money go? | Follow the **profit bridge** from revenue through direct costs and operating expenses to profit. |
| Which products contributed? | Select a metric to inspect its trend, product contributions and source rows where available. |
| What if costs fell by 5%? | Adjust **What if?** to compare baseline and simulated profit at fixed revenue. Reset to clear the assumption. |

## How the intelligence works

**Forecast sales volume.** A Ridge regression model uses past monthly unit sales to predict future quantities. Rolling backtests compare its mean absolute error with a baseline that repeats the last observation. The forecast uses the baseline when it performs better.

**Investigate unusual months.** Anomaly checks flag movements worth reviewing. Inspect the records before attributing a change to a particular cause.

**Ask about your documents.** TF-IDF and cosine similarity retrieve relevant passages. Optional [WebLLM](./stratum-ai/docs/BROWSER_AI.md) runs in a compatible browser using WebGPU. Ollama provides a separate local model option. The financial calculations run independently of generative AI.

## Architecture

```mermaid
flowchart TB
    UI["Browser · HTML, CSS and JavaScript"] --> API["FastAPI"]
    UI -. Optional .-> W["WebLLM · WebGPU"]
    API --> A["Accounts and sessions"]
    API --> B["Imports and analytics"]
    API --> C["Forecasts and document search"]
    A --> R["Redis · verification codes"]
    A --> E["Email · SMTP or Brevo"]
    A --> DB[("SQLite or PostgreSQL")]
    B --> DB
    C -. Optional .-> L["Local Ollama"]
    classDef accent fill:#0d463a,stroke:#49d7aa,color:#ffffff
    class UI,API,DB accent
```

<details>
<summary><b>Security and account isolation</b></summary>

- Email verification activates new accounts. Verified users sign in with their password.
- Passwords use salted scrypt hashes. Sessions use revocable HTTP-only cookies.
- Recovery codes expire after five minutes or five wrong guesses. A successful reset revokes existing sessions.
- Local workspaces use separate SQLite files. Hosted PostgreSQL workspaces use separate schemas.

See the [sign-in guide](./stratum-ai/docs/SIGN_IN.md) for setup and delivery requirements.

</details>

## Quick start

Clone the project and enter the application folder.

```bash
git clone https://github.com/luckykt16-cpu/stratum-digital-twin.git
cd stratum-digital-twin/stratum-ai
```

<details open>
<summary><b>Windows setup</b></summary>

1. Install Python 3.12 and start Docker Desktop, or provide a Redis server.
2. Run `SETUP_LOGIN.bat` to configure verification email. For Gmail, use a dedicated app password. Keep credentials out of Git.
3. Run `START_STRATUM.bat` and open the local address printed in the terminal.
4. Create an account, verify your email and upload a CSV or Excel file. Confirm the currency and review the preview before importing.

</details>

<details>
<summary><b>Manual setup on macOS or Linux</b></summary>

From the application folder, configure Redis, the OTP secret and your email sender using the [sign-in guide](./stratum-ai/docs/SIGN_IN.md). Export the settings in the same shell used to run the server.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [the local app](http://127.0.0.1:8000).

</details>

<details>
<summary><b>Import format and currency</b></summary>

```csv
date,product,quantity,revenue,cost,expense,currency
```

Use dates in YYYY-MM-DD format and row totals for revenue, direct cost and operating expense. Keep each expense in one place to avoid double counting. Use one currency per workspace. V6 can identify supported currency codes and symbols and asks for clarification when needed. It does not convert exchange rates.

</details>

## Project status

**Local MVP** · The V6 local test run passed 87 tests. One PostgreSQL integration test was skipped. Hosted email delivery and production deployment still need verification.

| Area | Next milestone |
| --- | --- |
| Deployment | Verify PostgreSQL persistence, hosted email and sign-in after redeployment. |
| Operations | Test backup restoration, monitoring and concurrent access. |
| Product research | Explore profit change analysis, POS imports and tracking decision outcomes. |

[Technical documentation](./stratum-ai/README.md) · [Authentication](./stratum-ai/docs/SIGN_IN.md) · [Browser AI](./stratum-ai/docs/BROWSER_AI.md) · [Deployment notes](./stratum-ai/docs/DEPLOYMENT.md)

---

Built by **[Krishna Teja Rachelli](https://github.com/luckykt16-cpu)**  
Full-stack development · Applied AI · Cloud engineering

