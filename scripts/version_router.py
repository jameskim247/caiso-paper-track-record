"""Route sealed paper decisions to the correct immutable sizing amendment.

The caller must independently verify both timestamps and all referenced hashes.
This module verifies the version selection and quantity invariants only.
"""
import datetime as dt
import math
from zoneinfo import ZoneInfo


LA = ZoneInfo('America/Los_Angeles')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def timestamp(value):
    parsed = dt.datetime.fromisoformat(value)
    require(parsed.tzinfo is not None, 'Timestamp has no UTC offset')
    return parsed


def select(commitment, prior, amendment, freeze_time):
    """Select the signed version using the bid day and release/recipe hashes."""
    bid = dt.date.fromisoformat(commitment['bid_day'])
    op = dt.date.fromisoformat(commitment['operating_day'])
    require(op == bid + dt.timedelta(days=1), 'Operating day differs from bid day')
    first_new = dt.date.fromisoformat(amendment['first_bid_day'])
    require(amendment['parent_release_sha256'] == prior['release_sha256'] and
            amendment['parent_recipe_sha256'] == prior['recipe_sha256'],
            'Amendment does not bind the previous version')
    require(amendment['per_leg_mw'] == 10 and amendment['quantity_multiplier'] == 10 and
            prior['per_leg_mw'] == 5 and prior['quantity_multiplier'] == 5,
            'Version quantity differs')
    require(dt.date.fromisoformat(prior['first_bid_day']) < first_new <=
            dt.date.fromisoformat(prior['last_bid_day']) and
            dt.date.fromisoformat(amendment['last_bid_day']) >= first_new,
            'Amendment effective dates are invalid')
    cutoff = dt.datetime.combine(bid, dt.time(9, 55), LA)
    generated = timestamp(commitment['generated_utc'])
    require(timestamp(commitment['deadline_utc']) == cutoff and generated <= cutoff,
            'Commitment generated after deadline')
    if bid < first_new:
        version = prior
        require(dt.date.fromisoformat(prior['first_bid_day']) <= bid <=
                dt.date.fromisoformat(prior['last_bid_day']), 'Prior decision outside its programme')
    else:
        version = amendment
        require(bid <= dt.date.fromisoformat(amendment['last_bid_day']),
                'New decision outside its programme')
        require(timestamp(freeze_time) <= generated and timestamp(freeze_time) <= cutoff,
                'New amendment was not sealed before the decision')
    require(commitment['release_sha256'] == version['release_sha256'] and
            commitment['recipe_sha256'] == version['recipe_sha256'],
            'Commitment belongs to a different version')
    require(commitment['actual_market_orders_submitted'] is False and
            commitment['orders_are_private'] is True, 'Decision is not private paper')
    quantity = commitment['submitted_leg_mwh']
    unit = version['per_leg_mw']
    require(isinstance(quantity, (int, float)) and math.isfinite(quantity) and
            0 <= quantity <= 480*unit and quantity % unit == 0, 'Submitted volume invalid')
    return version


def verify_orders(commitment, version, orders):
    """Check private final orders after the caller has verified their seal."""
    unit = version['per_leg_mw']
    require(len(orders) <= 480 and len({(o['node'], o['he']) for o in orders}) == len(orders),
            'Duplicate or excessive orders')
    for order in orders:
        require(order['mw'] == unit and order['side'] in (-1, 1) and
                7 <= order['he'] <= 22 and math.isfinite(order['limit']) and
                -149.99 <= order['limit'] <= 999.99, 'Order does not match version')
    require(sum(order['mw'] for order in orders) == commitment['submitted_leg_mwh'],
            'Sealed quantity differs from orders')
