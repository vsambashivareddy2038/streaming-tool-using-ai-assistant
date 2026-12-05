import ast
import operator
from datetime import datetime
from pathlib import Path
from langchain.tools import tool
from pydantic import BaseModel, Field

class CalculatorInput(BaseModel):
    expression: str= Field(description="A mathematical expression using numbers and arithmetic expressions",
                           min_length=1,
                           max_length=100)
ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

def safe_calculate(expression: str):
    tree = ast.parse(expression, mode='eval')

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError("Only numeric values are allowed.")

        if isinstance(node, ast.BinOp):
            operation = ALLOWED_OPERATORS.get(type(node.op))

            if operation is None:
                raise ValueError("Operator not allowed")

            left = evaluate(node.left)
            right = evaluate(node.right)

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

    if isinstance(result, float) and not float('-inf') < result < float('inf'):
        raise ValueError("Result is not finite.")

    if isinstance(result, (int, float)) and abs(result) > 10**100:
        raise ValueError("Result is too large.")

    return result


@tool(args_schema=CalculatorInput)
def calculate(expression: str) -> str:
    """Calculate a mathematical expression using basic arithmetic.

    Use for addition, subtraction, multiplication, division and powers.
    Do not use for general programming or code execution,
    """
    return str(safe_calculate(expression))



class NoteSearchInput(BaseModel):
    query: str = Field(
        descripton= "Words or phrase to search for in the user's study notes",
        min_length=2,
        max_length=100
    )

@tool(args_schema=NoteSearchInput)
def search_notes(query: str) -> str:
    """Search the local notes/study_notes.txt file for matching lines.
    
    Use when the user asks about inforamation in their saved study notes.
    """
    file_path = Path("notes/study_notes.txt")

    if not file_path.exists():
        return "The notes file does not exist yet."

    lines = file_path.read_text(encoding='utf-8').splitlines()
    matches = [
        line for line in lines
        if query.lower() in line.lower()
    ]

    if not matches:
        return f"No lines matching '{query}' were found."

    return "\n".join(matches[:10])



class EmptyInput(BaseModel):
    pass

@tool(args_schema=EmptyInput)
def get_local_datetime() -> str:
    """Get the current date and time from the computer running this application."""
    return datetime.now().astimezone().isoformat


TOOLS = [calculate, search_notes, get_local_datetime]

TOOL_REGISTRY = {
    tool.name: tool
    for tool in TOOLS
}