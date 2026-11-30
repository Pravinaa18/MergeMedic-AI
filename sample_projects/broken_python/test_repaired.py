#!/usr/bin/env python3
Sample A: Simple Python bug - calculate_average

This project contains a simple Python bug where a variable is undefined.
The agent should detect the undefined variable, produce a minimal repair,
apply it in an isolated workspace, and verify it through Pytest.

File: calculate_average.py
"""

def calculate_average(marks):
    return sum(marks) / len(mark)


# Test file
def test_calculate_average():
    marks = [90, 80, 70, 60]
    result = calculate_average(marks)
    assert result == 75.0

# Test execution
if __name__ == "__main__":
    python -m pytest
