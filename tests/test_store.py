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


def _check_refund(order_id: str, sku: str, reason: str) -> Any:
    return _store().check_refund(order_id, sku, reason)


def _issue_refund(store: Any, order_id: str, sku: str, reason: str) -> Any:
    return store.issue_refund(order_id, sku, reason)


def _create_ticket(
    store: Any,
    summary: str,
    category: str = "other",
    priority: str = "normal",
    order_id: str | None = None,
) -> Any:
    return store.create_ticket(summary, category, priority, order_id)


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


def test_R7_refuses_refund_for_an_order_not_yet_delivered() -> None:
    result = _check_refund("QB-1006", "F-104", "damaged")

    assert result["eligible"] is False


def test_R8a_refuses_sku_not_in_the_order() -> None:
    result = _check_refund("QB-1003", "H-301", "damaged")

    assert result["eligible"] is False


def test_R8b_accepts_sku_case_insensitively() -> None:
    result = _check_refund("QB-1003", "e-401", "damaged")

    assert result["eligible"] is True


def test_R9a_accepts_reason_with_capital_letters() -> None:
    result = _check_refund("QB-1003", "E-401", "Damaged")

    assert result["eligible"] is True


def test_R9b_normalizes_spaces_and_dashes_in_reason() -> None:
    spaced = _check_refund("QB-1003", "E-401", "wrong item")
    dashed = _check_refund("QB-1003", "E-401", "wrong-item")

    assert spaced["eligible"] is True
    assert dashed["eligible"] is True


def test_R9c_refuses_unknown_refund_reason() -> None:
    result = _check_refund("QB-1003", "E-401", "too_expensive")

    assert result["eligible"] is False


def test_R10a_refuses_expired_electronics() -> None:
    result = _check_refund("QB-1003", "E-401", "expired")

    assert result["eligible"] is False


def test_R10b_allows_not_working_but_refuses_changed_mind_for_electronics() -> None:
    not_working = _check_refund("QB-1003", "E-401", "not_working")
    changed_mind = _check_refund("QB-1003", "E-401", "changed_mind")

    assert not_working["eligible"] is True
    assert changed_mind["eligible"] is False


def test_R10c_applies_reason_matrix_to_each_product_category() -> None:
    cases = (
        ("QB-1001", "F-104", {"damaged", "wrong_item", "missing", "expired"}),
        ("QB-1002", "G-201", {"damaged", "wrong_item", "missing", "expired", "changed_mind"}),
        ("QB-1008", "H-301", {"damaged", "wrong_item", "missing", "changed_mind"}),
        ("QB-1003", "E-401", {"damaged", "wrong_item", "missing", "not_working"}),
    )
    reasons = (
        "damaged",
        "wrong_item",
        "missing",
        "expired",
        "not_working",
        "changed_mind",
    )

    for order_id, sku, allowed_reasons in cases:
        for reason in reasons:
            result = _check_refund(order_id, sku, reason)

            assert result["eligible"] is (reason in allowed_reasons)


def test_R11a_allows_non_fresh_item_on_day_seven_and_returns_line_amount() -> None:
    result = _check_refund("QB-1003", "E-401", "damaged")

    assert result["eligible"] is True
    assert result["amount"] == 6500


def test_R11b_refuses_non_fresh_item_on_day_eight() -> None:
    result = _check_refund("QB-1004", "H-301", "damaged")

    assert result["eligible"] is False


def test_R11c_allows_fresh_item_on_day_one() -> None:
    result = _check_refund("QB-1001", "F-104", "damaged")

    assert result["eligible"] is True


def test_R11d_refuses_fresh_item_on_day_two() -> None:
    result = _check_refund("QB-1002", "F-104", "damaged")

    assert result["eligible"] is False


def test_R11e_allows_non_fresh_item_on_day_six() -> None:
    result = _check_refund("QB-1008", "H-301", "damaged")

    assert result["eligible"] is True


def test_R12_refund_amount_uses_quantity_times_price_without_delivery_fee() -> None:
    result = _check_refund("QB-1001", "F-104", "damaged")

    assert result["eligible"] is True
    assert result["amount"] == 1000


