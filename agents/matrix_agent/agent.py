from google.adk.agents import Agent

from backend import config

from .prompt import INSTRUCTION
from .tools import TOOLS

root_agent = Agent(
    name="matrix_agent",
    model=config.GEMINI_MODEL,
    description="Finds a product class in the mother matrix, follows its link to the AV file and explains the data.",
    instruction=INSTRUCTION,
    tools=TOOLS,
)
