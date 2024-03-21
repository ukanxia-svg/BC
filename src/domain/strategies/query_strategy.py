from abc import ABC, abstractmethod


class QueryStrategy(ABC):
    @abstractmethod
    def apply(self, query_builder):
        pass
