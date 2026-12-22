"""Domain model."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.infrastructure.repository import Repository


class Invoice:
    def __init__(self, lines):
        self.lines = lines

    def total(self):
        return sum(line.amount for line in self.lines)

    def describe(self, customer):
        return " ".join(
            [
                customer.title,
                customer.first_name,
                customer.last_name,
                customer.street,
                customer.city,
                customer.country,
                customer.zip_code,
            ]
        )


def store(invoice, repository: "Repository"):
    repository.add(invoice)
