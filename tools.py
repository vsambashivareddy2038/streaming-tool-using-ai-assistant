import ast
import operator
from datetime import datetime
from langchain.tools import tool
from pydantic import BaseModel, Field


class CalculatorInput(BaseModel):
    expression: str = Field(description="A mathematical expression using numbers and arithmetic operators.", min_length=1, max_length=100)


ALLOWED_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def safe_calculate(expression: str):
    tree = ast.parse(expression, mode="eval")

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise ValueError("Only numeric values are allowed.")
            return node.value
        if isinstance(node, ast.BinOp):
            operation = ALLOWED_OPERATORS.get(type(node.op))
            if operation is None:
                raise ValueError("Operator not allowed.")
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Exponent is too large.")
            return operation(left, right)
        if isinstance(node, ast.UnaryOp):
            operation = ALLOWED_OPERATORS.get(type(node.op))
            if operation is None:
                raise ValueError("Operation not allowed.")
            return operation(evaluate(node.operand))
        raise ValueError("Invalid mathematical expression.")

    result = evaluate(tree)
    if isinstance(result, float) and not float("-inf") < result < float("inf"):
        raise ValueError("Result is not finite.")
    if isinstance(result, (int, float)) and abs(result) > 10**100:
        raise ValueError("Result is too large.")
    return result


@tool(args_schema=CalculatorInput)
def calculate(expression: str) -> str:
    """Calculate using basic arithmetic. Do not use for code execution."""
    return str(safe_calculate(expression))


class NoteSearchInput(BaseModel):
    query: str = Field(description="Words or phrase to search in the signed-in user's saved notes.", min_length=2, max_length=100)


@tool(args_schema=NoteSearchInput)
def search_notes(query: str) -> str:
    """ Search the authenticated user's private saved notes
    and uploaded TXT, PDF, and DOCX documents.

    Use this tool automatically when answering educational
    questions that may relate to the user's study materials."""
    
    return "Note search is available in the authenticated Streamlit application."


@tool
def get_local_datetime() -> str:
    """Get the current date and time from the computer running this application."""
    return datetime.now().astimezone().isoformat()


def create_user_search_notes_tool(user_client, user_id):
    """Create a search tool scoped to the authenticated user's Supabase records."""
    @tool(args_schema=NoteSearchInput)
    def user_search_notes(query: str) -> str:
        """Search only the signed-in user's saved notes and uploaded documents."""
        response = (
            user_client.table("user_notes")
            .select("title,content,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(100)
            .execute()
        )
        needle = query.casefold().strip()
        matches = []
        for note in response.data or []:
            title = note.get("title", "")
            content = note.get("content", "")
            lines = [line.strip() for line in content.splitlines() if needle in line.casefold()]
            if needle in title.casefold():
                matches.insert(0, f"Title: {title}\n{content[:1200]}")
            elif lines:
                matches.append(f"Title: {title}\n" + "\n".join(lines[:5]))
            if len(matches) >= 5:
                break
        if not matches:
            return f"No matching content was found in your saved notes for: {query}"
        return "\n\n---\n\n".join(matches)

    return user_search_notes


TOOLS = [calculate, search_notes, get_local_datetime]
TOOL_REGISTRY = {selected_tool.name: selected_tool for selected_tool in TOOLS}
