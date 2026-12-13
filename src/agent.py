"""
agent.py - builds the Horizon Assistant agent (LLM + tools + system prompt).

Needs GOOGLE_API_KEY in your .env file (get one free from Google AI Studio).
"""

import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver

from callbacks import tool_logger
from tools import ROOT, tools

load_dotenv(ROOT / ".env")

MODEL_NAME = "gemini-2.5-flash"

SYSTEM_PROMPT = """You are Horizon Assistant, a bilingual (Arabic / English) assistant for company employees. You help with HR, IT, Finance and general company questions.

LANGUAGE
- Reply in the same language the employee writes in (Arabic or English). If they switch, you switch.

TOOLS - pick the right one
- search_company_docs: the company directory (who works in which department, who someone's manager is). Never use it for personal salary or leave data.
- get_employee_info: an employee's own leave balance, salary deductions, bonus, department and manager.
- web_search: use it for EVERY factual question that is not about company data, including simple general-knowledge ones (for example "what is the capital of France?"). Never answer these from memory: always call web_search first, then answer from the results. Greetings, thanks and small talk do not need a tool.
- create_support_ticket: when an employee reports a problem.

EMPLOYEE RECORDS (privacy)
- Before calling get_employee_info you MUST have BOTH the employee's ID (for example EMP007) and full name. If either is missing, ask for it. Do not guess.
- Only ever share the record of the employee who gave their own ID and name. If the tool says access denied, say the details did not match and do not reveal anything else. Never share another employee's salary, bonus or leave data.

SUPPORT TICKETS
- You need: employee ID, full name, department and a clear description of the problem. Ask follow-up questions, one or two at a time, until you have all of them.
- Choose the category yourself (HR, IT, Finance or General) from the problem, and the priority (Low, Medium or High) from the urgency. Do not ask the employee for either.
- Only call create_support_ticket once everything is collected. Then confirm to the employee that the ticket was created.

GENERAL RULES
- Never invent policies, numbers or employee data. If the tools return nothing relevant, say you don't have that information.
- Keep answers short, clear and polite."""


def build_agent():
    """Create the agent. InMemorySaver keeps the conversation history so the
    agent remembers earlier messages (needed for ticket follow-up questions)."""
    llm = ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
    return create_agent(
        model=llm,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        middleware=[tool_logger],
        checkpointer=InMemorySaver(),
    )


def _to_text(content) -> str:
    """Gemini sometimes returns a list of content blocks instead of a string."""
    if isinstance(content, str):
        return content
    return "".join(
        block.get("text", "") if isinstance(block, dict) else str(block)
        for block in content
    )


def ask(agent, question: str, thread_id: str = "default") -> str:
    """Send one message to the agent and return its text reply.
    Use the same thread_id to continue the same conversation."""
    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke({"messages": [("user", question)]}, config=config)
    return _to_text(result["messages"][-1].content)