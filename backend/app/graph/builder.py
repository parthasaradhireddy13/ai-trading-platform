from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from app.graph.state import TradingState
from app.graph.nodes import (
    market_data_node,
    quant_node,
    pattern_node,
    news_node,
    sentiment_node,
    signal_node,
    risk_node,
    proposal_node,
)


def create_trading_workflow():
    """Builds and compiles the multi-agent trading research graph."""
    builder = StateGraph(TradingState)

    builder.add_node("market_data_agent", market_data_node)
    builder.add_node("quant_agent", quant_node)
    builder.add_node("pattern_agent", pattern_node)
    builder.add_node("news_agent", news_node)
    builder.add_node("sentiment_agent", sentiment_node)
    builder.add_node("signal_agent", signal_node)
    builder.add_node("risk_agent", risk_node)
    builder.add_node("proposal_agent", proposal_node)

    # Fixed Order: signal_agent runs BEFORE risk_agent so risk knows BUY vs SELL
    builder.add_edge(START, "market_data_agent")
    builder.add_edge("market_data_agent", "quant_agent")
    builder.add_edge("quant_agent", "pattern_agent")
    builder.add_edge("pattern_agent", "news_agent")
    builder.add_edge("news_agent", "sentiment_agent")
    builder.add_edge("sentiment_agent", "signal_agent")
    builder.add_edge("signal_agent", "risk_agent")
    builder.add_edge("risk_agent", "proposal_agent")
    builder.add_edge("proposal_agent", END)

    checkpointer = MemorySaver(serde=JsonPlusSerializer(pickle_fallback=True))
    return builder.compile(checkpointer=checkpointer)


trading_graph = create_trading_workflow()