"""
tools.py - the 4 tools used by the Horizon Assistant agent.

1. search_company_docs   -> semantic search (RAG) in MongoDB Atlas
2. web_search            -> internet search (DuckDuckGo, no API key needed)
3. get_employee_info     -> SQLite lookup with SQL access control
4. create_support_ticket -> append a support ticket to data/problems.csv
"""

import csv
import os
import sqlite3
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.tools import tool

# ---------------------------------------------------------------- paths/config
ROOT = Path(__file__).resolve().parent.parent      # Horizon-Assistant/
DB_PATH = ROOT / "data" / "employees.db"
TICKETS_PATH = ROOT / "data" / "problems.csv"

load_dotenv(ROOT / ".env")

DB_NAME = "horizon"
COLLECTION_NAME = "employees_chunks"
INDEX_NAME = "employees_index"
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TOP_K = 1     # how many search results search_company_docs returns (1 = best match only)

TICKET_FIELDS = [
    "employee_id", "employee_name", "department", "problem_description",
    "category", "priority", "status", "submission_date",
]
CATEGORIES = {"hr": "HR", "it": "IT", "finance": "Finance", "general": "General"}
PRIORITIES = ["Low", "Medium", "High"]

# Everything below is created on first use (connecting and loading the model is slow).
_collection = None
_vector_store = None
_names = None


def _get_collection():
    global _collection
    if _collection is None:
        from pymongo import MongoClient

        _collection = MongoClient(os.getenv("MONGODB_URI"))[DB_NAME][COLLECTION_NAME]
    return _collection


def _get_vector_store():
    global _vector_store
    if _vector_store is None:
        from langchain_huggingface import HuggingFaceEmbeddings
        from langchain_mongodb import MongoDBAtlasVectorSearch

        _vector_store = MongoDBAtlasVectorSearch(
            collection=_get_collection(),
            embedding=HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL),
            index_name=INDEX_NAME,
            relevance_score_fn="cosine",
        )
    return _vector_store


def _get_names():
    """All employee names in the collection (loaded once)."""
    global _names
    if _names is None:
        _names = _get_collection().distinct("employee_name")
    return _names


# ------------------------------------------------------------------- tool 1
@tool
def search_company_docs(query: str) -> str:
    """Search the company's internal knowledge base (semantic search) and return
    the best matching entry. Use it for company directory questions such as who
    someone's manager is or which department someone works in."""
    try:
        # 1) If the question contains an employee's full name, look that person up
        #    exactly. Semantic search is weak at names (it may return a similar one).
        matched = [n for n in _get_names() if n.lower() in query.lower()]
        if matched:
            docs = _get_collection().find({"employee_name": {"$in": matched}}, {"text": 1})
            texts = [d["text"] for d in docs]
            if texts:
                return "\n\n".join(texts)

        # 2) Otherwise use semantic search (e.g. "who works in HR?").
        results = _get_vector_store().similarity_search(query, k=TOP_K)
    except Exception as e:
        return f"Company search failed: {e}"

    if not results:
        return "No relevant company information was found."
    return "\n\n".join(r.page_content for r in results)


# ------------------------------------------------------------------- tool 2
@tool
def web_search(query: str) -> str:
    """Search the internet for external or up-to-date information that is not
    available in the company's internal data. Returns titles, snippets and links."""
    try:
        from ddgs import DDGS

        results = DDGS().text(query, max_results=5)
    except Exception as e:
        return f"Web search failed: {e}"

    if not results:
        return "No web results were found."
    return "\n\n".join(
        f"{r['title']}\n{r['body']}\nSource: {r['href']}" for r in results
    )


# ------------------------------------------------------------------- tool 3
@tool
def get_employee_info(employee_id: str, employee_name: str) -> str:
    """Get an employee's personal record: department, manager, annual leave
    (entitlement, used, remaining), salary deductions and bonus. Requires BOTH the
    employee ID (e.g. EMP007) and the full name. An employee can only see their
    own record."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Access control: the query only matches when ID AND name belong together.
    # "?" placeholders (parameterized query) also prevent SQL injection.
    row = conn.execute(
        "SELECT * FROM employees "
        "WHERE employee_id = ? AND LOWER(employee_name) = LOWER(?)",
        (employee_id.strip().upper(), employee_name.strip()),
    ).fetchone()
    conn.close()

    if row is None:
        return "Access denied: the employee ID and name do not match any record."

    return (
        f"Employee: {row['employee_name']} ({row['employee_id']})\n"
        f"Department: {row['department']}\n"
        f"Manager: {row['manager']}\n"
        f"Annual leave entitlement: {row['annual_leave_entitlement']} days\n"
        f"Used leave: {row['used_leave_days']} days\n"
        f"Remaining leave: {row['remaining_leave_days']} days\n"
        f"Salary deductions: {row['salary_deductions_egp']} EGP\n"
        f"Bonus: {row['bonus_egp']} EGP"
    )


# ------------------------------------------------------------------- tool 4
@tool
def create_support_ticket(
    employee_id: str,
    employee_name: str,
    department: str,
    problem_description: str,
    category: str,
    priority: str,
) -> str:
    """Create a support ticket for the relevant department. Only call this after
    the employee has given their ID, name, department and a clear description of
    the problem; ask follow-up questions first if anything is missing.
    category must be one of: HR, IT, Finance, General.
    priority must be one of: Low, Medium, High."""
    # Ask the agent to collect whatever is still missing.
    missing = [
        name for name, value in [
            ("employee_id", employee_id),
            ("employee_name", employee_name),
            ("department", department),
            ("problem_description", problem_description),
        ] if not value or not value.strip()
    ]
    if missing:
        return f"Cannot create the ticket yet. Ask the employee for: {', '.join(missing)}."

    category = CATEGORIES.get(category.strip().lower())
    if category is None:
        return "Invalid category. Use one of: HR, IT, Finance, General."
    priority = priority.strip().title()
    if priority not in PRIORITIES:
        return f"Invalid priority '{priority}'. Use one of: {', '.join(PRIORITIES)}."

    row = {
        "employee_id": employee_id.strip().upper(),
        "employee_name": employee_name.strip(),
        "department": department.strip(),
        "problem_description": problem_description.strip(),
        "category": category,
        "priority": priority,
        "status": "Open",
        "submission_date": date.today().isoformat(),
    }

    is_new_file = not TICKETS_PATH.exists() or TICKETS_PATH.stat().st_size == 0
    with open(TICKETS_PATH, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=TICKET_FIELDS)
        if is_new_file:
            writer.writeheader()
        writer.writerow(row)

    return (
        f"Ticket created successfully: {category} department, "
        f"priority {priority}, status Open."
    )


# Imported by agent.py
tools = [search_company_docs, web_search, get_employee_info, create_support_ticket]