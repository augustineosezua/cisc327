"""A4 end-to-end tests: managing the product and supplier catalogue (Ivan Bundalo).

Workflows covered through the web UI:

* Success: a clerk adds two products, deletes one of them, and the table then
  shows only the product that was kept, with all of its details.
* Error: a clerk tries to add a supplier with a missing name and then with a
  malformed email. The form refuses both with a validation message and no
  supplier is created; once the email is corrected the supplier is added.

The app keeps its data in memory and the server is shared by every test, so
each test uses unique SKUs, names and emails and only checks its own rows.
"""

import re
import uuid

from playwright.sync_api import Locator, Page, expect


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def fill_product_form(page: Page, name: str, sku: str, unit_price: str, quantity: str) -> None:
    page.get_by_label("Name").fill(name)
    page.get_by_label("SKU").fill(sku)
    page.get_by_label("Unit Price").fill(unit_price)
    page.get_by_label("Quantity on Hand").fill(quantity)


def product_row(page: Page, sku: str) -> Locator:
    return page.get_by_role("row").filter(has_text=sku)


def supplier_row(page: Page, text: str) -> Locator:
    return page.get_by_role("row").filter(has_text=text)


def test_add_two_products_then_delete_one(page: Page):
    keep_sku = unique("E2E-DRL")
    delete_sku = unique("E2E-SAW")

    page.goto("/ui/products")
    fill_product_form(page, f"Cordless Drill {keep_sku}", keep_sku, "129.99", "8")
    page.get_by_role("button", name="Add Product").click()
    expect(page).to_have_url(re.compile(r"/ui/products$"))

    fill_product_form(page, f"Hand Saw {delete_sku}", delete_sku, "24.5", "3")
    page.get_by_role("button", name="Add Product").click()

    # Both products are listed with the values that were entered.
    keep = product_row(page, keep_sku)
    delete = product_row(page, delete_sku)
    expect(keep).to_have_count(1)
    expect(delete).to_have_count(1)
    expect(keep.locator("td").nth(1)).to_have_text(f"Cordless Drill {keep_sku}")
    expect(keep.locator("td").nth(3)).to_have_text("129.99")
    expect(keep.locator("td").nth(4)).to_have_text("8")
    expect(delete.locator("td").nth(3)).to_have_text("24.5")
    expect(delete.locator("td").nth(4)).to_have_text("3")
    keep_id = keep.locator("td").nth(0).inner_text()

    # Delete only the hand saw.
    delete.get_by_role("button", name="Delete").click()
    expect(page).to_have_url(re.compile(r"/ui/products$"))

    expect(product_row(page, delete_sku)).to_have_count(0)
    keep = product_row(page, keep_sku)
    expect(keep).to_have_count(1)
    expect(keep.locator("td").nth(0)).to_have_text(keep_id)
    expect(keep.locator("td").nth(4)).to_have_text("8")

    # The deletion sticks after reloading the page.
    page.reload()
    expect(product_row(page, delete_sku)).to_have_count(0)
    expect(product_row(page, keep_sku)).to_have_count(1)


def test_supplier_with_missing_name_or_invalid_email_is_rejected(page: Page):
    supplier_name = f"Lakeside Fasteners {unique('SUP')}"
    good_email = f"{unique('sales').lower()}@lakeside.test"

    page.goto("/ui/suppliers")
    name_input = page.get_by_label("Name")
    email_input = page.get_by_label("Contact Email")
    add_button = page.get_by_role("button", name="Add Supplier")

    # Missing name: the form is not submitted.
    email_input.fill(good_email)
    add_button.click()
    expect(page.locator("input[name='name']:invalid")).to_have_count(1)
    assert name_input.evaluate("el => el.validity.valueMissing") is True
    assert name_input.evaluate("el => el.validationMessage") != ""
    expect(supplier_row(page, good_email)).to_have_count(0)

    # Malformed email: still not submitted.
    name_input.fill(supplier_name)
    email_input.fill("lakeside-fasteners.test")
    add_button.click()
    expect(page.locator("input[name='contact_email']:invalid")).to_have_count(1)
    assert email_input.evaluate("el => el.validity.typeMismatch") is True
    assert email_input.evaluate("el => el.validationMessage") != ""
    # What the clerk typed is still in the form, and nothing was saved.
    expect(name_input).to_have_value(supplier_name)
    expect(supplier_row(page, supplier_name)).to_have_count(0)

    page.reload()
    expect(supplier_row(page, supplier_name)).to_have_count(0)

    # Correcting the email lets the supplier through.
    page.get_by_label("Name").fill(supplier_name)
    page.get_by_label("Contact Email").fill(good_email)
    page.get_by_role("button", name="Add Supplier").click()

    row = supplier_row(page, supplier_name)
    expect(row).to_have_count(1)
    expect(row.locator("td").nth(2)).to_have_text(good_email)
