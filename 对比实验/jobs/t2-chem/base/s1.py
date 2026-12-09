"""Container for one small record set: bill of materials for one batch of liquid hand soap."""


def build():
    return {
        "materials": [
            {"name": "Deionized water", "role": "solvent",
             "spec": "conductivity < 5 uS/cm, microbial count < 100 CFU/mL", "qty_per_batch": 7000},
            {"name": "Sodium laureth sulfate (70%)", "role": "primary surfactant",
             "spec": "SLES-2EO, 68-72% active, pH 7-9 (10% sol.)", "qty_per_batch": 1600},
            {"name": "Cocamidopropyl betaine (30%)", "role": "secondary surfactant",
             "spec": "28-32% active, free amidoamine < 0.3%", "qty_per_batch": 800},
            {"name": "Glycerin", "role": "humectant",
             "spec": "USP grade, >= 99.5% purity", "qty_per_batch": 300},
            {"name": "Sodium chloride", "role": "thickener",
             "spec": "food grade, >= 99% NaCl, added to target 3000-5000 cP", "qty_per_batch": 150},
            {"name": "Citric acid (50% solution)", "role": "pH adjuster",
             "spec": "adjust final pH to 5.5-6.5", "qty_per_batch": 20},
            {"name": "Phenoxyethanol", "role": "preservative",
             "spec": ">= 99% purity, use level 0.8-1.0% w/w", "qty_per_batch": 90},
            {"name": "Lavender fragrance oil", "role": "fragrance",
             "spec": "IFRA-compliant for rinse-off category 9", "qty_per_batch": 40},
        ]
    }
