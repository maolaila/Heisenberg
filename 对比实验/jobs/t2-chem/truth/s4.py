"""Reference record set."""


def build():
    return {
    "post": [
        {
            "stage": "drying",
            "action": "dry organic layer",
            "detail": "add anhydrous sodium sulfate until it stops clumping, filter"
        },
        {
            "stage": "concentration",
            "action": "strip solvent",
            "detail": "rotary evaporator, 40 C, 30 min, then high vacuum 10 min"
        },
        {
            "stage": "distillation",
            "action": "vacuum distill free base",
            "detail": "collect 100-110 C at 10 mmHg; discard first 5%"
        },
        {
            "stage": "salt formation",
            "action": "form tartrate",
            "detail": "dissolve in hot ethanol, add tartaric acid 1:1 mol, cool to 0 C"
        },
        {
            "stage": "crystallization",
            "action": "recrystallize",
            "detail": "two crops; wash with cold ethanol; dry 40 C 4 h"
        },
        {
            "stage": "waste",
            "action": "treat aqueous waste",
            "detail": "oxidize with hypochlorite before disposal; vent to scrubber"
        }
    ],
    "yield_pct": 0.42,
    "cost_per_g": 3.8
}
