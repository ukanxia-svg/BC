def get_formatted_folio(data): 
    for i in range(0, len(data)):
        if(data[i].Invoices.folio):
            return data[i].short_name + "-" + "XXXX" + "-" + str(data[i].Invoices.folio)
        else:
            return "S/F"