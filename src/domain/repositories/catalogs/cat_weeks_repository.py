from sqlalchemy import delete, update
from sqlmodel import func, or_, select, distinct, and_
from typing import List, Optional
import uuid
from datetime import datetime

class CatWeeksRepository:
    def __init__(self, model, session_manager) -> None:
        self.model = model
        self.session_manager = session_manager

    def search_years(self) -> List[str]:
        current_year = datetime.now().year
        query = (select(distinct(self.model.year)).where(self.model.year <= current_year))
        years = self.session_manager.session.exec(query).all()
        return [str(year) for year in years]
