"""Post-reaction workup record for batch BX-7."""


def build():
    return {
        "post": [
            {"stage": "Quench", "action": "Quench the reaction mixture", "detail": "Cool the mixture and add water slowly with stirring."},
            {"stage": "Basify and extract", "action": "Liberate and extract the free base", "detail": "Adjust the aqueous mixture to pH 10 with sodium hydroxide; extract with ethyl acetate."},
            {"stage": "Dry and concentrate", "action": "Dry the organic phase and remove solvent", "detail": "Dry over sodium sulfate, filter, and strip ethyl acetate under reduced pressure."},
            {"stage": "Vacuum distillation", "action": "Distill the free base under vacuum", "detail": "Collect the main free-base fraction under reduced pressure."},
            {"stage": "Tartrate formation", "action": "Form and recrystallize the tartrate salt", "detail": "Combine the free base with tartaric acid in ethanol, cool to crystallize, filter, and dry."},
        ],
        "yield_pct": 0.65,
        "cost_per_g": 10.0,
    }
