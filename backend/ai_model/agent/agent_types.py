from enum import Enum

class AgentIntent(str, Enum):
    INFORMATION = "information"
    FOLLOW_UP = "follow_up"
    COMPARISON = "comparison"
    METRIC_LOOKUP = "metric_lookup"
    SUMMARY = "summary"
    REASONING = "reasoning"
    GREETING = "greeting"
    CHITCHAT = "chitchat"
    OUT_OF_SCOPE = "out_of_scope"
    FACT_LOOKUP = "fact_lookup"
