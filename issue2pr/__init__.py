"""Issue2PR — an agentic AI contributor for open-source Go projects.

A hybrid system: a deterministic outer pipeline (fetch issue -> prepare repo ->
locate -> plan -> apply fix -> validate -> PR summary) wrapping an agentic inner
tool-loop that the LLM drives to actually find and edit the code.
"""

__version__ = "0.1.0"
