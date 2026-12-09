"""Equipment needed for batch BX-7."""


def build():
    return {
        "equipment": [
            {"item": "Reaction flask", "spec": "5 L borosilicate glass, multi-neck", "substitute": "5 L glass reactor vessel", "qty": 1},
            {"item": "Overhead stirrer", "spec": "Variable speed, compatible with 5 L vessel", "substitute": "Mechanical stirrer with suitable impeller", "qty": 1},
            {"item": "Temperature probe", "spec": "Chemical-resistant probe covering 0–25 °C", "substitute": "Glass laboratory thermometer covering 0–25 °C", "qty": 1},
            {"item": "Cooling bath", "spec": "Ice-water bath sized for 5 L flask", "substitute": "Temperature-controlled recirculating bath", "qty": 1},
            {"item": "Addition funnel", "spec": "Glass, pressure-equalizing, compatible with flask neck", "substitute": "Metering pump with chemical-resistant tubing", "qty": 1},
            {"item": "Separatory funnel", "spec": "Glass, sized for extraction batches", "substitute": "Glass liquid-liquid extraction vessel", "qty": 1},
            {"item": "pH meter", "spec": "Calibrated meter with aqueous pH electrode", "substitute": "pH indicator paper covering alkaline range", "qty": 1},
        ]
    }
