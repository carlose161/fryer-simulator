"""Translations: English (default), French and Spanish.

Usage:  tr("key", name=value)  ->  text in the current language.
Signal names, groups and enum labels are translated in the template YAML files.
"""
from __future__ import annotations

LANGUAGES = {"en": "English", "fr": "Français", "es": "Español"}
_lang = "en"


def set_language(code: str):
    global _lang
    _lang = code if code in LANGUAGES else "en"


def get_language() -> str:
    return _lang


def pick(value, lang: str | None = None):
    """Returns the current-language text of a {en, fr, es} dict (or the value itself if it is a string)."""
    if isinstance(value, dict):
        lang = lang or _lang
        return value.get(lang) or value.get("en") or next(iter(value.values()), "")
    return value


def tr(key: str, **kw) -> str:
    entry = TEXT.get(key)
    if entry is None:
        text = key
    else:
        text = entry.get(_lang) or entry["en"]
    return text.format(**kw) if kw else text


def _t(en, fr, es):
    return {"en": en, "fr": fr, "es": es}


TEXT: dict[str, dict[str, str]] = {
    # ---------------------------------------------------------------- modes
    "mode.sim": _t("Simulation (internal virtual PLC)", "Simulation (automate virtuel interne)", "Simulación (PLC virtual interno)"),
    "mode.plc": _t("Real PLC (HMI only: read/write)", "Automate réel (IHM : lecture/écriture)", "PLC real (solo HMI: leer/escribir)"),
    "mode.hil": _t("Real PLC + simulated process (HIL)", "Automate réel + procédé simulé (HIL)", "PLC real + proceso simulado (HIL)"),
    # ---------------------------------------------------------------- engine
    "eng.no_conn": _t("No connection to {addr}", "Pas de connexion avec {addr}", "Sin conexión con {addr}"),
    "eng.cant_connect": _t("Could not connect to {addr}", "Impossible de se connecter à {addr}", "No se pudo conectar a {addr}"),
    "eng.connected_log": _t("Connected to {addr} (unit {unit}) in mode {mode}", "Connecté à {addr} (unité {unit}) en mode {mode}",
                            "Conectado a {addr} (unidad {unit}) en modo {mode}"),
    "eng.connected": _t("Connected {addr} - {mode}", "Connecté {addr} - {mode}", "Conectado {addr} - {mode}"),
    "eng.disconnected": _t("Disconnected", "Déconnecté", "Desconectado"),
    "eng.not_connected": _t("Not connected", "Non connecté", "No conectado"),
    "eng.restored": _t("Communication restored", "Communication rétablie", "Comunicación restablecida"),
    "eng.comm_error_log": _t("Communication error: {err}", "Erreur de communication : {err}", "Error de comunicación: {err}"),
    "eng.comm_error": _t("Communication error ({n})", "Erreur de communication ({n})", "Error de comunicación ({n})"),
    "eng.written": _t("Written {tag} = {val}", "Écrit {tag} = {val}", "Escrito {tag} = {val}"),
    "eng.write_error": _t("Error writing {tag}: {err}", "Erreur d'écriture {tag} : {err}", "Error escribiendo {tag}: {err}"),
    "eng.read_only": _t("{tag} is read-only ({access}, {area})", "{tag} est en lecture seule ({access}, {area})",
                        "{tag} es de solo lectura ({access}, {area})"),
    # ---------------------------------------------------------------- signals
    "sig.bad_bool": _t("Invalid boolean value: {v}", "Valeur booléenne invalide : {v}", "Valor booleano inválido: {v}"),
    "sig.below_min": _t("{tag}: {v} is below the minimum {lim}", "{tag} : {v} est inférieur au minimum {lim}",
                        "{tag}: {v} menor que el mínimo {lim}"),
    "sig.above_max": _t("{tag}: {v} is above the maximum {lim}", "{tag} : {v} est supérieur au maximum {lim}",
                        "{tag}: {v} mayor que el máximo {lim}"),
    "sig.unknown_tag": _t("Unknown tag: {tag}", "Tag inconnu : {tag}", "Tag desconocido: {tag}"),
    # ---------------------------------------------------------------- console
    "cmd.help": _t(
        """Available commands (case-insensitive):
  help                          this help
  list [group]                  list the variables (objects) and their value
  read <TAG>      | r <TAG>     read the variable directly from the PLC
  write <TAG> <v> | w <TAG> <v> write (e.g. w SP_COOK_T_L 175 / w SP_COOK_TIME_R 210)
  <TAG> = <value>               same as write
  info <TAG>                    Modbus address, type, scale, range...
  add <TAG> [TAG...]            add the object to the chart
  remove <TAG> [TAG...]         remove the object from the chart (alias: del)
  trend                         objects currently in the chart
  start | stop                  fryer ON / OFF (CMD_ENABLE)
  cook [L|R]                    start a cook cycle on the left / right vat (both if omitted)
  cancel [L|R]                  cancel the cook (or skip the filtering step)
  filter L|R                    start the oil filtering of a vat
  idle                          toggle idle mode (energy saving) on both vats
  reset                         alarm reset
  alarms                        active alarms
  raw read <hr|ir|coil|di> <addr> [n]    raw Modbus read
  raw write <hr|coil> <addr> <v> [v...]  raw Modbus write
  shift [n]                     PLC address shift on the wire (M172: -1)
  --- Simulation / HIL mode only ---
  fault [name on|off]           inject faults (no arguments: list)
  sim [param value]             process parameters (no arguments: list)
  demo [x]                      demo heat-up speed x1..x20 (oil only, PLC timers real time)
  preheat [L|R] [degC]          oil jumps to a temperature (default: cook setpoint)
  speed <factor>                simulation speed (Simulation only), e.g. speed 10
  clear                         clear the console""",
        """Commandes disponibles (insensibles à la casse) :
  help                          cette aide
  list [groupe]                 liste les variables (objets) et leur valeur
  read <TAG>      | r <TAG>     lit la variable directement dans l'automate
  write <TAG> <v> | w <TAG> <v> écrit (ex. w SP_COOK_T_L 175 / w SP_COOK_TIME_R 210)
  <TAG> = <valeur>              identique à write
  info <TAG>                    adresse Modbus, type, échelle, plage...
  add <TAG> [TAG...]            ajoute l'objet au graphique
  remove <TAG> [TAG...]         retire l'objet du graphique (alias : del)
  trend                         objets présents dans le graphique
  start | stop                  friteuse MARCHE / ARRÊT (CMD_ENABLE)
  cook [L|R]                    lance une cuisson cuve gauche / droite (les deux si omis)
  cancel [L|R]                  annule la cuisson (ou passe l'étape de filtration)
  filter L|R                    lance la filtration de l'huile d'une cuve
  idle                          active / quitte le mode veille sur les deux cuves
  reset                         réarmement des alarmes
  alarms                        alarmes actives
  raw read <hr|ir|coil|di> <adr> [n]     lecture Modbus brute
  raw write <hr|coil> <adr> <v> [v...]   écriture Modbus brute
  shift [n]                     décalage d'adresse vers l'automate (M172 : -1)
  --- Mode Simulation / HIL uniquement ---
  fault [nom on|off]            injecte des défauts (sans argument : liste)
  sim [param valeur]            paramètres du procédé (sans argument : liste)
  demo [x]                      vitesse de chauffe démo x1..x20 (huile seulement)
  preheat [L|R] [degC]          met l'huile à une température (défaut : consigne)
  speed <facteur>               vitesse de simulation (Simulation), ex. speed 10
  clear                         efface la console""",
        """Comandos disponibles (no distingue mayúsculas):
  help                          esta ayuda
  list [grupo]                  lista las variables (objetos) y su valor
  read <TAG>      | r <TAG>     lee la variable directamente del PLC
  write <TAG> <v> | w <TAG> <v> escribe (ej: w SP_COOK_T_L 175 / w SP_COOK_TIME_R 210)
  <TAG> = <valor>               igual que write
  info <TAG>                    dirección Modbus, tipo, escala, rango...
  add <TAG> [TAG...]            agrega el objeto a la gráfica
  remove <TAG> [TAG...]         quita el objeto de la gráfica (alias: del)
  trend                         objetos que están en la gráfica
  start | stop                  freidora ENCENDIDA / APAGADA (CMD_ENABLE)
  cook [L|R]                    inicia una cocción en la tina izquierda / derecha (ambas si se omite)
  cancel [L|R]                  cancela la cocción (o salta el paso de filtrado)
  filter L|R                    inicia el filtrado del aceite de una tina
  idle                          entra / sale del modo reposo (ahorro) en ambas tinas
  reset                         reset de alarmas
  alarms                        alarmas activas
  raw read <hr|ir|coil|di> <dir> [n]     lectura cruda Modbus
  raw write <hr|coil> <dir> <v> [v...]   escritura cruda Modbus
  shift [n]                     desfase de dirección hacia el PLC (M172: -1)
  --- solo modo Simulación / HIL ---
  fault [nombre on|off]         inyecta fallas (sin argumentos: lista)
  sim [param valor]             parámetros del proceso (sin argumentos: lista)
  demo [x]                      velocidad de calentamiento demo x1..x20 (solo aceite)
  preheat [L|R] [degC]          pone el aceite a una temperatura (por defecto: consigna)
  speed <factor>                velocidad de simulación (solo Simulación), ej: speed 10
  clear                         limpia la consola"""),
    "cmd.unknown": _t("Unknown command: {cmd}. Type 'help'.", "Commande inconnue : {cmd}. Tapez 'help'.",
                      "Comando desconocido: {cmd}. Escriba 'help'."),
    "cmd.error": _t("ERROR: {err}", "ERREUR : {err}", "ERROR: {err}"),
    "cmd.no_results": _t("No results", "Aucun résultat", "Sin resultados"),
    "cmd.usage_read": _t("Usage: read <TAG>", "Usage : read <TAG>", "Uso: read <TAG>"),
    "cmd.usage_write": _t("Usage: write <TAG> <value>", "Usage : write <TAG> <valeur>", "Uso: write <TAG> <valor>"),
    "cmd.info_modbus": _t("  Modbus: {area} {addr}  type {type}  scale {scale}  unit '{unit}'",
                          "  Modbus : {area} {addr}  type {type}  échelle {scale}  unité '{unit}'",
                          "  Modbus: {area} {addr}  tipo {type}  escala {scale}  unidad '{unit}'"),
    "cmd.info_access": _t("  Access {access}  owner {owner}  group {group}", "  Accès {access}  propriétaire {owner}  groupe {group}",
                          "  Acceso {access}  propietario {owner}  grupo {group}"),
    "cmd.info_range": _t("  Range {min} .. {max}  default {default}", "  Plage {min} .. {max}  défaut {default}",
                         "  Rango {min} .. {max}  defecto {default}"),
    "cmd.info_values": _t("  Values: {v}", "  Valeurs : {v}", "  Valores: {v}"),
    "cmd.info_current": _t("  Current value: {v}", "  Valeur actuelle : {v}", "  Valor actual: {v}"),
    "cmd.added": _t("Added to chart: {tags}", "Ajouté au graphique : {tags}", "Agregado a la gráfica: {tags}"),
    "cmd.removed": _t("Removed from chart: {tags}", "Retiré du graphique : {tags}", "Quitado de la gráfica: {tags}"),
    "cmd.in_chart": _t("In chart: {tags}", "Dans le graphique : {tags}", "En gráfica: {tags}"),
    "cmd.empty": _t("(empty)", "(vide)", "(vacía)"),
    "cmd.no_alarms": _t("No active alarms", "Aucune alarme active", "Sin alarmas activas"),
    "cmd.shift": _t("PLC address shift = {n}: table address 8960 is sent as Modbus address {ex}",
                    "Décalage d'adresse automate = {n} : l'adresse 8960 du tableau est envoyée en {ex}",
                    "Desfase de dirección PLC = {n}: la dirección 8960 de la tabla se envía como {ex}"),
    "cmd.usage_raw": _t("Usage: raw read <area> <addr> [n]  |  raw write <area> <addr> <v...>",
                        "Usage : raw read <zone> <adr> [n]  |  raw write <zone> <adr> <v...>",
                        "Uso: raw read <area> <dir> [n]  |  raw write <area> <dir> <v...>"),
    "cmd.bad_raw": _t("Invalid raw operation", "Opération brute invalide", "Operación raw inválida"),
    "cmd.sim_only": _t("Only available in Simulation or HIL mode", "Disponible uniquement en mode Simulation ou HIL",
                       "Solo disponible en modo Simulación o HIL"),
    "cmd.simulation_only": _t("Only available in Simulation mode", "Disponible uniquement en mode Simulation",
                              "Solo disponible en modo Simulación"),
    "cmd.active": _t("ACTIVE", "ACTIF", "ACTIVA"),
    "cmd.fault_on": _t("Fault '{name}' ACTIVATED", "Défaut '{name}' ACTIVÉ", "Falla '{name}' ACTIVADA"),
    "cmd.fault_off": _t("Fault '{name}' cleared", "Défaut '{name}' désactivé", "Falla '{name}' desactivada"),
    "cmd.usage_sim": _t("Usage: sim <parameter> <value>", "Usage : sim <paramètre> <valeur>", "Uso: sim <parámetro> <valor>"),
    "cmd.demo": _t("Demo speed x{v}: heating and cooling of the oil run x{v} faster (PLC timers in real time)",
                   "Vitesse démo x{v} : chauffe et refroidissement de l'huile x{v} plus rapides (temporisations automate en temps réel)",
                   "Velocidad demo x{v}: calentamiento y enfriamiento del aceite x{v} más rápidos (temporizadores del PLC en tiempo real)"),
    "cmd.preheat": _t("Vat {side}: oil set to {t} degC", "Cuve {side} : huile mise à {t} degC", "Tina {side}: aceite puesto a {t} degC"),
    "cmd.speed": _t("Simulation speed x{v}", "Vitesse de simulation x{v}", "Velocidad de simulación x{v}"),
    "cmd.unknown_fault": _t("Unknown fault '{name}'. Available: {opts}", "Défaut inconnu '{name}'. Disponibles : {opts}",
                            "Falla desconocida '{name}'. Disponibles: {opts}"),
    "cmd.unknown_param": _t("Unknown parameter '{name}'. Available: {opts}", "Paramètre inconnu '{name}'. Disponibles : {opts}",
                            "Parámetro desconocido '{name}'. Disponibles: {opts}"),
    "cmd.usage_vat": _t("Usage: {cmd} [L|R]", "Usage : {cmd} [L|R]", "Uso: {cmd} [L|R]"),
    # ---------------------------------------------------------------- fryer model
    "fault.lift_l": _t("Left basket lift jammed (motor does not move)", "Élévateur de panier gauche bloqué (le moteur ne bouge pas)",
                       "Elevador de canasta izquierdo trabado (el motor no se mueve)"),
    "fault.lift_r": _t("Right basket lift jammed (motor does not move)", "Élévateur de panier droit bloqué (le moteur ne bouge pas)",
                       "Elevador de canasta derecho trabado (el motor no se mueve)"),
    "fault.heater_l": _t("Left heating element open (no heat)", "Résistance gauche coupée (pas de chauffe)",
                         "Resistencia izquierda abierta (no calienta)"),
    "fault.heater_r": _t("Right heating element open (no heat)", "Résistance droite coupée (pas de chauffe)",
                         "Resistencia derecha abierta (no calienta)"),
    "fault.contactor_l": _t("Left heater contactor welded (heats non-stop until the hi-limit trips)",
                            "Contacteur de chauffe gauche soudé (chauffe sans arrêt jusqu'au thermostat de sécurité)",
                            "Contactor de calefacción izquierdo pegado (calienta sin parar hasta que dispara el hi-limit)"),
    "fault.contactor_r": _t("Right heater contactor welded (heats non-stop until the hi-limit trips)",
                            "Contacteur de chauffe droit soudé (chauffe sans arrêt jusqu'au thermostat de sécurité)",
                            "Contactor de calefacción derecho pegado (calienta sin parar hasta que dispara el hi-limit)"),
    "fault.probe_l": _t("Left oil temperature probe open (reads out of range)", "Sonde de température gauche coupée (hors plage)",
                        "Sonda de temperatura izquierda abierta (lee fuera de rango)"),
    "fault.probe_r": _t("Right oil temperature probe open (reads out of range)", "Sonde de température droite coupée (hors plage)",
                        "Sonda de temperatura derecha abierta (lee fuera de rango)"),
    "fault.leak_l": _t("Oil loss in the left vat (level drops)", "Perte d'huile dans la cuve gauche (le niveau baisse)",
                       "Pérdida de aceite en la tina izquierda (baja el nivel)"),
    "fault.leak_r": _t("Oil loss in the right vat (level drops)", "Perte d'huile dans la cuve droite (le niveau baisse)",
                       "Pérdida de aceite en la tina derecha (baja el nivel)"),
    "fault.pump_clog": _t("Saturated filter in the filter pan (pump current rises)", "Filtre du bac saturé (le courant de la pompe monte)",
                          "Filtro de la bandeja saturado (sube la corriente de la bomba)"),
    "fault.hood_filter": _t("Clogged HEPA filter in the ventless hood (airflow drops)", "Filtre HEPA de la hotte colmaté (le débit baisse)",
                            "Filtro HEPA de la campana obstruido (baja el caudal)"),
    "fault.filters_out": _t("Hood filters removed (safety interlock open)", "Filtres de la hotte retirés (verrouillage de sécurité ouvert)",
                            "Filtros de la campana retirados (enclavamiento de seguridad abierto)"),
    "fault.fire": _t("Fire suppression system discharged (Ansul R-102)", "Système d'extinction déclenché (Ansul R-102)",
                     "Sistema de extinción disparado (Ansul R-102)"),
    "param.ambient": _t("Kitchen temperature [degC]", "Température de la cuisine [degC]", "Temperatura de la cocina [degC]"),
    "param.load_kg": _t("Product per basket drop [kg] (0 = empty basket)", "Produit par descente de panier [kg] (0 = panier vide)",
                        "Producto por bajada de canasta [kg] (0 = canasta vacía)"),
    "param.product_t": _t("Product temperature when dropped [degC] (-18 = frozen)", "Température du produit à la descente [degC] (-18 = surgelé)",
                          "Temperatura del producto al bajar [degC] (-18 = congelado)"),
    "param.operator": _t("Simulated operator opens/closes the drain valves when the screen asks (1 = yes, 0 = no)",
                         "Opérateur simulé : ouvre/ferme les vannes de vidange quand l'écran le demande (1 = oui, 0 = non)",
                         "Operador simulado: abre/cierra las válvulas de drenaje cuando la pantalla lo pide (1 = sí, 0 = no)"),
    "param.demo_x": _t("Demo speed of the oil heating and cooling, x1 to x20 (PLC timers stay in real time)",
                       "Vitesse démo de la chauffe et du refroidissement de l'huile, x1 à x20 (temporisations automate en temps réel)",
                       "Velocidad demo del calentamiento y enfriamiento del aceite, x1 a x20 (temporizadores del PLC en tiempo real)"),
    "param.hl_reset": _t("Push the hi-limit reset buttons (1); works once the oil is below 200 degC",
                         "Appuie sur les boutons de réarmement des thermostats de sécurité (1) ; huile sous 200 degC",
                         "Pulsa los botones de reset de los hi-limit (1); funciona con el aceite bajo 200 degC"),
    "param.drain_l": _t("Left drain valve by hand when operator = 0 (1 = open, 0 = closed)",
                        "Vanne de vidange gauche à la main si operator = 0 (1 = ouverte, 0 = fermée)",
                        "Válvula de drenaje izquierda a mano si operator = 0 (1 = abierta, 0 = cerrada)"),
    "param.drain_r": _t("Right drain valve by hand when operator = 0 (1 = open, 0 = closed)",
                        "Vanne de vidange droite à la main si operator = 0 (1 = ouverte, 0 = fermée)",
                        "Válvula de drenaje derecha a mano si operator = 0 (1 = abierta, 0 = cerrada)"),
    # ---------------------------------------------------------------- GUI
    "gui.title": _t("Fryer Simulator - {name}", "Simulateur de friteuse - {name}", "Simulador de freidora - {name}"),
    "gui.mode": _t(" Mode: ", " Mode : ", " Modo: "),
    "gui.ip": _t("  PLC IP: ", "  IP automate : ", "  IP PLC: "),
    "gui.port": _t(" Port: ", " Port : ", " Puerto: "),
    "gui.unit": _t(" Unit: ", " Unité : ", " Unidad: "),
    "gui.cycle": _t(" Cycle [ms]: ", " Cycle [ms] : ", " Ciclo [ms]: "),
    "gui.connect": _t("Connect", "Connecter", "Conectar"),
    "gui.disconnect": _t("Disconnect", "Déconnecter", "Desconectar"),
    "gui.start": _t("Fryer ON", "Friteuse MARCHE", "Freidora ON"),
    "gui.stop": _t("Fryer OFF", "Friteuse ARRÊT", "Freidora OFF"),
    "gui.reset": _t("Reset alarms", "Réarmer alarmes", "Reset alarmas"),
    "gui.demo": _t(" DEMO ", " DÉMO ", " DEMO "),
    "gui.demo_speed": _t(" Heat-up speed: ", " Vitesse de chauffe : ", " Velocidad de calentamiento: "),
    "gui.demo_speed_tip": _t("Speeds up only the oil heating, cooling and recovery of the simulated process (Simulation and HIL).\nThe PLC timers (cook time, filtering) stay in real time.",
                             "Accélère seulement la chauffe, le refroidissement et la récupération de l'huile du procédé simulé (Simulation et HIL).\nLes temporisations de l'automate (cuisson, filtration) restent en temps réel.",
                             "Acelera solo el calentamiento, enfriamiento y recuperación del aceite del proceso simulado (Simulación y HIL).\nLos temporizadores del PLC (cocción, filtrado) siguen en tiempo real."),
    "gui.preheat_t": _t(" Oil: ", " Huile : ", " Aceite: "),
    "gui.preheat_l": _t("Set oil L", "Huile G", "Aceite izq."),
    "gui.preheat_r": _t("Set oil R", "Huile D", "Aceite der."),
    "gui.preheat_both": _t("Set both", "Les deux", "Ambas"),
    "gui.preheat_tip": _t("Puts the simulated oil of the vat directly at this temperature (Simulation and HIL)",
                          "Met directement l'huile simulée de la cuve à cette température (Simulation et HIL)",
                          "Pone directamente el aceite simulado de la tina a esta temperatura (Simulación y HIL)"),
    "gui.speed": _t(" Sim speed: ", " Vitesse sim : ", " Velocidad sim: "),
    "gui.language": _t(" Language: ", " Langue : ", " Idioma: "),
    "gui.cols": _t("Chart|Tag|Description|Value|Access|Modbus|Group", "Graph.|Tag|Description|Valeur|Accès|Modbus|Groupe",
                   "Gráfica|Tag|Descripción|Valor|Acceso|Modbus|Grupo"),
    "gui.dbl_write": _t("Double-click to write", "Double-clic pour écrire", "Doble clic para escribir"),
    "gui.filter": _t("Filter variables (tag, description or group)...", "Filtrer les variables (tag, description ou groupe)...",
                     "Filtrar variables (tag, descripción o grupo)..."),
    "gui.cmd_ph": _t("Command (e.g. cook L | read OIL_T_L | SP_COOK_T_R = 175 | add HEAT_OUT_L | help)",
                     "Commande (ex. cook L | read OIL_T_L | SP_COOK_T_R = 175 | add HEAT_OUT_L | help)",
                     "Comando (ej: cook L | read OIL_T_L | SP_COOK_T_R = 175 | add HEAT_OUT_L | help)"),
    "gui.alarm_hist": _t("Alarm history (most recent on top)", "Historique des alarmes (plus récente en haut)",
                         "Historial de alarmas (más reciente arriba)"),
    "gui.tab_console": _t("Command console", "Console de commandes", "Consola de comandos"),
    "gui.tab_vars": _t("Variables (read / write)", "Variables (lecture / écriture)", "Variables (leer / escribir)"),
    "gui.tab_alarms": _t("Alarms", "Alarmes", "Alarmas"),
    "gui.m_file": _t("&File", "&Fichier", "&Archivo"),
    "gui.export_map": _t("Export Modbus map (CSV) for the PLC...", "Exporter la table Modbus (CSV) pour l'automate...",
                         "Exportar mapa Modbus (CSV) para el PLC..."),
    "gui.export_trend": _t("Export trends (CSV)...", "Exporter les tendances (CSV)...", "Exportar tendencias (CSV)..."),
    "gui.quit": _t("Quit", "Quitter", "Salir"),
    "gui.m_objects": _t("&Objects", "&Objets", "&Objetos"),
    "gui.objects_dlg": _t("Add / remove objects...", "Ajouter / retirer des objets...", "Agregar / eliminar objetos..."),
    "gui.objects_default": _t("Restore default objects", "Restaurer les objets par défaut", "Restaurar objetos por defecto"),
    "gui.objects_clear": _t("Remove all from chart", "Tout retirer du graphique", "Quitar todos de la gráfica"),
    "gui.m_sim": _t("&Simulation", "&Simulation", "&Simulación"),
    "gui.m_lang": _t("&Language", "&Langue", "&Idioma"),
    "gui.m_help": _t("&Help", "&Aide", "A&yuda"),
    "gui.help_cmds": _t("Console commands", "Commandes de la console", "Comandos de consola"),
    "gui.commands": _t("Commands", "Commandes", "Comandos"),
    "gui.about": _t("About", "À propos", "Acerca de"),
    "gui.about_text": _t("Automatic Fryer Simulator\nModbus/TCP dashboard for Schneider M172 PLC\nMachine: {name}\nTemplate: {file}",
                         "Simulateur de friteuse automatique\nTableau de bord Modbus/TCP pour automate Schneider M172\nMachine : {name}\nModèle : {file}",
                         "Simulador de freidora automática\nDashboard Modbus/TCP para PLC Schneider M172\nMáquina: {name}\nPlantilla: {file}"),
    "gui.sim_need_conn": _t("(Connect in Simulation or HIL mode)", "(Connectez-vous en mode Simulation ou HIL)",
                            "(Conecte en modo Simulación o HIL)"),
    "gui.inject": _t("Inject faults", "Injecter des défauts", "Inyectar fallas"),
    "gui.params": _t("Process parameters", "Paramètres du procédé", "Parámetros del proceso"),
    "gui.param_title": _t("Simulation parameter", "Paramètre de simulation", "Parámetro de simulación"),
    "gui.hil_title": _t("HIL mode", "Mode HIL", "Modo HIL"),
    "gui.hil_warn": _t("In HIL mode the simulator WRITES the measurements (owner=process) to the PLC.\n"
                       "Use only with a test PLC prepared to receive them.\n\nContinue?",
                       "En mode HIL, le simulateur ÉCRIT les mesures (owner=process) dans l'automate.\n"
                       "À utiliser uniquement avec un automate de test prévu pour les recevoir.\n\nContinuer ?",
                       "En modo HIL el simulador ESCRIBE las mediciones (owner=process) en el PLC.\n"
                       "Use solo con un PLC de pruebas preparado para recibirlas.\n\n¿Continuar?"),
    "gui.ready": _t("Ready. Choose the mode and press Connect. Type 'help' in the console to see the commands.",
                    "Prêt. Choisissez le mode et cliquez sur Connecter. Tapez 'help' dans la console pour voir les commandes.",
                    "Listo. Elija el modo y pulse Conectar. Escriba 'help' en la consola para ver los comandos."),
    "gui.alarm": _t("ALARM: {name}", "ALARME : {name}", "ALARMA: {name}"),
    "gui.alarm_active": _t("ACTIVE ", "ACTIVE ", "ACTIVA "),
    "gui.alarm_normal": _t("normal ", "normale", "normal "),
    "gui.read_only": _t("{tag} is read-only", "{tag} est en lecture seule", "{tag} es de solo lectura"),
    "gui.connect_first": _t("Connect first to be able to write", "Connectez-vous d'abord pour pouvoir écrire",
                            "Conecte primero para poder escribir"),
    "gui.write_title": _t("Write {tag}", "Écrire {tag}", "Escribir {tag}"),
    "gui.export_map_title": _t("Export Modbus map", "Exporter la table Modbus", "Exportar mapa Modbus"),
    "gui.export_trend_title": _t("Export trends", "Exporter les tendances", "Exportar tendencias"),
    "gui.map_exported": _t("Modbus map exported to {path}", "Table Modbus exportée vers {path}", "Mapa Modbus exportado a {path}"),
    "gui.trend_exported": _t("Trends exported to {path}", "Tendances exportées vers {path}", "Tendencias exportadas a {path}"),
    "gui.no_synoptic": _t("No synoptic for this machine", "Pas de synoptique pour cette machine", "Sin sinóptico para esta máquina"),
    "gui.lang_changed": _t("Language: English", "Langue : français", "Idioma: español"),
    "dlg.objects_title": _t("Add / remove chart objects", "Ajouter / retirer des objets du graphique",
                            "Agregar / eliminar objetos de la gráfica"),
    "dlg.objects_hdr": _t("Object|Description|Unit", "Objet|Description|Unité", "Objeto|Descripción|Unidad"),
    "dlg.objects_hint": _t("Check the objects you want to see in the chart:", "Cochez les objets à afficher dans le graphique :",
                           "Marque los objetos que quiere ver en la gráfica:"),
    # ---------------------------------------------------------------- trend
    "trend.window": _t("Window:", "Fenêtre :", "Ventana:"),
    "trend.pause": _t("Pause", "Pause", "Pausar"),
    "trend.resume": _t("Resume", "Reprendre", "Reanudar"),
    "trend.count": _t("{n} objects in chart", "{n} objets dans le graphique", "{n} objetos en gráfica"),
    "trend.states": _t("States", "États", "Estados"),
    "trend.no_unit": _t("no unit", "sans unité", "sin unidad"),
    "trend.time": _t("time", "temps", "tiempo"),
    "trend.1h": _t("1 hour", "1 heure", "1 hora"),
    # ---------------------------------------------------------------- synoptic
    "syn.enable": _t("FRYER ON / OFF", "FRITEUSE MARCHE / ARRÊT", "FREIDORA ON / OFF"),
    "syn.alarms": _t("ALARMS: ", "ALARMES : ", "ALARMAS: "),
    "syn.left": _t("LEFT VAT", "CUVE GAUCHE", "TINA IZQUIERDA"),
    "syn.right": _t("RIGHT VAT", "CUVE DROITE", "TINA DERECHA"),
    "syn.oil_t": _t("OIL T", "T HUILE", "T ACEITE"),
    "syn.sp_t": _t("COOK T SP", "CONSIGNE T", "SP T COCCIÓN"),
    "syn.sp_time": _t("COOK TIME", "TEMPS CUISSON", "TIEMPO COCCIÓN"),
    "syn.level": _t("Level {v:.0f} %", "Niveau {v:.0f} %", "Nivel {v:.0f} %"),
    "syn.heat": _t("Heat {v:.0f} %", "Chauffe {v:.0f} %", "Calor {v:.0f} %"),
    "syn.batches": _t("Batches {n} / {m}", "Paniers {n} / {m}", "Tandas {n} / {m}"),
    "syn.filter_due": _t("FILTER DUE", "FILTRATION REQUISE", "FILTRADO REQUERIDO"),
    "syn.btn_cook": _t("COOK", "CUIRE", "COCINAR"),
    "syn.btn_cancel": _t("CANCEL", "ANNULER", "CANCELAR"),
    "syn.btn_filter": _t("FILTER", "FILTRER", "FILTRAR"),
    "syn.btn_idle": _t("IDLE", "VEILLE", "REPOSO"),
    "syn.btn_reset": _t("RESET", "RÉARMER", "RESET"),
    "syn.hood": _t("VENTLESS HOOD", "HOTTE SANS ÉVACUATION", "CAMPANA SIN DUCTO"),
    "syn.hepa": _t("HEPA dP", "HEPA dP", "HEPA dP"),
    "syn.airflow": _t("AIRFLOW", "DÉBIT", "CAUDAL"),
    "syn.drain": _t("DRAIN", "VIDANGE", "DRENAJE"),
    "syn.open": _t("OPEN", "OUVERTE", "ABIERTA"),
    "syn.closed": _t("CLOSED", "FERMÉE", "CERRADA"),
    "syn.pan": _t("FILTER PAN", "BAC DE FILTRATION", "BANDEJA DE FILTRADO"),
    "syn.pump": _t("OIL PUMP", "POMPE À HUILE", "BOMBA DE ACEITE"),
    "syn.hl": _t("HI-LIMIT TRIPPED", "THERMOSTAT DE SÉCURITÉ DÉCLENCHÉ", "HI-LIMIT DISPARADO"),
    "syn.setpoints": _t("SETTINGS (double-click to change)", "RÉGLAGES (double-clic pour modifier)",
                        "AJUSTES (doble clic para cambiar)"),
    "syn.sp_idle_t": _t("IDLE T SP", "CONSIGNE VEILLE", "SP T REPOSO"),
    "syn.sp_idle_delay": _t("AUTO IDLE AFTER", "VEILLE AUTO APRÈS", "REPOSO AUTO TRAS"),
    "syn.sp_batches": _t("FILTER EVERY", "FILTRER TOUS LES", "FILTRAR CADA"),
    "syn.sp_filter_time": _t("FILTER TIME", "DURÉE FILTRATION", "TIEMPO FILTRADO"),
}
