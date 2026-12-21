DEFAULT_GENERATORS = [
    {"name": "DG-1", "rated_kw": 500.0, "rated_v": 440.0, "rated_freq": 60.0, "inertia_sec": 3.0},
    {"name": "DG-2", "rated_kw": 500.0, "rated_v": 440.0, "rated_freq": 60.0, "inertia_sec": 3.0},
]

DEFAULT_FEEDERS = [
    {"feeder": "F-PUMP", "cb": "CB-PUMP", "load_name": "Ballast Pump", "rated_kw": 120.0, "pf": 0.85},
    {"feeder": "F-HVAC", "cb": "CB-HVAC", "load_name": "HVAC Chiller", "rated_kw": 90.0,  "pf": 0.88},
    {"feeder": "F-BOW",  "cb": "CB-BOW",  "load_name": "Bow Thruster", "rated_kw": 220.0, "pf": 0.80},
    {"feeder": "F-WINCH","cb": "CB-WINCH","load_name": "Deck Winch",   "rated_kw": 160.0, "pf": 0.82},
]