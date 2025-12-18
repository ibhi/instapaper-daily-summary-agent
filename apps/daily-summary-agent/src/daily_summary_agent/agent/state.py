import operator
from datetime import date
from typing import Annotated, List

from typing_extensions import TypedDict

from daily_summary_agent.models import ContentItem, GroupedContent


class AgentState(TypedDict):
    target_date: date
    content_items: Annotated[List[ContentItem], operator.add]
    grouped_summaries: List[GroupedContent]
    email_subject: str
    email_body: str
