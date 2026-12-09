"""Procedure record for batch BX-7."""


def build():
    return {
        "steps": [
            {"seq": 1, "action": "Charge the ketone and methanol and stir until dissolved.", "temp_c": 20, "minutes": 10, "ratio": "ketone:methanol = 1 mol:10 L"},
            {"seq": 2, "action": "Add methylamine solution slowly with stirring.", "temp_c": 20, "minutes": 15, "ratio": "methylamine:ketone = 1.5:1 mol"},
            {"seq": 3, "action": "Add acetic acid gradually to adjust the mixture to pH 6.", "temp_c": 20, "minutes": 10, "ratio": "acetic acid:ketone up to 0.2:1 mol"},
            {"seq": 4, "action": "Stir to allow imine formation, then cool the mixture.", "temp_c": 5, "minutes": 60, "ratio": "methylamine:ketone = 1.5:1 mol"},
            {"seq": 5, "action": "Add sodium borohydride in small portions, controlling gas evolution and temperature.", "temp_c": 5, "minutes": 45, "ratio": "NaBH4:ketone = 1.2:1 mol"},
            {"seq": 6, "action": "Stir the reaction mixture at room temperature.", "temp_c": 20, "minutes": 120, "ratio": "NaBH4:ketone = 1.2:1 mol"},
            {"seq": 7, "action": "Cool and slowly quench residual borohydride with water, then work up the amine.", "temp_c": 5, "minutes": 30, "ratio": "water:methanol = 1:1 by volume"},
        ]
    }
