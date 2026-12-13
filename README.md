# Horizon Assistant

A bilingual (Arabic / English) AI assistant for company employees, built with
LangChain and Google Gemini. It answers company-directory questions, searches
the web, retrieves an employee's own HR record with access control, and creates
support tickets.

---

## Features

- **Bilingual conversation** — replies in the same language the employee uses
  (Arabic or English).
- **Company directory search** — exact employee-name lookup plus semantic search
  over MongoDB Atlas vectors.
- **Web search** — external or current information through DuckDuckGo (`ddgs`).
- **Private employee records** — leave balance, used leave, deductions, bonus,
  department and manager, restricted to the employee's own record.
- **Support tickets** — collects the required details, classifies the issue, and
  appends a ticket to `data/problems.csv`.
- **Tool logging** — a LangChain middleware prints every tool name, input and
  output.
- **Conversation memory** — LangGraph `InMemorySaver` keeps context across
  follow-up messages.
- **No invented data** — the assistant is instructed to rely on tool output and
  to admit when information is unavailable.

---

## Technology Stack

| Package | Purpose |
| --- | --- |
| `langchain`, `langchain-core` | Agent, tools and middleware |
| `langgraph` | Agent runtime and in-memory conversation state |
| `langchain-google-genai` | Gemini chat model |
| `langchain-huggingface`, `sentence-transformers` | Multilingual embeddings |
| `langchain-mongodb`, `pymongo` | MongoDB Atlas vector search |
| `ddgs` | Web search |
| `pandas` | CSV processing and notebook experiments |
| `python-dotenv` | Loading `.env` configuration |

The agent uses `gemini-2.5-flash` and the multilingual embedding model
`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.

---

## Architecture

```text
Employee (Arabic / English)
        │
        ▼
src/main.py            CLI chat loop
        │
        ▼
src/agent.py           Gemini + system prompt + LangGraph memory
        │
        ├── search_company_docs ──► MongoDB Atlas (employees_chunks)
        ├── web_search ───────────► DuckDuckGo
        ├── get_employee_info ────► data/employees.db (SQLite)
        └── create_support_ticket ► data/problems.csv

src/callbacks.py       tool-call logging middleware
```

---

## Project Structure

```text
.
├── src/
│   ├── main.py          # interactive chat loop
│   ├── agent.py         # Gemini, system prompt, memory and tool binding
│   ├── tools.py         # the four agent tools
│   └── callbacks.py     # tool-call logging middleware
├── data/
│   ├── employees_1.csv  # employee records (200 rows)
│   ├── employees.db     # SQLite database (200 rows, tracked in Git)
│   └── problems.csv     # support-ticket records
├── notebooks/
│   └── employees_to_mongodb.ipynb  # employee chunks → MongoDB Atlas
├── .env.example         # environment-variable template (no secrets)
├── .gitignore
├── requirements.txt
├── test_cases.txt       # manual acceptance tests
└── README.md
```

---

## Tools

| Tool | Purpose | Data source | Access rule |
| --- | --- | --- | --- |
| `search_company_docs` | Find a colleague's department/manager; semantic directory search | MongoDB Atlas `horizon.employees_chunks` | Company-wide |
| `web_search` | External / current information with sources | Web (`ddgs`) | Public |
| `get_employee_info` | Leave balance, used leave, deductions, bonus, department, manager | `data/employees.db` | Own record only |
| `create_support_ticket` | Collect, classify and store a support issue | `data/problems.csv` | Verified employee |

### Shared rules

- The agent replies in the employee's language.
- Personal records require **both** employee ID and full name.
- An employee can only view their own record.
- The agent never invents policies, numbers, employee data or sources.
- Missing ticket details are collected through follow-up questions.

---

## Data

### `data/employees_1.csv`

The CSV contains 200 employee records with the following columns:

```text
employee_id, employee_name, department, manager, annual_leave_entitlement,
used_leave_days, remaining_leave_days, salary_deductions_egp, bonus_egp
```

### `data/employees.db`

SQLite database generated from `data/employees_1.csv` and included in the
repository. Rebuild it if the CSV changes:

```bash
python -c "import sqlite3, pandas as pd; pd.read_csv('data/employees_1.csv').to_sql('employees', sqlite3.connect('data/employees.db'), if_exists='replace', index=False)"
```

The `employees` table uses `employee_id` as its primary key. Employee lookups
use a parameterized query with **both** `employee_id` and `employee_name` in the
`WHERE` clause:

```sql
SELECT *
FROM employees
WHERE employee_id = ?
  AND LOWER(employee_name) = LOWER(?);
