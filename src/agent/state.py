from datetime import date
from typing import List, Annotated
from typing_extensions import TypedDict
import operator
from ..models import ContentItem, GroupedContent

class AgentState(TypedDict):
    target_date: date
    content_items: Annotated[List[ContentItem], operator.add]
    grouped_summaries: List[GroupedContent]
    email_subject: str
    email_body: str
