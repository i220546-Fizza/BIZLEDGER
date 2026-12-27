"""Short calls to the API of one company, for the document tests."""

import io

from pypdf import PdfReader

from app.core.config import get_settings

LINE = {"description": "Tote bag", "quantity": "10", "unit": "pcs", "unit_price": "100"}


class Office:
    """One company with an admin, a customer and a tax rate, and short calls to its API."""

    def __init__(self, world):
        self.world = world
        self.company = world.everfine
        self.company.ntn, self.company.strn = "SELLER-NTN", "SELLER-STRN"
        self.company.address, self.company.phone = "1 Test Road\nTest City", "0300, 0301"
        world.session.commit()
        self.base = f"/api/v1/companies/{self.company.id}"
        self.headers = world.person("admin@example.com", self.company, "company_admin")
        self.today = get_settings().today()
        self.customer = self.post(
            "customers",
            {"name": "Buyer", "business_name": "Buyer Ltd", "billing_address": "9 Old Street"},
        )
        self.add_rate("10", "2020-01-01")

    def add_rate(self, rate, start, category="standard"):
        body = {"tax_category": category, "rate": rate, "effective_from": start}
        return self.post("settings/tax-rates", body)

    def request(self, method, path, body=None, *, status=200, headers=None):
        response = self.world.client.request(
            method, f"{self.base}/{path}", headers=headers or self.headers, json=body
        )
        assert response.status_code == status, response.text
        return response

    def post(self, path, body=None, status=201, **kwargs):
        return self.request("POST", path, body, status=status, **kwargs).json()

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs).json()

    def content(self, **fields):
        return {
            "kind": "sales_tax",
            "customer_id": self.customer["id"],
            "issue_date": str(self.today),
            "items": [LINE],
        } | fields

    def draft(self, **fields):
        return self.post("invoices", self.content(**fields))

    def act(self, invoice, action, status=200, headers=None, **body):
        path = f"invoices/{invoice['id']}/{action}"
        body = {"version": invoice["version"]} | body
        return self.post(path, body, status=status, headers=headers)

    def approved(self, **fields):
        return self.act(self.draft(**fields), "approve")

    def pdf(self, path) -> PdfReader:
        response = self.request("GET", f"{path}/pdf")
        assert response.headers["content-type"] == "application/pdf"
        return PdfReader(io.BytesIO(response.content))

    def pdf_text(self, path) -> str:
        return self.pdf_text_at(f"{path}/pdf")

    def pdf_text_at(self, path) -> str:
        pages = PdfReader(io.BytesIO(self.request("GET", path).content)).pages
        return "\n".join(page.extract_text() for page in pages)


def error(body) -> str:
    return body["error"]["code"]
