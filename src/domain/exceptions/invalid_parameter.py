from domain.exceptions.base_exception import BaseException

class InvalidParameterException(BaseException):
    def __init__(self, message):
        super().__init__(message)