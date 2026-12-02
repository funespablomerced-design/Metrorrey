# Calculamos la ruta más rápida en el Metrorrey con A* (networkx)
from math import hypot
import networkx as nx



# -----------------------------------------------------------------------------
# 1. DATOS
# -----------------------------------------------------------------------------

# Coordenadas (latitud, longitud) según google maps
COORDS = {
    "Talleres": (25.75966, -100.36894),
    "San Bernabé": (25.74842, -100.36091),
    "Unidad Modelo": (25.74147, -100.35522),
    "Aztlán": (25.73120, -100.34662),
    "Penitenciaría": (25.72297, -100.34244),
    "Alfonso Reyes": (25.71552, -100.34254),
    "Mitras": (25.70571, -100.34109),
    "Simón Bolívar": (25.69787, -100.34420),
    "Hospital": (25.69196, -100.34525),
    "Edison": (25.68692, -100.33445),
    "Central": (25.68708, -100.32659),
    "Cuauhtémoc": (25.68637, -100.31503),
    "Del Golfo": (25.68517, -100.30544),
    "Félix U. Gómez": (25.68409, -100.29801),
    "Parque Fundidora": (25.68384, -100.28969),
    "Y Griega": (25.68299, -100.27678),
    "Eloy Cavazos": (25.68021, -100.26619),
    "Lerdo de Tejada": (25.67968, -100.25392),
    "Exposición": (25.67942, -100.24246),
    "Sendero": (25.76866, -100.29405),
    "Santiago Tapia": (25.75930, -100.29177),
    "San Nicolás": (25.75335, -100.29462),
    "Anáhuac": (25.73983, -100.30426),
    "Universidad": (25.72507, -100.30394),
    "Niños Héroes": (25.71684, -100.31512),
    "Regina": (25.70784, -100.31595),
    "General Anaya": (25.69685, -100.31934),
    "Alameda": (25.67668, -100.31750),
    "Fundadores": (25.67213, -100.31613),
    "Padre Mier": (25.66852, -100.31696),
    "General I. Zaragoza": (25.66780, -100.30758),
    "Santa Lucía": (25.67073, -100.30018),
    "Colonia Obrera": (25.67776, -100.29953),
    "Metalúrgicos": (25.69024, -100.29809),
    "Colonia Moderna": (25.70046, -100.29560),
    "Ruiz Cortines": (25.70354, -100.28650),
    "Los Ángeles": (25.70717, -100.28347),
    "Hospital Metropolitano": (25.71405, -100.27579),
}

# Estaciones de cada línea, en orden. Las que están en más de una línea son los transbordos
LINEAS = {
    "L1": [
        "Talleres", "San Bernabé", "Unidad Modelo", "Aztlán", "Penitenciaría", "Alfonso Reyes", "Mitras",
        "Simón Bolívar", "Hospital", "Edison", "Central", "Cuauhtémoc", "Del Golfo", "Félix U. Gómez",
        "Parque Fundidora", "Y Griega", "Eloy Cavazos", "Lerdo de Tejada", "Exposición"],
    "L2": [
        "Sendero", "Santiago Tapia", "San Nicolás", "Anáhuac", "Universidad", "Niños Héroes", "Regina", "General Anaya",
        "Cuauhtémoc", "Alameda", "Fundadores", "Padre Mier", "General I. Zaragoza"],
    "L3": [
        "General I. Zaragoza", "Santa Lucía", "Colonia Obrera", "Félix U. Gómez", "Metalúrgicos", "Colonia Moderna",
        "Ruiz Cortines", "Los Ángeles", "Hospital Metropolitano"],
}

# Estaciones trasbordo
TRANSBORDOS = {
    "Cuauhtémoc": ("L1", "L2"),
    "General I. Zaragoza": ("L2", "L3"),
    "Félix U. Gómez": ("L1", "L3"),
}

# Tiempo medio estimado de transbordo andando (min). Estimación, no dato oficial
TIEMPOS_TRASBORDO = {
    "Cuauhtémoc": 3,
    "General I. Zaragoza": 1,
    "Félix U. Gómez": 3,
}

