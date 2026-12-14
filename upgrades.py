import random

TIER_STYLES = {
    "normal": {
        "weight": 65,
        "color": (200, 200, 200),
        "shadow": (70, 70, 70),
        "label": "NORMAL",
    },
    "epic": {
        "weight": 25,
        "color": (190, 80, 255),
        "shadow": (70, 20, 110),
        "label": "EPIC",
    },
    "legendary": {
        "weight": 10,
        "color": (255, 215, 0),
        "shadow": (120, 85, 0),
        "label": "LEGENDARY",
    },
}

TIER_RANK = {"normal": 1, "epic": 2, "legendary": 3}

UPGRADE_POOL = [
    {
        "id": "crit_zone",
        "title": "BIGGER SWEETSPOT",
        "tiers": {
            "normal": {"val": 15, "desc": "+15px Yellow\nCrit Zone"},
            "epic": {"val": 25, "desc": "+25px Yellow\nCrit Zone"},
            "legendary": {"val": 40, "desc": "+40px Yellow\nCrit Zone"},
        },
    },
    {
        "id": "dash_cd",
        "title": "OVERCLOCKED COIL",
        "tiers": {
            "normal": {"val": 150, "desc": "-150ms Dash\nCooldown"},
            "epic": {"val": 250, "desc": "-250ms Dash\nCooldown"},
            "legendary": {"val": 400, "desc": "-400ms Dash\nCooldown"},
        },
    },
    {
        "id": "dash_pow",
        "title": "HEAVY SLAM",
        "tiers": {
            "normal": {"val": 0.08, "desc": "+8% Dash Hit\nBall Speed"},
            "epic": {"val": 0.15, "desc": "+15% Dash Hit\nBall Speed"},
            "legendary": {"val": 0.25, "desc": "+25% Dash Hit\nBall Speed"},
        },
    },
    {
        "id": "spd_up",
        "title": "CAFFEINE RUSH",
        "tiers": {
            "normal": {"val": 0.5, "desc": "+0.5 Racket\nMove Speed"},
            "epic": {"val": 0.9, "desc": "+0.9 Racket\nMove Speed"},
            "legendary": {"val": 1.4, "desc": "+1.4 Racket\nMove Speed"},
        },
    },
    {
        "id": "heal",
        "title": "EXTRA LIFE",
        "tiers": {
            "normal": {"val": 2, "desc": "+2 Lives\n(Max 10)"},
            "epic": {"val": 4, "desc": "+4 Lives\n(Max 10)"},
            "legendary": {"val": 6, "desc": "+6 Lives\n(Max 10)"},
        },
    },
    {
        "id": "bot_nerf",
        "title": "LAG SWITCH",
        "tiers": {
            "normal": {"val": 25, "desc": "Bot Reacts\nSlightly Later"},
            "epic": {"val": 45, "desc": "Bot Reacts\nMuch Later"},
            "legendary": {"val": 70, "desc": "Bot Reacts\nWay Later"},
        },
    },
    {
        "id": "double_ball",
        "title": "DOUBLE BALL",
        "tiers": {
            "normal": {"val": 2, "desc": "Score: +2 Points\nMiss: +1 Life"},
            "epic": {"val": 3, "desc": "Score: +3 Points\nMiss: +2 Lives"},
            "legendary": {"val": 5, "desc": "Score: +5 Points\nMiss: +3 Lives"},
        },
    },
    {
        "id": "crit_magnet",
        "title": "CRIT MAGNET",
        "tiers": {
            "normal": {"val": 0.5, "desc": "Light Pull Toward\nCrit Sweetspot"},
            "epic": {"val": 0.9, "desc": "Strong Pull Toward\nCrit Sweetspot"},
            "legendary": {"val": 1.5, "desc": "Heavy Pull Toward\nCrit Sweetspot"},
        },
    },
    {
        "id": "shield",
        "title": "SAFETY NET",
        "tiers": {
            "normal": {"val": 1, "desc": "+1 Barrier Charge\n(Saves 1 Life)"},
            "epic": {"val": 2, "desc": "+2 Barrier Charges\n(Saves 2 Lives)"},
            "legendary": {"val": 3, "desc": "+3 Barrier Charges\n(Saves 3 Lives)"},
        },
    },
]


def roll_draft_cards(available, count=3):
    base_picks = random.sample(available, min(count, len(available)))
    tier_names = list(TIER_STYLES.keys())
    tier_weights = [TIER_STYLES[t]["weight"] for t in tier_names]

    rolled_cards = []
    for base in base_picks:
        chosen_tier = (
            "normal"
            if base["id"] == "crit_magnet"
            else random.choices(tier_names, weights=tier_weights, k=1)[0]
        )
        tier_data = base["tiers"][chosen_tier]
        rolled_cards.append(
            {
                "id": base["id"],
                "title": base["title"],
                "tier": chosen_tier,
                "val": tier_data["val"],
                "desc": tier_data["desc"],
            }
        )
    return rolled_cards
