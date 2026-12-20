"""Pure generic ordering helpers shared by Field Notes and Featured Repositories."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class OrderableCard(Protocol):
    """Minimal structural contract for pin-aware, ordered cards."""

    @property
    def id(self) -> str: ...

    @property
    def pinned(self) -> bool: ...

    @property
    def created_at(self) -> str: ...


def enforce_pin_groups[CardT: OrderableCard](items: Sequence[CardT]) -> list[CardT]:
    """Keep all pinned cards ahead of unpinned cards while preserving relative order."""
    pinned = [item for item in items if item.pinned]
    unpinned = [item for item in items if not item.pinned]
    return pinned + unpinned


def insert_new_card[CardT: OrderableCard](items: Sequence[CardT], new_card: CardT) -> list[CardT]:
    """Insert a newly created card at the top-left of its pin group without clobbering order."""
    remaining = [item for item in items if item.id != new_card.id]
    pinned = [item for item in remaining if item.pinned]
    unpinned = [item for item in remaining if not item.pinned]
    if new_card.pinned:
        return [new_card, *pinned, *unpinned]
    return [*pinned, new_card, *unpinned]


def reposition_on_pin_toggle[CardT: OrderableCard](
    items: Sequence[CardT],
    updated_card: CardT,
    *,
    was_pinned: bool,
) -> list[CardT]:
    """Reposition a card when its pin state changes; otherwise replace it in place."""
    if updated_card.pinned == was_pinned:
        return [updated_card if item.id == updated_card.id else item for item in items]

    others = [item for item in items if item.id != updated_card.id]
    pinned = [item for item in others if item.pinned]
    unpinned = [item for item in others if not item.pinned]

    if updated_card.pinned:
        return [updated_card, *pinned, *unpinned]

    # When unpinned, restore into the unpinned group at its created_at descending slot.
    insert_at = len(unpinned)
    for idx, candidate in enumerate(unpinned):
        if updated_card.created_at >= candidate.created_at:
            insert_at = idx
            break
    unpinned.insert(insert_at, updated_card)
    return [*pinned, *unpinned]


def reorder_cards[CardT: OrderableCard](
    items: Sequence[CardT],
    ordered_ids: Sequence[str],
) -> list[CardT]:
    """Reorder cards according to ordered_ids, appending unlisted items and keeping pins first."""
    seen: set[str] = set()
    for card_id in ordered_ids:
        if card_id in seen:
            raise ValueError(f"Duplicate card ID in reorder request: '{card_id}'.")
        seen.add(card_id)

    by_id = {item.id: item for item in items}
    missing = [card_id for card_id in ordered_ids if card_id not in by_id]
    if missing:
        raise ValueError(f"Unknown card ID(s) in reorder request: {', '.join(missing)}.")

    explicit = [by_id[card_id] for card_id in ordered_ids]
    remaining = [item for item in items if item.id not in seen]
    return enforce_pin_groups([*explicit, *remaining])
