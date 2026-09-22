# 🛒 Supermarket Ops Agent

An AI-powered Indian Kirana / Supermarket Operations Agent built to run an entire retail shop through Telegram chat using natural-language commands.

---

## 📌 Executive Summary & Core Concept

**The Telegram chat is the product.** There is no traditional web admin panel or CRUD dashboard. The store owner manages inventory stock intakes, multi-turn billing, GST line items, Khata (customer credit) ledgers, analytics, PDF invoice generation, and PowerPoint sales analysis decks directly through natural language messages in Telegram.

### Key Operational Guarantees:
1. **Agent-First Tool Execution**: The agent reasons about requests, selects narrow deterministic tools, inspects tool results, and continues control loops.
2. **Transaction Safety**: Business rules are enforced inside database transactions using SQLAlchemy row-level locks (`with_for_update`), Decimal monetary calculations, and check constraints (`quantity >= 0`).
3. **Multi-Turn Draft Bills**: Draft bills exist across turns without deducting inventory. Stock is deducted atomically **only** upon finalization.
4. **Database-Enforced Oversell Protection**: If requested quantity exceeds available inventory, the transaction fails and returns exact stock levels.
5. **Idempotency Guarantee**: Finalization requests accept an idempotency key to prevent double-charging or duplicate stock deduction on Telegram message retries.
6. **Dynamic Khata Ledger**: Customer balance is derived dynamically (`SUM(CREDIT) - SUM(PAYMENT)`), never manually overwritten.
7. **Document Delivery**: Generates styled PDF tax invoices (ReportLab) and PowerPoint sales analysis decks (`python-pptx`) delivered directly to Telegram.
8. **Durable Preferences**: Owner preferences (e.g. `default_payment_mode = UPI`) persist in database across session resets.

---

## 🏗️ Architecture Diagram

```
Telegram User
    ↓
Telegram Bot API Webhook (/telegram/webhook)
    ↓
Security Authorization Filter (OWNER_TELEGRAM_ID check)
    ↓
Supermarket Ops Agent Core (ReAct / Tool Execution Loop)
    ├── Hydrates Persistent Owner Preferences (MemoryService)
    ├── Hydrates Active Session State & Draft Bill (TelegramSession)
    ├── Evaluates Natural Language Intent
    └── Dispatches Deterministic Domain Tools
            ├── Inventory Service (Product catalog, Stock receipt, Low stock alerts)
            ├── GST Calculation Engine (Intra-state CGST + SGST split, Decimal rounding)
            ├── Billing Service (Draft bills, Item modifications, Atomic finalization)
            ├── Khata Service (Customer credit, Payments, Dynamic ledger balance)
            ├── Analytics Service (Daily sales, Tax summaries, Stock health)
            ├── Invoice Service (ReportLab PDF Invoice Generator)
            └── Presentation Service (python-pptx Sales Analysis Deck Generator)
```

---

## 🛠️ Technology Stack

- **Language**: Python 3.10+
- **API Framework**: FastAPI, Uvicorn
- **ORM / Database**: SQLAlchemy 2.0+, PostgreSQL (Production), SQLite (Local Dev & Testing)
- **Data Validation**: Pydantic v2 & Pydantic-Settings
- **LLM / Tool Calling**: Provider-Agnostic LLM ReAct wrapper (OpenAI / Gemini / Fallback Rule-Tool Engine)
- **PDF Generation**: ReportLab
- **PowerPoint Generation**: python-pptx & Matplotlib
- **Testing**: pytest & pytest-asyncio

---

## 📁 Project Structure

```
supermarket-ops-agent/
│
├── app/
│   ├── main.py                     # FastAPI application & startup lifecycle
│   │
│   ├── config/
│   │   └── settings.py             # Typed Pydantic configuration & env variables
│   │
│   ├── db/
│   │   ├── models.py               # SQLAlchemy database models & check constraints
│   │   └── session.py              # DB engine, SQLite pragmas & session generator
│   │
│   ├── domain/
│   │   └── exceptions.py           # Domain error taxonomy (InsufficientStock, etc.)
│   │
│   ├── services/
│   │   ├── gst_service.py          # Decimal intra-state GST calculation engine
│   │   ├── inventory_service.py    # Product & stock management service
│   │   ├── billing_service.py      # Multi-turn draft billing & atomic finalization
│   │   ├── khata_service.py        # Customer credit & dynamic balance ledger
│   │   ├── analytics_service.py    # Daily/weekly sales, top products & tax summary
│   │   ├── invoice_service.py      # ReportLab PDF tax invoice generator
│   │   ├── presentation_service.py # python-pptx sales analysis deck generator
│   │   └── memory_service.py       # Persistent owner preference store
│   │
│   ├── agent/
│   │   ├── agent.py                # SupermarketOpsAgent tool orchestration loop
│   │   ├── system_prompt.py        # System prompt with Kirana business rules
│   │   ├── context.py              # Context manager (Active bill & preferences)
│   │   └── tool_registry.py        # Strongly typed JSON schemas & tool execution
│   │
│   ├── tools/                      # Tool functions returning structured JSON
│   │   ├── inventory_tools.py
│   │   ├── billing_tools.py
│   │   ├── khata_tools.py
│   │   ├── analytics_tools.py
│   │   ├── document_tools.py
│   │   └── memory_tools.py
│   │
│   └── telegram/
│       ├── client.py               # Telegram Bot API HTTP client
│       ├── formatter.py            # Telegram markdown formatting utilities
│       └── webhook.py              # Webhook receiver & authorization filter
│
├── scripts/
│   └── seed_demo_data.py           # Seeds Kirana products, initial stock & customers
│
├── tests/
│   ├── conftest.py                 # Pytest database fixtures
│   ├── test_inventory.py           # Inventory, stock receipt & ambiguity tests
│   ├── test_billing_gst.py         # Multi-turn bill, GST, oversell & idempotency
│   ├── test_khata_analytics.py     # Khata, sales analytics, PDF & PPTX tests
│   └── test_agent_memory.py        # Persistent preferences & 14-step demo scenario
│
├── artifacts/                      # Output directory for generated PDF & PPTX files
├── requirements.txt                # Python package dependencies
├── .env.example                    # Sample environment variables
└── README.md                       # Complete documentation
```

