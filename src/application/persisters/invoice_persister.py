

class InvoicePersister:
    def __init__(self, repositories: dict):
        self.repositories = repositories

    def save(self, aggregate):
        invoice_repo = self.repositories["invoice"]
        fixed_data_repo = self.repositories["invoice_fixed_data"]
        detail_repo = self.repositories["invoice_details"]
        session = self.repositories["session"]

        try:
            invoice_repo.insert(aggregate.invoice)
            fixed_data_repo.insert(aggregate.fixed_data)

            for detail in aggregate.details:
                detail.invoice_id = aggregate.invoice.invoice_id
                detail_repo.insert(detail)
                
            session.session.commit()

        except Exception as e:
            session.session.rollback()
            raise e
