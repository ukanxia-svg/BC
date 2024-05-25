from domain.utils.replace_to_str import replace_to_str
from domain.utils.status_enums import DocumentTypes

def get_formatted_folio(data, datatype):
    if(replace_to_str(datatype) == DocumentTypes.FACTURA.value):
        for i in range(0, len(data)):
            if(data[i].folio):
                data[i].InvoiceFixData.formatted_folio = data[i].short_name + "-" + data[i].short_name_1 + "-" + str(data[i].folio)
            else:
                data[i].InvoiceFixData.formatted_folio = "S/F"
    elif(replace_to_str(datatype) == DocumentTypes.NOTA_CREDITO.value):
        for i in range(0, len(data)):
            if(data[i].number):
                data[i].CreditNoteFixedData.formatted_folio = data[i].short_name + "-" + data[i].short_name_1 + "-" + str(data[i].number)
            else:
                data[i].CreditNoteFixedData.formatted_folio = "S/F"

    return data