from sqlalchemy import delete, update
from sqlmodel import func, or_, select, distinct, and_
from typing import List, Optional
import uuid


class CatYearsRepository:
    def __init__(self, model, session_manager) -> None:
        self.model = model
        self.session_manager = session_manager

    def search_years(self) -> List[str]:

        query = (select(distinct(self.model.year)))
        print('QUERY',str(query))
        years = self.session_manager.session.exec(query).all()
        return [str(year) for year in years]