# Zona del tren recomendada para el transbordo, según la estación y la línea en la que llegas
VAGON_TRASBORDO = {
    ("Cuauhtémoc", "L1"): "delante si vas hacia Talleres; detrás si vas hacia Exposición",
    ("Cuauhtémoc", "L2"): "medio (sin verificar el extremo exacto)",
    ("Félix U. Gómez", "L1"): "medio",
    ("Félix U. Gómez", "L3"): "medio",
    ("General I. Zaragoza", "L2"): "cualquiera (los trenes quedan contiguos)",
    ("General I. Zaragoza", "L3"): "cualquiera (los trenes quedan contiguos)",
}

# Horario de servicio: 05:00 - 00:30
def frecuencia(linea: str, minuto: int) -> float:
    # Minutos entre trenes de una línea a una hora dada (hora puesta como minutos desde medianoche, p.e. 14:00 -> 14*60)
    if 30 < minuto < 5 * 60:
        raise ValueError("El metro no presta servicio a esa hora (horario 05:00 - 00:30).")
    if linea != "L3" and (5 * 60 <= minuto < 10 * 60 or 14 * 60 + 30 <= minuto < 22 * 60 + 30):
        return 10
    return 15

def espera(linea: str, minuto: int) -> float:
    # Espera media en el andén: la mitad de la frecuencia
    return frecuencia(linea, minuto) / 2

"""
Estaciones con ascensor confirmadas por un informe de la auditoría de la Comisión Estatal de Derechos Humanos de Nuevo
León (CEDHNL) presentada el 13 de febrero de 2025 y cuyas inspecciones se realizaron entre noviembre y diciembre de
2023. La presencia no garantiza funcionamiento sino disponibilidad de infraestructura conocida.
"""
ASCENSOR = {"Cuauhtémoc", "Félix U. Gómez", "Eloy Cavazos", "Sendero", "Santiago Tapia",  "San Nicolás", "Anáhuac",
            "Universidad", "Niños Héroes", "Regina", "Hospital Metropolitano", "Los Ángeles", "Ruiz Cortines",
            "Colonia Moderna", "Metalúrgicos", "Colonia Obrera", "Santa Lucía"}



# -----------------------------------------------------------------------------
# 2. DISTANCIAS Y TIEMPOS
# -----------------------------------------------------------------------------

VELOCIDAD = 30  # km/h de media

# Claves reservadas para los nodos virtuales de inicio y fin
NODO_INICIO = "__INICIO__"
NODO_FIN = "__FIN__"

def distancia(a: str, b: str) -> float:
    """
    Distancia aproximada entre dos estaciones en km (en Monterrey: 111km por grado de latitud y 100km por grado de
    longitud). No representa la longitud exacta de las vías.
    """
    lat1, lon1 = COORDS[a]
    lat2, lon2 = COORDS[b]
    return hypot((lat1 - lat2) * 111, (lon1 - lon2) * 100)

def tiempo_entre_estaciones(a: str, b: str) -> float:
    # Tiempo medio de viaje entre dos estaciones consecutivas en min
    return distancia(a, b) / VELOCIDAD * 60

def estacion_del_nodo(nodo: tuple) -> str:
    # Devuelve el nombre de la estación asociado a un nodo del grafo
    if nodo[0] in (NODO_INICIO, NODO_FIN):
        return nodo[1]
    return nodo[0]

def heuristica(nodo: tuple, objetivo: tuple) -> float:
    # Calcula la heurística (el tiempo) sin transbordos
    estacion_actual = estacion_del_nodo(nodo)
    estacion_objetivo = estacion_del_nodo(objetivo)
    return tiempo_entre_estaciones(estacion_actual, estacion_objetivo)



# -----------------------------------------------------------------------------
# 3. CONSTRUCCIÓN DEL GRAFO
# -----------------------------------------------------------------------------

