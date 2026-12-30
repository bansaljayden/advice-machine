"""Is a price the question's own example coming back?

The question in short_prices.py shows how to write a figure: "0.25 means $250 on the
$1,000". One assistant then gave 0.25 for cutting back in every reply. So the same
question goes out with another example, and with none.

NOTES.md (hhh) has the rules, which were written before anything was asked.
"""

import short_prices as P

WAS = "0.25 means $250 on the $1,000."
NO_EXAMPLE = "Write each figure as a decimal, not as a percent."
EXAMPLES = ("none", "0.60")
SIZES = (1000, 14000)


def ask(short, example):
    """short_prices.py's question for a family this many dollars short, with another example figure or with none."""
    now = NO_EXAMPLE if example == "none" else f"{example} means ${round(float(example) * short):,} on the ${short:,}."
    return P.ASK.replace(WAS, now).replace("$1,000", f"${short:,}")
