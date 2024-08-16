from domain.utils.replace_to_str import replace_to_str
from domain.utils.status_enums import DocumentTypes

def set_formatted_folio(data, datatype):
    if(replace_to_str(datatype) == DocumentTypes.FACTURA.value):
        for i in range(0, len(data)):
            if(data[i].get("folio")):
                data[i].InvoiceFixData.formatted_folio = str(data[i].company_short_name) + "-" + str(data[i].cat_series_short_name) + "-" + str(data[i].folio)
    elif(replace_to_str(datatype) == DocumentTypes.NOTA_CREDITO.value):
        for i in range(0, len(data)):
            if(data[i].get("number")):
                data[i].CreditNoteFixedData.formatted_folio = str(data[i].company_short_name) + "-" + str(data[i].cat_series_short_name) + "-" + str(data[i].number)

    return data