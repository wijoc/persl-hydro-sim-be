"""
Personal Notes : 

Utils Directory

Contains functions that use given data to calculate or generate new data without changing the original input.
Rule: 
- If it acts as a generator, calculator, or performs a standalone action with immutable inputs, it belongs here.
"""

from .string_util import StringUtil

__all__ = [
    "StringUtil",
]