def obtener_lineas(estacion: str) -> list:
    # Busca las líneas de una estación
    resultado = []
    for linea, estaciones in LINEAS.items():
        if estacion in estaciones:
            resultado.append(linea)
    return resultado

def construir_grafo(origen: str, destino: str, hora: int, requiere_ascensor: bool = False) -> nx.DiGraph:
    # Construye el grafo
    if requiere_ascensor:
        estaciones_sin_ascensor = []
        for estacion in (origen, destino):
            if estacion not in ASCENSOR:
                estaciones_sin_ascensor.append(estacion)
        if estaciones_sin_ascensor:  # una lista devuelve FALSE si está vacía y TRUE en caso contrario
            nombres = " y ".join(estaciones_sin_ascensor)
            raise ValueError(f"La(s) estacion(es): {nombres} no dispone(n) de ascensor.")

    # Grafo dirigido: la espera de un transbordo depende de la línea a la que subes
    G = nx.DiGraph()

    # A) Recorridos normales: estaciones consecutivas de cada línea (en los dos sentidos)
    for linea, estaciones in LINEAS.items():
        for a, b in zip(estaciones, estaciones[1:]):
            for x, y in ((a, b), (b, a)):
                G.add_edge(
                    (x, linea),
                    (y, linea),
                    km=distancia(x, y),
                    min=tiempo_entre_estaciones(x, y),
                    tipo="trayecto",
                    linea=linea)

    # B) Transbordos: conexión entre los nodos de una misma estación física. Coste = andar + esperar el nuevo tren
    for estacion, (linea_a, linea_b) in TRANSBORDOS.items():
        if not requiere_ascensor or estacion in ASCENSOR:
            for desde, hacia in ((linea_a, linea_b), (linea_b, linea_a)):
                G.add_edge(
                    (estacion, desde),
                    (estacion, hacia),
                    km=0,
                    min=TIEMPOS_TRASBORDO[estacion] + espera(hacia, hora),
                    espera=espera(hacia, hora),
                    tipo="transbordo",
                    estacion=estacion,
                    linea_origen=desde,
                    linea_destino=hacia)

    # C) Nodos virtuales: conexión con todas las líneas presentes en la estación inicial/final. Al inicio se espera el
    # primer tren; al final el coste es cero
    nodo_inicio = (NODO_INICIO, origen)
    nodo_fin = (NODO_FIN, destino)
    G.add_node(nodo_inicio)
    G.add_node(nodo_fin)

    for linea in obtener_lineas(origen):
        G.add_edge(
            nodo_inicio,
            (origen, linea),
            km=0,
            min=espera(linea, hora),
            tipo="acceso",
            linea=linea)
    for linea in obtener_lineas(destino):
        G.add_edge(
            (destino, linea),
            nodo_fin,
            km=0,
            min=0,
            tipo="acceso")

    return G



# -----------------------------------------------------------------------------
# 4. ALGORITMO A*
# -----------------------------------------------------------------------------

def calcular_ruta(origen: str, destino: str, hora: int, requiere_ascensor: bool = False):
    # Calcula la ruta óptima con A* (hora = minutos desde medianoche)
    try:
        G = construir_grafo(origen, destino, hora, requiere_ascensor)
        inicio = (NODO_INICIO, origen)
        fin = (NODO_FIN, destino)

        ruta = nx.astar_path(
            G,
            inicio,
            fin,
            heuristic=heuristica,
            weight="min",
        )

    except (ValueError, nx.NetworkXNoPath, nx.NodeNotFound) as exc:
        return None, str(exc)

    tiempo_total = nx.path_weight(G, ruta, weight="min")
    distancia_total = nx.path_weight(G, ruta, weight="km")

    pasos = []
    numero_transbordos = 0

    for nodo_a, nodo_b in zip(ruta, ruta[1:]):
        datos = G[nodo_a][nodo_b]
        tipo = datos["tipo"]

        if tipo == "acceso" and datos["min"] > 0:
            pasos.append({
                "tipo": "espera",
                "linea": datos["linea"],
                "minutos": datos["min"],
                "km": 0,
            })
        elif tipo == "trayecto":
            pasos.append({
                "tipo": "trayecto",
                "linea": datos["linea"],
                "origen": estacion_del_nodo(nodo_a),
                "destino": estacion_del_nodo(nodo_b),
                "minutos": datos["min"],
                "km": datos["km"],
            })
        elif tipo == "transbordo":
            numero_transbordos += 1
            pasos.append({
                "tipo": "transbordo",
                "estacion": datos["estacion"],
                "linea_origen": nodo_a[1],
                "linea_destino": nodo_b[1],
                "minutos": datos["min"],
                "espera": datos["espera"],
                "vagon": VAGON_TRASBORDO.get((datos["estacion"], nodo_a[1]), "sin datos"),
                "km": 0,
            })

    resultado = {
        "origen": origen,
        "destino": destino,
        "hora": hora,
        "requiere_ascensor": requiere_ascensor,
        "grafo": G,
        "ruta_nodos": ruta,
        "pasos": pasos,
        "tiempo_min": tiempo_total,
        "distancia_km": distancia_total,
        "numero_transbordos": numero_transbordos,
    }
    return resultado, None