```

### `data/problems.csv`

Support tickets use this schema:

```text
employee_id, employee_name, department, problem_description,
category, priority, status, submission_date
```

Category is one of `HR`, `IT`, `Finance`, `General`; priority is one of `Low`,
`Medium`, `High`. New tickets have status `Open` and today's date.

---

## Getting Started

### Prerequisites

- Python 3.11+
- A Google AI Studio API key for Gemini
- A MongoDB Atlas cluster containing the employee chunks (see the notebook)
- Internet access for the first HuggingFace model download

### 1. Create a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure the environment

Copy `.env.example` to `.env` and fill in the values:

```dotenv
GOOGLE_API_KEY=your_google_ai_studio_key
MONGODB_URI=your_mongodb_connection_string
```

| Variable | Required | Description |
| --- | --- | --- |
| `GOOGLE_API_KEY` | Yes | API key for the Gemini chat model |
| `MONGODB_URI` | Yes | MongoDB Atlas connection string |

Never commit `.env`; it is excluded by `.gitignore`.

### 4. Prepare the data

1. Run `notebooks/employees_to_mongodb.ipynb` to upload the 200 employee chunks
   to `horizon.employees_chunks` and create the `employees_index` vector index.
2. The included SQLite database is ready to use. If the CSV changes, rebuild it
   with the command in the [employees.db](#dataemployeesdb) section.

### 5. Run the assistant

```bash
python src/main.py
```

Example prompts:

```text
How many annual leave days do I have left?
كم يوم إجازة متبقي عندي؟

Who is the manager of Hassan Sabry?
من هو مدير Hassan Sabry؟

What is the capital of France?
ما هي عاصمة فرنسا؟

My laptop will not connect to the VPN. Please open a ticket.
اللابتوب لا يتصل بالشبكة الخاصة. من فضلك افتح تذكرة.
```

Type `exit`, `quit`, `q`, or `خروج` to end the session.

---

## Manual Testing

`test_cases.txt` contains the acceptance scenarios. Each case lists the input,
the expected behaviour, and the part of the system being tested. Run the
assistant with `python src/main.py` and watch the `[tool]` lines printed by
`src/callbacks.py`.

The cases cover:

- employee lookup in English and Arabic;
- access control when the ID or name is missing or does not match;
- returning all requested record fields (leave, deductions, bonus);
- company-directory questions through MongoDB search;
- web search for external information;
- support-ticket collection, validation and creation.

---

## MongoDB Atlas Setup

`notebooks/employees_to_mongodb.ipynb` prepares the company-directory vector
store. It:

1. Reads `employees_1.csv`.
2. Converts each employee row into one LangChain `Document`.
3. Embeds the chunks with the multilingual model
   `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions).
4. Uploads them to the `horizon.employees_chunks` collection.
5. Creates the Atlas vector index `employees_index`.

It is designed for Google Colab. Add `MONGODB_URI` to Colab Secrets and allow
the Colab IP in MongoDB Atlas Network Access before running it. Notebook
dependencies are installed by the first cell.

---

## Security and Privacy

- **Parameterized SQL** is used for all employee queries to prevent SQL
  injection.
- **ID + name matching** is required so an employee cannot read another
  employee's record with only a partial identifier.
- The assistant refuses requests for another employee's personal data.
- `.env` contains API keys and the MongoDB connection string and is excluded
  from Git.
- Support tickets are stored locally in `data/problems.csv`; handle this file as
  confidential company data.
- Tool failures are reported honestly; the assistant does not fabricate
  policies, balances, sources, or ticket details.

---

## Notes

- This is an internal company project; no public license is included.
- Keep `data/employees_1.csv` as the source of truth and rebuild
  `data/employees.db` if the CSV changes.
- `search_company_docs` is a directory search over employee chunks, not a
  policy-document RAG chain.
- The assignment PDF and the `.github/` folder are excluded from Git.
