<div align="center">

# STRATUM AI

### AI-Powered Business Digital Twin

**Understand the past. Simulate the future. Make smarter business decisions.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Scikit-learn](https://img.shields.io/badge/Scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)

![Version](https://img.shields.io/badge/Version-V6-10B981)
![Status](https://img.shields.io/badge/Status-Active%20Development-blue)
![Tests](https://img.shields.io/badge/Local%20Tests-87%20Passed-success)

[Documentation](./stratum-ai/README.md) ·
[Architecture](#system-architecture) ·
[Getting Started](#getting-started) ·
[Deployment](./stratum-ai/docs/DEPLOYMENT.md)

</div>

---

## Overview

STRATUM AI is a Business Digital Twin platform that transforms
historical business records into an interactive environment for
financial analysis, predictive modeling and decision simulation.

Business owners can explore financial performance, identify
unusual patterns, forecast demand and evaluate potential decisions
before implementing them in the real world.

## The Problem

Businesses frequently struggle to answer questions such as:

- Why did profitability decline this month?
- What happens if operating costs increase by 15%?
- How might sales quantities change next quarter?
- Which products contribute most to profitability?
- How would a pricing change affect business performance?

STRATUM AI brings these analytical capabilities into a unified workspace.

---

## Core Features

| Feature | Capability |
|---|---|
| Business Digital Twin | Interactive representation of business performance |
| Business Pulse | Revenue, cost and profitability analytics |
| Predictive Analytics | Machine learning-based demand forecasting |
| What-If Simulation | Evaluate alternative business decisions |
| Anomaly Detection | Identify unusual financial patterns |
| AI Business Analyst | Natural-language business analysis |
| Knowledge Intelligence | Contextual document retrieval |
| Profit Bridge | Visualize how expenses affect profitability |
| Multi-Currency Support | Currency-aware financial calculations |
| Data Integration | CSV and Excel ingestion |
| Authentication | Email verification and password recovery |
| Workspace Isolation | Independent user accounts and business records |

---

## System Architecture

```mermaid
flowchart TD
    A[Business Owner] --> B[Interactive Dashboard]
    B --> C[FastAPI Backend]

    C --> D[Authentication]
    C --> E[Business Analytics]
    C --> F[AI Intelligence]
    C --> G[Simulation Engine]

    D --> H[Redis OTP Store]
    D --> I[Email Delivery]

    E --> J[(SQLite / PostgreSQL)]
    G --> J

    F --> K[Machine Learning]
    F --> L[Document Retrieval]
    F --> M[Ollama]

    B --> N[WebLLM / WebGPU]

    style B fill:#065f46,color:#ffffff
    style C fill:#1e3a5f,color:#ffffff
    style F fill:#5b21b6,color:#ffffff
    style J fill:#164e63,color:#ffffff
```

---

## Artificial Intelligence

### Predictive Analytics

- Ridge Regression-based demand forecasting
- Rolling historical backtesting
- Mean Absolute Error evaluation
- Baseline model comparison
- Financial anomaly detection

### Generative AI

- Browser-based inference using WebLLM and WebGPU
- Optional local LLM integration through Ollama
- Natural-language business queries
- Evidence-based analytical commentary

### Knowledge Retrieval

- TF-IDF vectorization
- Cosine similarity search
- Contextual document retrieval
- Business document question answering

### Decision Simulation

- Pricing adjustments
- Demand fluctuations
- Operating expense changes
- Cost optimization scenarios
- Baseline and simulated profit comparison

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL, SQLite |
| Machine Learning | Scikit-learn, Ridge Regression |
| Generative AI | WebLLM, WebGPU, Ollama |
| NLP | TF-IDF, Cosine Similarity |
| Authentication | Redis, Email OTP, Scrypt |
| Email Delivery | Gmail SMTP, Brevo API |
| Containerization | Docker, Docker Compose |
| Testing | Python Unittest, Node.js Test Runner |
| Deployment Configuration | Render, GitHub Actions |

---

## Security

- Password hashing using Scrypt
- First-time email verification
- Redis-backed one-time passwords
- Time-limited verification codes
- Authentication rate limiting
- HTTP-only session cookies
- Password recovery with session revocation
- Account-level workspace isolation

---

## Getting Started

### Prerequisites

- Python 3.12 recommended
- Docker Desktop or Redis
- Git
- Configured email sender

### Clone the repository

```bash
git clone https://github.com/luckykt16-cpu/stratum-digital-twin.git
cd stratum-digital-twin/stratum-ai
```

### Windows Setup

Run the authentication setup:

```bat
SETUP_LOGIN.bat
```

Start the application:

```bat
START_STRATUM.bat
```

### Manual Backend Setup

Configure the required environment variables using the
[authentication guide](./stratum-ai/docs/SIGN_IN.md).

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 in your browser.

---

## Project Structure

```text
stratum-digital-twin/
├── README.md
└── stratum-ai/
    ├── backend/
    │   ├── app/
    │   │   ├── static/
    │   │   ├── main.py
    │   │   ├── accounts.py
    │   │   ├── identity.py
    │   │   ├── engine.py
    │   │   ├── intelligence.py
    │   │   └── store.py
    │   ├── tests/
    │   └── requirements.txt
    ├── docs/
    ├── scripts/
    ├── docker-compose.yml
    ├── render.yaml
    ├── SETUP_LOGIN.bat
    └── START_STRATUM.bat
```

---

## Development Roadmap

- [x] Business intelligence dashboard
- [x] Multi-currency financial analytics
- [x] Machine learning forecasting
- [x] Generative AI integration
- [x] Financial simulations
- [x] Email OTP authentication
- [x] Password recovery
- [x] Automated local testing
- [ ] Cloud deployment
- [ ] Production monitoring
- [ ] Automated database backups
- [ ] Business root cause analysis
- [ ] Live POS and Google Sheets integrations
- [ ] Decision outcome tracking

---

## Documentation

- [Technical Documentation](./stratum-ai/README.md)
- [Authentication Setup](./stratum-ai/docs/SIGN_IN.md)
- [Deployment Guide](./stratum-ai/docs/DEPLOYMENT.md)
- [System Architecture](./stratum-ai/docs/ARCHITECTURE.md)

---

## Author

**Krishna Teja Rachelli**

Full Stack Development · Artificial Intelligence · Cloud & DevOps

[GitHub](https://github.com/luckykt16-cpu)

---

<div align="center">

**STRATUM AI V6**

Building intelligent tools for better business decisions.

</div>
