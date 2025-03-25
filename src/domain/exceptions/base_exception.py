import logging

logger = logging.getLogger(__name__)

class BaseException(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(message)
        logger.error("Exception occurred: %s", message)
    
    def __str__(self):
        return self.message