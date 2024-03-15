from result import Err, Ok
from domain.utils.constants import ErrorCode

def validation_data(attribute_list, data):
    try:
        for attribute in attribute_list:
            if data.get(attribute) == None:
                return False
    except Exception as e:
        return Err(ErrorCode.ATTRIBUTE_NOT_FOUND)