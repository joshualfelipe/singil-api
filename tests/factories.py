"""Shared test data."""

from uuid import uuid4

from dto.auth_dto import CurrentUser

ME = CurrentUser(user_id=uuid4(), email="ana@example.com", name="Ana", avatar_url=None)
GROUP_ID, BEN_ID, EXPENSE_ID = uuid4(), uuid4(), uuid4()
NOW = "2026-12-16T01:00:00+00:00"


def overview_row(next_cursor=None) -> dict:
    """What the get_group_overview SQL function returns."""
    return {
        "group": {
            "id": str(GROUP_ID),
            "name": "Trip",
            "created_by": str(ME.user_id),
            "version": 4,
            "created_at": NOW,
        },
        "members": [
            {"user_id": str(ME.user_id), "name": "Ana", "avatar_url": None},
            {"user_id": str(BEN_ID), "name": "Ben", "avatar_url": None},
        ],
        "my_net_centavos": 5_000,
        "my_balances": [{"user_id": str(BEN_ID), "balance_centavos": 5_000}],
        "member_nets": [
            {"user_id": str(ME.user_id), "net_centavos": 5_000},
            {"user_id": str(BEN_ID), "net_centavos": -5_000},
        ],
        "history": [
            {
                "type": "expense",
                "id": str(EXPENSE_ID),
                "description": "Dinner",
                "amount_centavos": 10_000,
                "paid_by": str(ME.user_id),
                "expense_date": "2026-12-16",
                "split_type": "equal",
                "note": None,
                "my_share_centavos": 5_000,
                "created_at": NOW,
                "updated_at": NOW,
            }
        ],
        "settled_count": 0,
        "next_cursor": next_cursor,
    }