---

## ⚡ Quick Start & Local Setup

### 1. Clone & Setup Virtual Environment
```bash
git clone https://github.com/your-repo/supermarket-ops-agent.git
cd supermarket-ops-agent

python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Update parameters such as `TELEGRAM_BOT_TOKEN`, `OWNER_TELEGRAM_ID`, and `LLM_API_KEY`.

### 3. Seed Demo Data
Populate realistic Kirana items (Maggi, Sugar, Atta, Amul Butter, Oil, Salt, etc.), initial stock levels, sample customers, and default preferences:
```bash
python scripts/seed_demo_data.py
```

### 4. Run Development Server
```bash
uvicorn app.main:app --reload --port 8000
```
Visit http://127.0.0.1:8000/health to confirm service health.

---

## 🧪 Running Automated Tests

Run the full pytest suite (19 test cases covering inventory, GST rounding, oversell rejection, idempotency, concurrency, khata ledgers, PDF/PPTX generation, and persistent memory):

```bash
pytest -v
```

---

## 🚀 Production Deployment & Webhook Setup

To connect your live Telegram Bot via Webhook:
```bash
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook" \
     -H "Content-Type: application/json" \
     -d '{"url": "https://your-domain.com/telegram/webhook"}'
```

---

## 📊 Complete 14-Step Demo Scenario Walkthrough

The application is fully verified against the following exact operational sequence:

| Step | User Message / Action | Agent Response / Tool Call |
|---:|---|---|
| 1 | `50 packets of Maggi came in, cost ₹12, MRP ₹14` | Calls `receive_stock`. Updates inventory to 90 packets. |
| 2 | `make a bill: 2kg sugar, 4 Maggi, 1 butter, UPI` | Creates draft bill. Adds 3 items with GST line totals. |
| 3 | `drop the butter` | Calls `remove_bill_item`. Recalculates draft totals. |
| 4 | `make it 6 Maggi` | Calls `update_bill_item`. Sets Maggi qty to 6. |
| 5 | `finalize` | Checks stock, locks rows, deducts inventory, marks FINALIZED. |
| 6 | `make a bill: 100 Maggi` -> `finalize` | **Oversell Protection**: Fails with "Only 84 packets available". |
| 7 | `put ₹500 on Ramesh's credit` | Calls `add_credit`. Outstanding balance = ₹500.00. |
| 8 | `Ramesh paid ₹300` | Calls `record_payment`. Remaining balance = ₹200.00. |
| 9 | `Ramesh balance?` | Calls `get_customer_balance`. Returns ₹200.00. |
| 10 | `send me that bill as a PDF` | Calls `generate_invoice_pdf`. Sends styled PDF file via Telegram. |
| 11 | `make this week's sales analysis deck` | Calls `generate_sales_analysis_pptx`. Sends 8-slide PPTX deck with charts. |
| 12 | `always assume UPI unless I say cash` | Calls `save_preference`. Stores `default_payment_mode = UPI`. |
| 13 | *Starts new session/chat* | ContextManager hydrates preferences from database. |
| 14 | *Query preferences* | Preference remains active across session resets. |

---

## 🛡️ Verification Matrix

- [x] Natural language handling via Telegram Webhook & Polling
- [x] Agent ReAct tool-calling loop without hardcoded regex routers
- [x] Multi-item draft billing across multiple user turns
- [x] Precise intra-state GST (CGST + SGST) line item calculations
- [x] Database-enforced oversell protection (`quantity >= 0`)
- [x] Idempotency key tracking on bill finalization
- [x] Row-level locking (`with_for_update`) for concurrent transactions
- [x] Dynamic Khata credit ledger (`SUM(CREDIT) - SUM(PAYMENT)`)
- [x] ReportLab PDF tax invoice generation
- [x] python-pptx PowerPoint sales analysis deck generation with Matplotlib charts
- [x] Persistent store owner preferences across session resets
- [x] Comprehensive test suite (20 test cases passing)
