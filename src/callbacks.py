"""
callbacks.py - logs every tool call the agent makes (tool name, input, output).

Implemented as LangChain middleware: it wraps each tool call, so we can print
what goes in and what comes out. Handy for the demo.
"""

from langchain.agents.middleware import wrap_tool_call

SHOW_LOGS = True    # set to False to hide the [tool] lines in the terminal


def _short(text, limit=300):
    text = str(text)
    return text if len(text) <= limit else text[:limit] + "..."


@wrap_tool_call
def tool_logger(request, handler):
    call = request.tool_call
    header = f"\n  [tool] {call['name']}\n  [input] {call['args']}"

    try:
        result = handler(request)          # run the real tool
    except Exception as e:
        if SHOW_LOGS:
            print(f"{header}\n  [error] {e}\n")
        raise

    if SHOW_LOGS:
        # One single print per call, so parallel tool calls don't mix their lines.
        output = _short(getattr(result, "content", result))
        print(f"{header}\n  [output] {output}\n")
    return result