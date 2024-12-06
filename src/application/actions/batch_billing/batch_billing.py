import json

from result import Err, Ok
from application.actions.custom_action import register_action
from domain.utils.batch_billing.extract.extract_info import build_invoices
from domain.utils.build_invoice import build_invoice_data
from domain.utils.response_message import OkMessage
from domain.utils.validation_batch import batch_validation
from infrastructure.session_transaction import session_transaction
from application.actions.invoice.invoice import process_invoice_data
# import pprint


# import logging

# from colorama import Fore, Style, init

# # Initialize colorama
# init(autoreset=True)

# # Define a custom logging formatter that adds colors
# class CustomFormatter(logging.Formatter):
#     # Colors for different log levels
#     FORMATS = {
#         logging.DEBUG: Fore.BLUE + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.INFO: Fore.GREEN + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.WARNING: Fore.YELLOW + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.ERROR: Fore.RED + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.CRITICAL: Fore.RED + Style.BRIGHT + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#     }

#     def format(self, record):
#         # Format the log message with colors
#         log_fmt = self.FORMATS.get(record.levelno)

#         # If the message contains long objects, pretty-print them without truncating
#         if isinstance(record.msg, (dict, list)):
#             # Pretty print the object without truncation
#             record.msg = pprint.pformat(record.msg, indent=2, width=80)
#         # For strings longer than 200 characters, just format but don't truncate
#         elif isinstance(record.msg, str):
#             record.msg = record.msg

#         formatter = logging.Formatter(log_fmt)
#         return formatter.format(record)
    
# # Get or create a logger
# logger = logging.getLogger("MyLogger")
# logger.setLevel(logging.DEBUG)

# # Check if the logger already has handlers, to avoid duplicate logs
# if not logger.handlers:
#     # Create a console handler and set its formatter
#     ch = logging.StreamHandler()
#     ch.setLevel(logging.DEBUG)
#     ch.setFormatter(CustomFormatter())

#     # Add the handler to the logger
#     logger.addHandler(ch)











# import logging
# from colorama import Fore, Style, init

# # Initialize colorama
# init(autoreset=True)

# # Define a custom logging formatter that adds colors
# class CustomFormatter(logging.Formatter):
#     # Colors for different log levels
#     FORMATS = {
#         logging.DEBUG: Fore.BLUE + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.INFO: Fore.GREEN + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.WARNING: Fore.YELLOW + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.ERROR: Fore.RED + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#         logging.CRITICAL: Fore.RED + Style.BRIGHT + "%(levelname)s: %(message)s" + Style.RESET_ALL,
#     }

#     def format(self, record):
#         # Format the log message with colors
#         log_fmt = self.FORMATS.get(record.levelno)

#         # If the message contains long objects, pretty-print them without truncating
#         if isinstance(record.msg, (dict, list)):
#             # Pretty print the object without truncation
#             record.msg = pprint.pformat(record.msg, indent=2, width=80)
#         # For strings longer than 200 characters, just format but don't truncate
#         elif isinstance(record.msg, str):
#             record.msg = record.msg

#         formatter = logging.Formatter(log_fmt)
#         return formatter.format(record)
    
# logger = logging.getLogger("MyLogger")
# logger.setLevel(logging.DEBUG)

# # Create a console handler and set its formatter
# ch = logging.StreamHandler()
# ch.setLevel(logging.DEBUG)
# ch.setFormatter(CustomFormatter())

# # Add the handler to the logger
# logger.addHandler(ch)



@register_action("billing-collect.batch-billing.load.in")
@session_transaction
def batch_billing_load(data, context):
    logger.fatal(f'-------------------------------- S T A R T I N G --------------------------------')
    logger.debug(f'0001 - hitting the LOAD action - Incoming DATA: \n\n {data}')
    try:
        session = context.get("session")
        errors = []

        data_dict = json.loads(json.dumps(data))

        logger.fatal(f'\n-------------------------------- N E X T --------------------------------\n')

        logger.debug(f'0002 - hitting the LOAD action - data_dict {data_dict}')

        result = batch_validation(session, data_dict["data"], errors)
        errors = result['errors']
        data_storage = result['data_storage']
        # token = str(uuid7())
        logger.warning(f'AFTER BATCH_VALIDATION FUNC,{data_storage}')

        if errors:
            return Ok(errors)

        return Ok([])
    except Exception as e:
        logger.error(f'Error: {e}')
        return Err(f"Unexpected error: x {str(e)}")


@register_action("billing-collect.batch-billing.build.in")
@session_transaction
def batch_billing_build(data, context):
    print('\n\n\nDATA BATCH\n',data)

    try:
        session = context.get("session")
        data_dict = json.loads(json.dumps(data))
        errors = []
        errors, data2 = build_invoices(session, json.loads(build_invoice_data(data_dict["data"])), errors)

        result = process_invoice_data(data2, context)
        if isinstance(result, Err):
            return result

        return Ok(OkMessage.SUCCESSFUL_OPERATION.value)

    except Exception as e:
        return Err(f"Unexpected error: {str(e)}")
