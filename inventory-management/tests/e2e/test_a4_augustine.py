"""A4 end-to-end tests: stock movements through the web UI (Augustine Osezua).

Workflow covered: a clerk sets up a product and a supplier, then records stock
movements on the Transactions page and checks the result on the Products page.

* Success: receiving stock (IN, with a supplier) and then shipping some out
  (OUT) adds a transaction row each time and updates the product's quantity
  on hand.
* Boundary: a movement of 0 units is refused by the form, leaving stock and
  history unchanged, while 1 unit (the smallest allowed amount) is accepted.

The app keeps its data in memory and every test shares the same running
server, so each test creates its own product and supplier with unique
SKUs/emails and only looks at rows that belong to them.
"""

import re
import uuid

from playwright.sync_api import Locator, Page, expect


# ---------------------------------------------------------------------------
# Helpers: each one performs a user action through the UI.
# ---------------------------------------------------------------------------


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def add_product(page: Page, name: str, sku: str, unit_price: str, quantity: str) -> int:
    """Fill in the Add a Product form and return the new product's ID."""
    page.goto("/ui/products")
    page.get_by_label("Name").fill(name)
    page.get_by_label("SKU").fill(sku)
    page.get_by_label("Unit Price").fill(unit_price)
    page.get_by_label("Quantity on Hand").fill(quantity)
    page.get_by_role("button", name="Add Product").click()

    row = page.get_by_role("row").filter(has_text=sku)
    expect(row).to_have_count(1)
    return int(row.locator("td").nth(0).inner_text())


def add_supplier(page: Page, name: str, email: str) -> int:
    """Fill in the Add a Supplier form and return the new supplier's ID."""
    page.goto("/ui/suppliers")
    page.get_by_label("Name").fill(name)
    page.get_by_label("Contact Email").fill(email)
    page.get_by_role("button", name="Add Supplier").click()

    row = page.get_by_role("row").filter(has_text=email)
    expect(row).to_have_count(1)
    return int(row.locator("td").nth(0).inner_text())


def fill_movement(page: Page, product_id: int, tx_type: str, quantity: int, supplier_id: int | None = None) -> None:
    """Open the Transactions page and fill in (but do not submit) the form."""
    page.goto("/ui/transactions")
    page.get_by_label("Product ID").fill(str(product_id))
    page.get_by_label("Type").select_option(tx_type)
    page.get_by_label("Quantity", exact=True).fill(str(quantity))
    if supplier_id is not None:
        page.get_by_label("Supplier ID").fill(str(supplier_id))


def record_movement(page: Page, product_id: int, tx_type: str, quantity: int, supplier_id: int | None = None) -> None:
    fill_movement(page, product_id, tx_type, quantity, supplier_id)
    page.get_by_role("button", name="Record").click()
    expect(page).to_have_url(re.compile(r"/ui/transactions$"))


def transaction_rows(page: Page, product_id: int) -> Locator:
    """Rows of the transactions table whose Product ID cell is exactly product_id."""
    return page.locator(f"tr:has(td:nth-child(2):text-is('{product_id}'))")


def quantity_on_hand_cell(page: Page, sku: str) -> Locator:
    page.goto("/ui/products")
    return page.get_by_role("row").filter(has_text=sku).locator("td").nth(4)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_stock_in_then_out_updates_history_and_quantity(page: Page):
    sku = unique("E2E-HAM")
    product_id = add_product(page, f"Claw Hammer {sku}", sku, "19.99", "10")
    supplier_email = f"{unique('orders').lower()}@harborview.test"
    supplier_id = add_supplier(page, "Harborview Tools Ltd", supplier_email)

    # Receive 15 units from the supplier.
    record_movement(page, product_id, "IN", 15, supplier_id)

    rows = transaction_rows(page, product_id)
    expect(rows).to_have_count(1)
    cells = rows.nth(0).locator("td")
    expect(cells.nth(1)).to_have_text(str(product_id))
    expect(cells.nth(2)).to_have_text(str(supplier_id))
    expect(cells.nth(3)).to_have_text("IN")
    expect(cells.nth(4)).to_have_text("15")
    expect(cells.nth(5)).to_have_text(re.compile(r"^\d{4}-\d{2}-\d{2}$"))

    expect(quantity_on_hand_cell(page, sku)).to_have_text("25")

    # Ship 5 units out (no supplier on an OUT movement).
    record_movement(page, product_id, "OUT", 5)

    rows = transaction_rows(page, product_id)
    expect(rows).to_have_count(2)
    cells = rows.nth(1).locator("td")
    expect(cells.nth(2)).to_have_text("-")
    expect(cells.nth(3)).to_have_text("OUT")
    expect(cells.nth(4)).to_have_text("5")

    expect(quantity_on_hand_cell(page, sku)).to_have_text("20")


def test_stock_movement_quantity_boundary_rejects_zero_accepts_one(page: Page):
    sku = unique("E2E-SCR")
    product_id = add_product(page, f"Wood Screws {sku}", sku, "4.50", "10")

    # Just below the boundary: 0 units must be refused.
    fill_movement(page, product_id, "OUT", 0)
    page.get_by_role("button", name="Record").click()

    quantity_input = page.get_by_label("Quantity", exact=True)
    expect(page.locator("input[name='quantity']:invalid")).to_have_count(1)
    assert quantity_input.evaluate("el => el.validity.rangeUnderflow") is True
    assert quantity_input.evaluate("el => el.validationMessage") != ""
    # The form was not submitted, so the inputs still hold what was typed.
    expect(page.get_by_label("Product ID")).to_have_value(str(product_id))
    expect(transaction_rows(page, product_id)).to_have_count(0)

    expect(quantity_on_hand_cell(page, sku)).to_have_text("10")

    # On the boundary: 1 unit is the smallest movement allowed.
    record_movement(page, product_id, "OUT", 1)

    rows = transaction_rows(page, product_id)
    expect(rows).to_have_count(1)
    cells = rows.nth(0).locator("td")
    expect(cells.nth(3)).to_have_text("OUT")
    expect(cells.nth(4)).to_have_text("1")

    expect(quantity_on_hand_cell(page, sku)).to_have_text("9")