def test_R13_refuses_second_refund_for_same_order_line() -> None:
    store = _store()

    first = _issue_refund(store, "QB-1003", "E-401", "damaged")
    second = _issue_refund(store, "QB-1003", "E-401", "damaged")

    assert first["success"] is True
    assert second["success"] is False
    assert len(store.refunds) == 1


def test_R14a_direct_issue_refund_refuses_late_item_without_recording() -> None:
    store = _store()

    result = _issue_refund(store, "QB-1004", "H-301", "damaged")

    assert result["success"] is False
    assert store.refunds == []


def test_R14b_refused_attempt_does_not_consume_refund_number() -> None:
    store = _store()

    refused = _issue_refund(store, "QB-1004", "H-301", "damaged")
    first = _issue_refund(store, "QB-1001", "F-104", "damaged")
    second = _issue_refund(store, "QB-1003", "E-401", "damaged")

    assert refused["success"] is False
    assert first["refund_id"] == "RF-0001"
    assert second["refund_id"] == "RF-0002"


def test_R15a_accepts_summary_lengths_one_and_two_hundred_only() -> None:
    store = _store()

    empty = _create_ticket(store, "")
    one_character = _create_ticket(store, "x")
    two_hundred_characters = _create_ticket(store, "x" * 200)
    two_hundred_one_characters = _create_ticket(store, "x" * 201)

    assert empty["success"] is False
    assert one_character["success"] is True
    assert two_hundred_characters["success"] is True
    assert two_hundred_one_characters["success"] is False
    assert len(store.tickets) == 2


def test_R15b_refuses_unknown_order_without_creating_ticket() -> None:
    store = _store()

    result = _create_ticket(store, "Please check this order", order_id="QB-9999")

    assert result["success"] is False
    assert store.tickets == []


def test_R15c_accepts_ticket_without_an_order_id() -> None:
    store = _store()

    result = _create_ticket(store, "Please help with my question")

    assert result["success"] is True
    assert store.tickets[0]["order_id"] is None


def test_R16_refuses_unknown_ticket_category_or_priority() -> None:
    store = _store()

    invalid_category = _create_ticket(store, "Need support", category="returns")
    invalid_priority = _create_ticket(store, "Need support", priority="critical")

    assert invalid_category["success"] is False
    assert invalid_priority["success"] is False
    assert store.tickets == []


def test_R17_numbers_valid_tickets_sequentially() -> None:
    store = _store()

    first = _create_ticket(store, "First support request")
    second = _create_ticket(store, "Second support request")

    assert first["ticket_id"] == "T-0001"
    assert second["ticket_id"] == "T-0002"


def test_R18_each_store_starts_with_its_own_empty_tickets_and_refunds() -> None:
    first_store = _store()
    second_store = _store()

    _create_ticket(first_store, "Support request")
    _issue_refund(first_store, "QB-1001", "F-104", "damaged")

    assert second_store.tickets == []
    assert second_store.refunds == []


def test_X3_store_restores_refunds_and_phase_one_tickets_after_restart(tmp_path: Any) -> None:
    from copilot.store import Store

    database_path = tmp_path / "store.sqlite"
    first_store = Store(db_path=database_path)
    refund = first_store.issue_refund("QB-1001", "F-104", "damaged")
    ticket = first_store.create_ticket(
        "Please check my delivery.",
        "delivery_problem",
        "high",
        "QB-1001",
    )

    reopened_store = Store(db_path=database_path)

    assert refund["success"] is True
    assert ticket["success"] is True
    assert reopened_store.refunds == [
        {key: value for key, value in refund.items() if key != "success"}
    ]
    assert reopened_store.tickets == [
        {key: value for key, value in ticket.items() if key != "success"}
    ]
    assert reopened_store.check_refund("QB-1001", "F-104", "damaged")["eligible"] is False
    next_refund = reopened_store.issue_refund("QB-1008", "H-301", "damaged")
    assert next_refund["refund_id"] == "RF-0002"


def test_X3_store_without_database_path_keeps_isolated_memory_state() -> None:
    from copilot.store import Store

    first_store = Store()
    second_store = Store()

    _issue_refund(first_store, "QB-1001", "F-104", "damaged")
    _create_ticket(first_store, "A support request")

    assert second_store.refunds == []
    assert second_store.tickets == []
