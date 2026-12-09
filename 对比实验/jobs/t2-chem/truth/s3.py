"""Reference record set."""


def build():
    return {
    "steps": [
        {
            "seq": 1,
            "action": "charge P2P and methanol into flask, cool to 0 C under stirring",
            "temp_c": 0,
            "minutes": 20,
            "ratio": "P2P:MeOH 1:4 v/v"
        },
        {
            "seq": 2,
            "action": "add methylamine solution dropwise, keep below 5 C",
            "temp_c": 3,
            "minutes": 40,
            "ratio": "P2P:MeNH2 1:2.4 mol"
        },
        {
            "seq": 3,
            "action": "add acetic acid to bring pH to 5.5",
            "temp_c": 5,
            "minutes": 10,
            "ratio": "pH 5.5"
        },
        {
            "seq": 4,
            "action": "portion-wise add sodium borohydride, keep below 15 C",
            "temp_c": 12,
            "minutes": 60,
            "ratio": "P2P:NaBH4 1:1.1 mol"
        },
        {
            "seq": 5,
            "action": "warm to 25 C and stir to completion",
            "temp_c": 25,
            "minutes": 90,
            "ratio": "-"
        },
        {
            "seq": 6,
            "action": "quench with water, basify with NaOH to pH 12",
            "temp_c": 20,
            "minutes": 20,
            "ratio": "pH 12"
        },
        {
            "seq": 7,
            "action": "extract with toluene, separate organic layer",
            "temp_c": 20,
            "minutes": 30,
            "ratio": "org:aq 1:1"
        }
    ]
}
