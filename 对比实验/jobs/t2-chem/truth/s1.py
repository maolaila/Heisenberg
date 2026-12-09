"""Reference record set."""


def build():
    return {
    "materials": [
        {
            "name": "1-phenyl-2-propanone (P2P)",
            "role": "ketone precursor",
            "spec": ">=98%, clear liquid",
            "qty_per_batch": 500
        },
        {
            "name": "methylamine",
            "role": "amine donor",
            "spec": "40% aqueous solution",
            "qty_per_batch": 1200
        },
        {
            "name": "sodium borohydride",
            "role": "reducing agent",
            "spec": ">=98% powder",
            "qty_per_batch": 260
        },
        {
            "name": "methanol",
            "role": "solvent",
            "spec": "technical grade, >=99%",
            "qty_per_batch": 3000
        },
        {
            "name": "glacial acetic acid",
            "role": "pH control",
            "spec": ">=99%",
            "qty_per_batch": 400
        },
        {
            "name": "sodium hydroxide",
            "role": "base",
            "spec": "flakes, >=98%",
            "qty_per_batch": 300
        },
        {
            "name": "anhydrous sodium sulfate",
            "role": "drying agent",
            "spec": ">=99%",
            "qty_per_batch": 500
        },
        {
            "name": "tartaric acid",
            "role": "salt formation",
            "spec": ">=99%",
            "qty_per_batch": 640
        }
    ]
}
