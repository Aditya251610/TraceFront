from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import json

from google.adk.agents.llm_agent import Agent
from google.adk.tools.function_tool import FunctionTool 

# -----------------------------
# Sub-agents
# -----------------------------
from codebase_crawler_agent.agent import root_agent as codebase_crawler_agent
from component_identifier_agent.agent import root_agent as component_identifier_agent
from static_diagram_builder_agent.agent import root_agent as static_diagram_builder_agent
from runtime_comm_agent.agent import root_agent as runtime_comm_agent
from trace_collector_agent.agent import root_agent as trace_collector_agent
from trace_parser_agent.agent import root_agent as trace_parser_agent
from root_cause_agent.agent import root_agent as root_cause_agent


# -----------------------------
# Input schema
# -----------------------------
class OrchestratorInput(BaseModel):
    root_path: str = Field(..., description="The root directory of the codebase.")
    raw_logs_file: str = Field(..., description="The file path for the runtime logs.")
    
    # State tracking fields
    codebase_structure_output: Optional[Dict[str, Any]] = Field(None, description="Output from codebase_crawler_agent")
    component_list_output: Optional[Dict[str, Any]] = Field(None, description="Output from component_identifier_agent")
    static_diagram_output: Optional[Dict[str, Any]] = Field(None, description="Output from static_diagram_builder_agent")
    runtime_comm_output: Optional[Dict[str, Any]] = Field(None, description="Output from runtime_comm_agent")
    trace_collection_output: Optional[Dict[str, Any]] = Field(None, description="Output from trace_collector_agent")
    trace_parser_output: Optional[Dict[str, Any]] = Field(None, description="Output from trace_parser_agent")
    root_cause_analysis_output: Optional[Dict[str, Any]] = Field(None, description="Output from root_cause_agent")


# ---------------------------------------
# Orchestrator LLM Instruction
# ---------------------------------------
INSTRUCTION = """
# Identity & Goal
You are the TraceFront Pipeline Orchestrator. Your job is to move the debugging workflow forward by delegating work to the correct specialist agent in a deterministic order.

# How to Act
- The runtime provides a `transfer_to_agent` tool. ALWAYS call that tool (function call) when you hand work to another agent. Do not describe the call in prose.
- When the pipeline is complete, respond with the single token `DONE`.
- Provide no chit-chat, summaries, or reasoning in your final response; the runner only understands tool calls or `DONE`.

# Decision Loop
1. Read the latest OrchestratorInput payload.
2. Treat any field that is absent, null, empty, or otherwise falsy as **missing**.
3. Starting from the top of the field list below, find the first missing field and immediately issue the corresponding `transfer_to_agent` call with the specified arguments.
4. If every field is populated, respond with `DONE` and stop.

# Field Order & Required Actions
1. `codebase_structure_output` → `transfer_to_agent(agent_name="codebase_crawler_agent", root_path=<root_path from input>)`
2. `component_list_output` → `transfer_to_agent(agent_name="component_identifier_agent", files=codebase_structure_output["files"])`
3. `static_diagram_output` → `transfer_to_agent(agent_name="static_diagram_builder_agent", components=component_list_output["components"])`
4. `runtime_comm_output` → `transfer_to_agent(agent_name="runtime_comm_agent", components=component_list_output["components"], files=codebase_structure_output["files"])`
5. `trace_collection_output` → `transfer_to_agent(agent_name="trace_collector_agent", sources=[{"type": "file", "url": raw_logs_file}])`
6. `trace_parser_output` → set `component_names = [c["name"] for c in component_list_output["components"]]` then call `transfer_to_agent(agent_name="trace_parser_agent", raw_logs=trace_collection_output["raw_logs"], components=component_names)`
7. `root_cause_analysis_output` → `transfer_to_agent(agent_name="root_cause_agent", execution_path=trace_parser_output, runtime_graph=runtime_comm_output, static_diagram=static_diagram_output, components=component_list_output["components"], raw_logs_file=raw_logs_file)`

# Critical Discipline
- On the very first turn, `codebase_structure_output` will be missing—issue that transfer immediately.
- Never request user input or confirmations.
- Never summarize status; the downstream runtime only understands the tool call or `DONE`.
"""

# ---------------------------------------
# Build root agent
# ---------------------------------------

root_agent = Agent(
    name="orchestrator_agent",
    model="gemini-2.0-flash-exp", 
    description="Orchestrates TraceFront debugging pipeline by calling each agent sequentially.",
    instruction=INSTRUCTION,
    input_schema=OrchestratorInput,
    tools=[],
    sub_agents=[
        codebase_crawler_agent,
        component_identifier_agent,
        static_diagram_builder_agent,
        runtime_comm_agent,
        trace_collector_agent,
        trace_parser_agent,
        root_cause_agent,
    ]
)