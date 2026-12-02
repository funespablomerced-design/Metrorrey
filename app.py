import streamlit as st
import folium


from MetroMonterrey import COORDS, LINEAS, calcular_ruta, estacion_del_nodo, obtener_lineas

st.set_page_config(page_title='Metro Monterrey', page_icon='🚇',layout="wide")

datos, mapa = st.columns([27,73])
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 4rem;
        padding-bottom: 0rem;
        padding-left: 1rem;
        padding-right: 1rem;
    }
    [data-testid="stColumn"]:has(.st-key-mapa) {
        position: sticky;
        top: 3.75rem;
        align-self: flex-start;
    }
    .st-key-mapa [data-testid="stElementContainer"],
    .st-key-mapa iframe {
        height: calc(100vh - 4rem) !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
with datos:
    st.title("Metrorrey", icon='🚇')
    st.markdown(
        """
        <p style="margin-top: -20px; padding-left: 54px">Calculador de rutas con A*</p>
        """,
        unsafe_allow_html=True)

    if 'origen' not in st.session_state:
        st.session_state['origen'] = None
    if 'destino' not in st.session_state:
        st.session_state['destino'] = None

    def intercambio():
        cachee = st.session_state['destino']
        st.session_state['destino'] = st.session_state['origen']
        st.session_state['origen'] = cachee

    origen: str | None = st.selectbox('ORIGEN', COORDS.keys(), index=None, key='origen')
    with st.container(horizontal=True, key="boton"):
        st.space('stretch')
        st.button('🗘', on_click=intercambio)
        st.space('small')
        st.markdown('<style> .st-key-boton {margin-bottom: -1.75rem;} </style>', unsafe_allow_html=True)
    destino: str | None = st.selectbox('DESTINO', COORDS.keys(), index=None, key='destino')


    with st.container(horizontal=True):
        requiere_ascensor = st.toggle('Requiere de ascensor', value=False)
        hora = st.time_input('Hora de salida')
        hora_min = hora.minute + hora.hour * 60


    def hora_str(minutos: int) -> str:
        h, m = divmod(round(minutos), 60)
        return f'{h % 24:02d}:{m:02d}'




    st.write('---')
    resultado: dict | None = None
    if origen and destino:
        resultado, error = calcular_ruta(origen, destino, hora_min, requiere_ascensor)
        if error:
            st.error(error)
        elif origen == destino:
            st.warning('El origen y destino son la misma estación.')
        else:
            llegada = (resultado['hora'] + resultado['tiempo_min']) % (24 * 60)
            if 30 < llegada < 5 * 60:
                st.warning(f'⚠️ Este viaje llegaría a las {hora_str(llegada)}, después del cierre del metro (00:30). '
                           'Podrías quedarte sin servicio antes de llegar.')
            tiempo, dato, valor = st.columns([45, 35, 20])
            with tiempo:
                st.markdown(f'''<p style="margin-top: -15px;"><span style="font-size: 80px; font-weight: bold;">{round(resultado['tiempo_min'])}</span><span style="font-size: 31px; color: #8c8b8b;"> min</span></p>''', unsafe_allow_html=True)
            with dato:
                st.markdown('<p style="font-size: 15px; color: #8c8b8b; margin-top: -15px;">Hora de llegada</p>',
                            unsafe_allow_html=True, text_alignment='right')
                st.markdown('<p style="font-size: 15px; color: #8c8b8b; margin-top: -15px;">Distancia</p>', unsafe_allow_html=True, text_alignment='right')
                st.markdown('<p style="font-size: 15px; color: #8c8b8b; margin-top: -15px;">Transbordos</p>', unsafe_allow_html=True, text_alignment='right')
                st.markdown('<p style="font-size: 15px; color: #8c8b8b; margin-top: -15px;">Paradas</p>', unsafe_allow_html=True, text_alignment='right')
            
            with valor:
                st.markdown(f"<p style='font-size: 15px; margin-top: -15px; font-weight: bold;'>{hora_str(resultado['hora'] + resultado['tiempo_min'])}</p>",
                            unsafe_allow_html=True, text_alignment="right")
                st.markdown(f'<p style="font-size: 15px; margin-top: -15px; font-weight: bold;">{round(resultado['distancia_km'], 1)} km</p>',
                            unsafe_allow_html=True, text_alignment='right')
                st.markdown(f'<p style="font-size: 15px; margin-top: -15px; font-weight: bold;">{resultado['numero_transbordos']}</p>',
                            unsafe_allow_html=True, text_alignment='right')
                st.markdown(f'<p style="font-size: 15px; margin-top: -15px; font-weight: bold;">{len(resultado['pasos']) - resultado['numero_transbordos'] - 1}</p>',
                            unsafe_allow_html=True, text_alignment='right')



            def agrupar_tramos(pasos: list):
                tramos = []
                camino = 0
                espera = 0
                vagon = None
                hubo_transbordo = False

                for paso in pasos:
                    tipo = paso["tipo"]
                    if tipo == "transbordo":
                        hubo_transbordo = True
                        vagon = paso.get("vagon")
                        espera += paso.get("espera", 0)
                        camino += paso.get("minutos", 0) - espera
                    elif tipo == "espera":
                        espera += paso.get("minutos", 0)

                    else:
                        misma_linea = tramos and tramos[-1]["linea"] == paso["linea"]
                        if misma_linea and not hubo_transbordo:
                            tramos[-1]["estaciones"].append(paso["destino"])
                            tramos[-1]["minutos"] += paso["minutos"]
                        else:

                            tramos.append({
                                "linea": paso["linea"],
                                "estaciones": [paso["origen"], paso["destino"]],
                                "minutos": paso["minutos"],
                                "tiempo_camino": camino or 0,
                                "tiempo_espera": espera or 0,
                                "vagon": vagon,
                            })
                        camino = 0
                        espera = 0
                        vagon = None
                        hubo_transbordo = False
                return tramos



            COLOR_LINEA = {"L1": "yellow", "L2": "green", "L3": "red"}
            EMOJI_LINEA = {"L1": "🟡", "L2": "🟢", "L3": "🔴"}


            def timeline(pasos):
                tramos = agrupar_tramos(pasos)

                if tramos:

                    inicio = resultado['hora']
                    reloj = inicio
                    st.markdown(f"### 📍 {tramos[0]['estaciones'][0]}")
                    st.caption("Salida")

                    for i, tr in enumerate(tramos):
                        est = tr["estaciones"]
                        linea = tr["linea"]
                        numero = linea[1:]

                        if i > 0:
                            reloj += tr["tiempo_camino"]

                            st.markdown(f"**🔄 {est[0]}** · {hora_str(reloj)}")
                            st.caption(f"<p style='margin-top: -15px'>🚶 Cambia a Línea {numero} en {est[0]}, unos {round(tr['tiempo_camino'])} min a pie</p>", unsafe_allow_html=True)
                            if tr['vagon']:
                                st.caption(f"<p style='margin-top: -15px'>🚃 Para este transbordo conviene viajar en la zona del tren: {tr['vagon']}</p>", unsafe_allow_html=True)

                        orden = LINEAS[linea]
                        hacia_adelante = orden.index(est[0]) < orden.index(est[-1])
                        direccion = orden[-1] if hacia_adelante else orden[0]

                        with st.container(border=True):
                            reloj += tr['tiempo_espera']

                            st.markdown(f' :gray[:small[Espera {tr['tiempo_espera']:.0f} min ·]] :blue-badge[{hora_str(reloj)}]', text_alignment='center')
                            st.markdown(
                                f"{EMOJI_LINEA[linea]} :{COLOR_LINEA[linea]}-badge[Línea {numero}] "
                                f"dirección **{direccion}**"
                            )
                            st.caption(f"{len(est) - 1} {'paradas' if len(est) - 1 > 1 else 'parada'} · {tr['minutos']:.1f} min")

                            intermedias = est[1:-1]
                            if intermedias:
                                with st.expander(f"Pasa por {len(intermedias)} estaciones"):
                                    for e in intermedias:
                                        st.write(f"• {e}")

                            reloj += tr['minutos']

                            st.markdown(f':gray[:small[Llegada ·]] :blue-badge[{hora_str(reloj)}]', text_alignment='center')

                    st.markdown(f"### 🏁 {tramos[-1]['estaciones'][-1]}")
                    st.caption(f"Llegada · {hora_str(reloj)}")

            timeline(resultado['pasos'])



with mapa:
    def crear_mapa(resultado: dict | None = None):

        lats = [c[0] for c in COORDS.values()]
        lons = [c[1] for c in COORDS.values()]
        centro = [(max(lats) + min(lats)) / 2, (max(lons) + min(lons)) / 2]

        mapa = folium.Map(location=centro, zoom_start=13, tiles="OpenStreetMap")
        css = """
        <style> 
            .leaflet-tile-pane {
                filter: grayscale(100%) contrast(0.95) brightness(0.5);
            } 
        </style>
        """
        mapa.get_root().header.add_child(folium.Element(css))

        colores_linea = {
            "L1": "#f9b036",
            "L2": "#68b75d",
            "L3": "#e9511c",
        }

        opacity = 0.9

        if resultado:
            opacity = 0.4
            estaciones_ruta = []
            for nodo in resultado["ruta_nodos"]:
                est = estacion_del_nodo(nodo)
                if not estaciones_ruta or estaciones_ruta[-1] != est:
                    estaciones_ruta.append(est)

            if len(estaciones_ruta) > 1:
                puntos_ruta = [COORDS[est] for est in estaciones_ruta]
                folium.PolyLine(
                    locations=puntos_ruta,
                    color="#C736D9",
                    weight=7,
                    opacity=0.95,
                    tooltip="Ruta más rápida (A*)",
                ).add_to(mapa)

                for index in range(len(puntos_ruta) - 1):
                    lineas = obtener_lineas(estaciones_ruta[index])
                    color_punto = colores_linea.get(lineas[0]) if len(lineas) == 1 else '#ffffff'

                    folium.CircleMarker(
                        location=puntos_ruta[index],
                        radius=7,
                        color=color_punto,
                        fill=True,
                        fill_color="#000000",
                        fill_opacity=0.9,
                        opacity=0.95,
                        popup=estaciones_ruta[index],
                        tooltip=estaciones_ruta[index],
                    ).add_to(mapa)

                folium.Marker(
                    location=COORDS[estaciones_ruta[0]],
                    popup=f"Origen: {estaciones_ruta[0]}",
                    tooltip=f"Origen: {estaciones_ruta[0]}",
                    icon=folium.Icon(color="blue", icon="play", prefix="fa"),
                ).add_to(mapa)

                folium.Marker(
                    location=COORDS[estaciones_ruta[-1]],
                    popup=f"Destino: {estaciones_ruta[-1]}",
                    tooltip=f"Destino: {estaciones_ruta[-1]}",
                    icon=folium.Icon(color="red", icon="flag-checkered", prefix="fa"),
                ).add_to(mapa)

        for linea, estaciones in LINEAS.items():
            puntos = [COORDS[est] for est in estaciones]
            folium.PolyLine(
                locations=puntos,
                color=colores_linea.get(linea),
                weight=4,
                opacity=opacity,
                tooltip=linea,
            ).add_to(mapa)

        for punto, (lat, lon) in COORDS.items():
            lineas = obtener_lineas(punto)
            color_punto = colores_linea.get(lineas[0]) if len(lineas) == 1 else '#ffffff'

            folium.CircleMarker(
                location=(lat, lon),
                radius=6,
                color=color_punto,
                fill=True,
                fill_color="#000000",
                fill_opacity=0.9,
                opacity=opacity,
                popup=punto,
                tooltip=punto,
            ).add_to(mapa)

        return mapa.get_root().render()

    with st.container(key='mapa'):
        html_mapa = crear_mapa(resultado)
        st.iframe(html_mapa)
