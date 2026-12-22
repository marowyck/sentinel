import yaml

from app.domain.invoice import Invoice


class Repository:
    def __init__(self):
        self.items = []

    def add(self, invoice: Invoice):
        self.items.append(yaml.safe_dump(invoice.total()))


def _forgotten():
    return None
