"""
LangGraph StateGraph definition for the Hunger Hotspot normalization pipeline.
Defines the linear graph: read_file -> map_columns -> extract_data -> normalize
-> generate_output -> validate -> END
"""

from langgraph.graph import StateGraph, END

from state import HotspotState
from nodes.file_reader import run_file_reader
from nodes.column_mapper import run_column_mapper
from nodes.data_extractor import run_data_extractor
from nodes.normalizer import run_normalizer
from nodes.output_generator import run_output_generator
from nodes.validator import run_validator


def build_graph():
    """Build and compile the LangGraph StateGraph."""
    workflow = StateGraph(HotspotState)

    # Add nodes
    workflow.add_node("read_file", run_file_reader)
    workflow.add_node("map_columns", run_column_mapper)
    workflow.add_node("extract_data", run_data_extractor)
    workflow.add_node("normalize", run_normalizer)
    workflow.add_node("generate_output", run_output_generator)
    workflow.add_node("validate", run_validator)

    # Linear edges
    workflow.set_entry_point("read_file")
    workflow.add_edge("read_file", "map_columns")
    workflow.add_edge("map_columns", "extract_data")
    workflow.add_edge("extract_data", "normalize")
    workflow.add_edge("normalize", "generate_output")
    workflow.add_edge("generate_output", "validate")
    workflow.add_edge("validate", END)

    return workflow.compile()


# Compile the graph at module level for reuse
hotspot_graph = build_graph()
