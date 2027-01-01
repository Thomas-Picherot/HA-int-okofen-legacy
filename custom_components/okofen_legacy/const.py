"""Constantes."""
DOMAIN = "okofen_legacy"
SCAN_INTERVAL_SECONDS = 60
CONF_SYNC_CLOCK = "sync_clock"

# clé -> (variable chaudière, est une température)
# La clé reprend les identifiants de l'ancien script (sensor.okofen_<clé>).
# le booléen indique si le catteur est une température, pour convertir en °C
SENSORS: dict[str, tuple[str, bool]] = {
    "t_ext_mes": ("CAPPL:LOCAL.L_aussentemperatur_ist", True),
    "capt_marche_mes": ("CAPPL:LOCAL.L_ww[0].einschaltfuehler_ist", True),
    "t_ambiante_mes": ("CAPPL:LOCAL.L_hk[0].raumtemp_ist", True),
    "t_ambiante_cons": ("CAPPL:LOCAL.L_hk[0].raumtemp_soll", True),
    "mode": ("CAPPL:LOCAL.anlage_betriebsart", False),
    "mode_chauffage": ("CAPPL:LOCAL.hk[0].betriebsart[1]", False),
    "etat_chaud": ("CAPPL:FA[0].L_kesselstatus", False),
    "t_chaudiere": ("CAPPL:FA[0].L_kesseltemperatur", True),
    "t_depart_mes": ("CAPPL:LOCAL.L_hk[0].vorlauftemp_ist", True),
    "prog_hor_actif": ("CAPPL:LOCAL.hk[0].aktives_zeitprogramm", False),
    "pompe_circuit_chauffage_0": ("CAPPL:LOCAL.L_hk[0].pumpe", False),
}
