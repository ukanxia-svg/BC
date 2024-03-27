from result import Err, Ok
from domain.utils.constants import ErrorCode


def validation_data(attribute_list, data):
    try:
        for attribute in attribute_list:
            if data.get(attribute) == None:
                return False
    except Exception as e:
        return Err(ErrorCode.ATTRIBUTE_NOT_FOUND)


def validate_cuenta_terceros(data):

    try:
        if (
            data.get("rfc")
            and data.get("name")
            and data.get("cp")
            and data.get("address")
            and data.get("cat_regimenfiscal_sat_id")
        ):
            rfc = data.get("rfc")
            if rfc:
                if len(rfc) in (12, 13):
                    return True
                else:
                    return False
            else:
                return False
        else:
            return False

    except Exception as e:
        return Err(ErrorCode.NOT_VALID_CUENTA_TERCERO)


def validate_invoice_classification(data):
    try:
        if (
            data.cat_invoice_type_id
            and data.cat_invoice_subcategory_id
            and data.cat_invoice_operation_class_id
            and data.cat_payment_invoice_id
        ):
            return True
        else:
            return False
    except Exception as e:
        return Err(ErrorCode.NOT_VALID_CUENTA_TERCERO)
