from domain.utils.replace_to_str import replace_to_str

def get_formatted_folio(data, datatype):
    for i in range(0, len(data)):
        if(data[i].folio):
            data[i].InvoiceFixData.formatted_folio = data[i].short_name + "-" + "XXXX" + "-" + str(data[i].folio)
        else:
            data[i].InvoiceFixData.formatted_folio = "S/F"

    return data