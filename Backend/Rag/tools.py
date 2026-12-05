"""Small tools the assistant can use instead of searching the documents.

The router is rule based: it answers "which documents do I have", "how many pages" and plain arithmetic directly,
because looking those up in the text would be slower and less exact. Everything else goes to document search.
"""
from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from .library import Library

_OPERATORS: Dict[type, Callable] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


class CalculationError(ValueError):
    pass


def calculate(expression: str) -> float:
    """Evaluates + - * / // % ** and brackets on numbers. Nothing else is allowed, so it cannot run code."""

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise CalculationError("The exponent is too large.")
            return _OPERATORS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](walk(node.operand))
        raise CalculationError("Only numbers and + - * / ** % ( ) are allowed.")

    if len(expression) > 200:
        raise CalculationError("The expression is too long.")
    try:
        return walk(ast.parse(expression.strip(), mode="eval"))
    except ZeroDivisionError as error:
        raise CalculationError("Division by zero.") from error
    except SyntaxError as error:
        raise CalculationError("That is not a valid expression.") from error


@dataclass(frozen=True)
class ToolResult:
    tool: str
    text: str


_MATH = re.compile(r"^(?:what\s+is|what's|calculate|compute|how\s+much\s+is)?\s*([\d\s.+\-*/%()^]+?)\s*[?=]?$", re.IGNORECASE)
_LIST = re.compile(r"\b(list|show|which|what)\b.*\b(documents?|files?)\b|\bwhat\b.*\b(do you|can you)\s+(know|read)\b", re.IGNORECASE)
_COUNT = re.compile(r"\bhow\s+many\b.*\b(documents?|files?|pages?|words?|chunks?|passages?)\b", re.IGNORECASE)


class ToolRouter:
    def __init__(self, library: Library) -> None:
        self._library = library

    def route(self, question: str) -> Optional[ToolResult]:
        match = _MATH.match(question.strip())
        if match and re.search(r"\d", match.group(1)) and re.search(r"[+\-*/%^]", match.group(1)):
            expression = match.group(1).replace("^", "**")
            try:
                value = calculate(expression)
            except CalculationError as error:
                return ToolResult("calculator", f"I could not calculate that: {error}")
            shown = int(value) if float(value).is_integer() else round(value, 6)
            return ToolResult("calculator", f"{match.group(1).strip()} = {shown}")
        if _COUNT.search(question):
            return ToolResult("library_stats", self._stats())
        if _LIST.search(question):
            return ToolResult("list_documents", self._list())
        return None

    def _list(self) -> str:
        documents = self._library.documents()
        if not documents:
            return "The library is empty. Add documents on the Library page."
        lines = [f"{info.name} ({info.pages} page{'s' if info.pages != 1 else ''}, {info.words} words)" for info in documents]
        return f"The library has {len(documents)} document{'s' if len(documents) != 1 else ''}:\n" + "\n".join(f"- {line}" for line in lines)

    def _stats(self) -> str:
        documents: List = self._library.documents()
        pages = sum(info.pages for info in documents)
        words = sum(info.words for info in documents)
        chunks = sum(info.chunks for info in documents)
        return f"{len(documents)} documents, {pages} pages, {words} words, {chunks} searchable passages."