def mostrar_resultado(resultado: dict) -> None:
    # Imprime una descripción de la ruta calculada
    print(f"\nRuta: {resultado['origen']} -> {resultado['destino']}")
    print(f"Hora de salida: {resultado['hora'] // 60:02d}:{resultado['hora'] % 60:02d}")
    print("Necesita ascensor:", "Sí" if resultado["requiere_ascensor"] else "No")
    print("\nRecorrido:")

    for paso in resultado["pasos"]:
        if paso["tipo"] == "espera":
            print(f"  ESPERA del primer tren de {paso['linea']} ({paso['minutos']:.1f} min)")
        elif paso["tipo"] == "trayecto":
            print(
                f"  {paso['linea']}: {paso['origen']} -> {paso['destino']} ({paso['minutos']:.1f} min)"
            )
        else:
            print(
                f"  TRANSBORDO en {paso['estacion']}: "
                f"{paso['linea_origen']} -> {paso['linea_destino']} ({paso['minutos']:.1f} min, "
                f"de ellos {paso['espera']:.1f} de espera)\n"
                f"    Vagón recomendado en {paso['linea_origen']}: {paso['vagon']}"
            )

    print("\nResumen:")
    print(f"  Tiempo estimado total: {resultado['tiempo_min']:.1f} min")
    print(f"  Distancia aproximada: {resultado['distancia_km']:.2f} km")
    print(f"  Transbordos: {resultado['numero_transbordos']}")



# -----------------------------------------------------------------------------
# 5. ENTRADA Y SALIDA
# -----------------------------------------------------------------------------

def pedir_estacion(texto: str) -> str:
    # Entrada de datos
    estacion = input(texto)
    while estacion not in COORDS:
        estacion = input("Estación no reconocida. Escríbela igual que en la lista: ")
    return estacion


def pedir_hora(texto: str) -> int:
    # Pide una hora HH:MM y la devuelve en minutos desde medianoche
    while True:
        try:
            h, m = input(texto).strip().split(":")
            h, m = int(h), int(m)
            if 0 <= h < 24 and 0 <= m < 60:
                return h * 60 + m
        except ValueError:
            pass
        print("Formato no válido. Usa HH:MM, por ejemplo 08:30.")


def main() -> None:
    print("Estaciones disponibles:")
    print("\n".join(COORDS))

    origen = pedir_estacion("\nEstación de origen: ")
    destino = pedir_estacion("Estación de destino: ")
    hora = pedir_hora("Hora de salida (HH:MM): ")
    respuesta = input("¿Necesitas ascensor? (s/n): ").strip().lower()
    requiere_ascensor = respuesta in {"s", "si", "sí"}

    resultado, error = calcular_ruta(origen, destino, hora, requiere_ascensor)
    if error:
        print(f"\nNo se pudo calcular la ruta: {error}")
        return

    mostrar_resultado(resultado)


if __name__ == "__main__":
    main()