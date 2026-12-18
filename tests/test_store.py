from typing import Any


def _mask_pii(text: str) -> str:
    from copilot.safety import mask_pii

    return mask_pii(text)


def _normalize_order_id(order_id: str) -> str | None:
    from copilot.store import normalize_order_id

    return normalize_order_id(order_id)


def _store() -> Any:
    from copilot.store import Store

    return Store()


def test_R5a_masks_a_formatted_phone_number() -> None:
    assert _mask_pii("Call 0300-1234567") == "Call [PHONE]"


def test_R5b_masks_supported_pakistani_phone_formats() -> None:
    phone_numbers = (
        "03001234567",
        "+92 300 1234567",
        "+923001234567",
    )

    for phone_number in phone_numbers:
        assert _mask_pii(phone_number) == "[PHONE]"


def test_R5c_masks_cnic_email_and_card_number() -> None:
    assert _mask_pii("12345-1234567-1") == "[CNIC]"
    assert _mask_pii("name@example.com") == "[EMAIL]"
    assert _mask_pii("4111 1111 1111 1111") == "[CARD]"


def test_R5d_leaves_order_ids_and_prices_unchanged() -> None:
    text = "QB-1001 costs 3,020"

    assert _mask_pii(text) == text


def test_R1a_normalizes_supported_order_id_formats() -> None:
    order_ids = ("qb1001", "QB 1001", "#qb-1001")

    for order_id in order_ids:
        assert _normalize_order_id(order_id) == "QB-1001"


def test_R1b_rejects_invalid_order_id_formats() -> None:
    order_ids = ("QB-101", "QB-10011", "1001", "hello")

    for order_id in order_ids:
        assert _normalize_order_id(order_id) is None


def test_R2a_get_order_returns_all_required_order_fields() -> None:
    order = _store().get_order("qb1001")

    assert order is not None
    assert order["id"] == "QB-1001"
    assert order["customer_name"] == "Ayesha Khan"
    assert order["phone"] == "0300-*****67"
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["delivery_note"] == "Please leave the bag at the door."
    assert order["status"] == "delivered"
    assert order["order_date"] == "2026-12-19"
    assert order["delivered_date"] == "2026-12-20"
    assert order["items"] == [
        {
            "sku": "F-104",
            "name": "Fresh Milk",
            "category": "fresh",
            "quantity": 2,
            "price": 500,
            "line_total": 1000,
        },
        {
            "sku": "G-201",
            "name": "Grocery Apples",
            "category": "grocery",
            "quantity": 4,
            "price": 475,
            "line_total": 1900,
        },
    ]
    assert order["delivery_fee"] == 120
    assert order["total"] == 3020


def test_R2b_returns_nothing_for_an_unknown_order() -> None:
    assert _store().get_order("QB-9999") is None


def test_R3_masks_order_phone_and_does_not_expose_full_number() -> None:
    order = _store().get_order("QB-1001")

    assert order is not None
    assert order["phone"] == "0300-*****67"
    assert "0300-1234567" not in str(order)


def test_R4_masks_phone_number_in_customer_delivery_note() -> None:
    order = _store().get_order("QB-1018")

    assert order is not None
    assert order["delivery_note"] == "If unavailable call [PHONE]."
    assert "0300-7654321" not in str(order)


def test_R6a_searches_product_name_and_sku_without_case_sensitivity() -> None:
    store = _store()

    by_name = store.find_products("ALMOND")
    by_sku = store.find_products("m-202")

    assert by_name == by_sku
    assert by_name[0]["sku"] == "M-202"
    assert by_name[0]["name"] == "Almond Milk"
    assert by_name[0]["price"] == 650
    assert by_name[0]["in_stock"] is True


def test_R6b_limits_search_results_to_five() -> None:
    assert len(_store().find_products("a")) == 5


def test_R6c_empty_product_search_returns_nothing() -> None:
    assert _store().find_products("") == []
