"""
Shortest Path Between Two Cities on Java Island
Streamlit + Dijkstra (own implementation) + Folium + OSRM (real road routing)
"""

import heapq
import json
import math
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import folium
import streamlit as st
from streamlit_folium import st_folium

# ---------------------------------------------------------------------------
# 1. NETWORK DATA
# ---------------------------------------------------------------------------
# City center coordinates (latitude, longitude), west to east.
CITIES = {
    # Banten, DKI Jakarta, West Java
    "Cilegon": (-6.0025, 106.0111),
    "Serang": (-6.1201, 106.1503),
    "Tangerang": (-6.1783, 106.6319),
    "Jakarta": (-6.2088, 106.8456),
    "Bekasi": (-6.2349, 106.9896),
    "Bogor": (-6.5971, 106.8060),
    "Sukabumi": (-6.9277, 106.9300),
    "Cianjur": (-6.8200, 107.1425),
    "Karawang": (-6.3015, 107.3376),
    "Bandung": (-6.9175, 107.6191),
    "Garut": (-7.2279, 107.9087),
    "Tasikmalaya": (-7.3274, 108.2207),
    "Cirebon": (-6.7063, 108.5570),
    "Banjar": (-7.3707, 108.5395),
    # Central Java, DI Yogyakarta
    "Tegal": (-6.8694, 109.1402),
    "Pekalongan": (-6.8886, 109.6753),
    "Semarang": (-6.9667, 110.4167),
    "Kudus": (-6.8048, 110.8405),
    "Salatiga": (-7.3305, 110.5084),
    "Magelang": (-7.4797, 110.2177),
    "Solo": (-7.5755, 110.8243),
    "Yogyakarta": (-7.7956, 110.3695),
    "Purwokerto": (-7.4242, 109.2390),
    "Cilacap": (-7.7264, 109.0153),
    "Kebumen": (-7.6682, 109.6527),
    # East Java
    "Tuban": (-6.8976, 112.0647),
    "Bojonegoro": (-7.1502, 111.8816),
    "Madiun": (-7.6298, 111.5239),
    "Kediri": (-7.8480, 112.0178),
    "Blitar": (-8.0954, 112.1609),
    "Mojokerto": (-7.4726, 112.4338),
    "Surabaya": (-7.2575, 112.7521),
    "Pasuruan": (-7.6453, 112.9075),
    "Malang": (-7.9666, 112.6326),
    "Probolinggo": (-7.7543, 113.2159),
    "Lumajang": (-8.1335, 113.2225),
    "Jember": (-8.1845, 113.6680),
    "Situbondo": (-7.7064, 114.0098),
    "Banyuwangi": (-8.2192, 114.3691),
}

# Direct road connections between neighboring cities along the main corridors
# (North Coast road, Southern road, Trans-Java toll road, etc.).
# The distance of every connection is NOT typed in by hand: it is the real
# driving distance returned by the OSRM routing engine (OpenStreetMap data).
EDGES = [
    # West
    ("Cilegon", "Serang"),
    ("Serang", "Tangerang"),
    ("Tangerang", "Jakarta"),
    ("Jakarta", "Bekasi"),
    ("Jakarta", "Bogor"),
    ("Bekasi", "Karawang"),
    ("Karawang", "Bandung"),
    ("Karawang", "Cirebon"),
    ("Bogor", "Sukabumi"),
    ("Bogor", "Cianjur"),
    ("Sukabumi", "Cianjur"),
    ("Cianjur", "Bandung"),
    ("Bandung", "Garut"),
    ("Garut", "Tasikmalaya"),
    ("Tasikmalaya", "Banjar"),
    ("Bandung", "Cirebon"),
    ("Cirebon", "Tegal"),
    ("Banjar", "Purwokerto"),
    ("Banjar", "Cilacap"),
    # Central
    ("Tegal", "Pekalongan"),
    ("Tegal", "Purwokerto"),
    ("Pekalongan", "Semarang"),
    ("Semarang", "Kudus"),
    ("Semarang", "Salatiga"),
    ("Semarang", "Solo"),
    ("Salatiga", "Solo"),
    ("Salatiga", "Magelang"),
    ("Magelang", "Yogyakarta"),
    ("Solo", "Yogyakarta"),
    ("Purwokerto", "Cilacap"),
    ("Purwokerto", "Kebumen"),
    ("Cilacap", "Kebumen"),
    ("Kebumen", "Yogyakarta"),
    ("Kudus", "Tuban"),
    # East
    ("Solo", "Madiun"),
    ("Madiun", "Kediri"),
    ("Madiun", "Bojonegoro"),
    ("Bojonegoro", "Tuban"),
    ("Bojonegoro", "Surabaya"),
    ("Tuban", "Surabaya"),
    ("Surabaya", "Mojokerto"),
    ("Mojokerto", "Kediri"),
    ("Mojokerto", "Malang"),
    ("Kediri", "Blitar"),
    ("Blitar", "Malang"),
    ("Kediri", "Malang"),
    ("Surabaya", "Pasuruan"),
    ("Pasuruan", "Malang"),
    ("Pasuruan", "Probolinggo"),
    ("Probolinggo", "Situbondo"),
    ("Situbondo", "Banyuwangi"),
    ("Probolinggo", "Lumajang"),
    ("Malang", "Lumajang"),
    ("Lumajang", "Jember"),
    ("Jember", "Banyuwangi"),
]

OSRM_SERVERS = [
    "https://router.project-osrm.org",
    "https://routing.openstreetmap.de/routed-car",
]

NAVY = "#0B2545"
BLUE = "#13315C"
ACCENT = "#1F6FEB"
GREY = "#8D99AE"


# ---------------------------------------------------------------------------
# 2. ROAD DISTANCES AND ROUTE GEOMETRY (OSRM / OpenStreetMap)
# ---------------------------------------------------------------------------
def _http_get_json(url, timeout=25):
    req = urllib.request.Request(
        url, headers={"User-Agent": "java-shortest-path-student-app/1.0"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _coords(names):
    """OSRM wants 'lon,lat;lon,lat;...'"""
    return ";".join(f"{CITIES[n][1]},{CITIES[n][0]}" for n in names)


def _osrm_get(path):
    """Try each OSRM server in turn and return the first successful answer."""
    last_error = None
    for base in OSRM_SERVERS:
        try:
            data = _http_get_json(base + path)
            if data.get("code") == "Ok":
                return data
            last_error = RuntimeError(str(data.get("code", "unknown error")))
        except Exception as exc:  # network error, timeout, bad JSON, ...
            last_error = exc
        time.sleep(0.2)
    raise RuntimeError(f"OSRM request failed: {last_error}")


def _edge_distance_km(a, b):
    data = _osrm_get(f"/route/v1/driving/{_coords([a, b])}?overview=false")
    return round(data["routes"][0]["distance"] / 1000, 1)


@st.cache_data(ttl=86400, show_spinner="Loading road distances (first load can take a few seconds)...")
def load_edge_distances():
    """Return {(city_a, city_b): km} for every connection in EDGES."""
    names = list(CITIES.keys())
    index = {n: i for i, n in enumerate(names)}

    # 1) One request for the whole distance table.
    try:
        data = _osrm_get(f"/table/v1/driving/{_coords(names)}?annotations=distance")
        matrix = data["distances"]
        result = {}
        for a, b in EDGES:
            ab = matrix[index[a]][index[b]]
            ba = matrix[index[b]][index[a]]
            if ab is None or ba is None:
                raise ValueError("missing distance")
            result[(a, b)] = round((ab + ba) / 2000, 1)
        return result
    except Exception:
        pass

    # 2) Fallback: one routing request per connection (in parallel).
    with ThreadPoolExecutor(max_workers=4) as pool:
        values = list(pool.map(lambda e: _edge_distance_km(*e), EDGES))
    return dict(zip(EDGES, values))


@st.cache_data(ttl=86400, show_spinner="Drawing the road route...")
def load_route_geometry(path_names):
    """Return the real road geometry [(lat, lon), ...] through the given cities."""
    data = _osrm_get(
        f"/route/v1/driving/{_coords(path_names)}?overview=full&geometries=geojson"
    )
    coords = data["routes"][0]["geometry"]["coordinates"]
    return [(lat, lon) for lon, lat in coords]


# ---------------------------------------------------------------------------
# 3. GRAPH AND DIJKSTRA'S ALGORITHM
# ---------------------------------------------------------------------------
def build_graph(edge_km):
    """Build an undirected adjacency list: {city: {neighbor: distance}}."""
    graph = {city: {} for city in CITIES}
    for (a, b), km in edge_km.items():
        graph[a][b] = km
        graph[b][a] = km
    return graph


def dijkstra(graph, source, target):
    """
    Returns (total_distance, list_of_cities_on_route).
    If no route exists: (math.inf, []).
    """
    dist = {node: math.inf for node in graph}
    prev = {node: None for node in graph}
    dist[source] = 0
    heap = [(0, source)]
    visited = set()

    while heap:
        d, u = heapq.heappop(heap)
        if u in visited:
            continue
        visited.add(u)
        if u == target:
            break
        for v, w in graph[u].items():
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                prev[v] = u
                heapq.heappush(heap, (nd, v))

    if math.isinf(dist[target]):
        return math.inf, []

    path = []
    node = target
    while node is not None:
        path.append(node)
        node = prev[node]
    path.reverse()
    return round(dist[target], 1), path


def route_legs(graph, path):
    """Split a route into legs (city A, city B, distance)."""
    return [(a, b, graph[a][b]) for a, b in zip(path, path[1:])]


# ---------------------------------------------------------------------------
# 4. MAP
# ---------------------------------------------------------------------------
def build_map(edge_km, path=None, geometry=None, show_network=False):
    m = folium.Map(
        location=[-7.3, 109.9],
        zoom_start=7,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    # Optional schematic of which cities are connected (straight lines).
    if show_network:
        for (a, b), km in edge_km.items():
            folium.PolyLine(
                [CITIES[a], CITIES[b]],
                color="#6B7280",
                weight=2.5,
                opacity=0.9,
                dash_array="6",
                tooltip=f"{a} – {b}: {km} km",
            ).add_to(m)

    on_path = set(path or [])

    # City markers
    for city, (lat, lon) in CITIES.items():
        if path and city == path[0]:
            color, icon, label = "green", "play", "Starting city"
        elif path and city == path[-1]:
            color, icon, label = "red", "flag", "Destination city"
        elif city in on_path:
            color, icon, label = "blue", "circle", "Passed through"
        else:
            folium.CircleMarker(
                [lat, lon],
                radius=5,
                color=BLUE,
                fill=True,
                fill_color="#FFFFFF",
                fill_opacity=1,
                weight=2,
                tooltip=city,
            ).add_to(m)
            continue
        folium.Marker(
            [lat, lon],
            tooltip=f"{city} ({label})",
            popup=city,
            icon=folium.Icon(color=color, icon=icon, prefix="fa"),
        ).add_to(m)

    # Shortest route drawn along the real roads
    if path and len(path) > 1:
        line = geometry if geometry else None
        if line:
            folium.PolyLine(
                line, color=ACCENT, weight=5, opacity=0.9,
                tooltip="Shortest route (along real roads)",
            ).add_to(m)
        m.fit_bounds([CITIES[c] for c in path], padding=(40, 40))

    return m


# ---------------------------------------------------------------------------
# 5. UI
# ---------------------------------------------------------------------------
def inject_css():
    st.markdown(
        f"""
        <style>
        .block-container {{ padding-top: 1.5rem; max-width: 1200px; }}
        .hero {{
            background: linear-gradient(135deg, {NAVY} 0%, {BLUE} 100%);
            color: #fff; padding: 28px 32px; border-radius: 16px;
            margin-bottom: 20px;
        }}
        .hero h1 {{ color: #fff; font-size: 2rem; margin: 0 0 6px 0; }}
        .hero p {{ color: #D6E0F0; margin: 0; font-size: 1rem; }}
        .card {{
            background: #FFFFFF; border: 1px solid #E3E8EF; border-radius: 14px;
            padding: 18px 20px; box-shadow: 0 1px 3px rgba(11,37,69,.08);
            height: 100%;
        }}
        .card .label {{
            color: #6B7280; font-size: .78rem; text-transform: uppercase;
            letter-spacing: .06em; margin-bottom: 4px;
        }}
        .card .value {{ color: {NAVY}; font-size: 1.35rem; font-weight: 700; }}
        .card.accent {{ background: {NAVY}; border-color: {NAVY}; }}
        .card.accent .label {{ color: #AFC3E3; }}
        .card.accent .value {{ color: #fff; }}
        .route-box {{
            background: #F3F5F9; border-left: 5px solid {ACCENT};
            padding: 14px 18px; border-radius: 10px; color: {NAVY};
            font-weight: 600; margin: 14px 0;
        }}
        .leg {{
            display: flex; justify-content: space-between; padding: 8px 0;
            border-bottom: 1px solid #E3E8EF; color: #1F2937;
        }}
        .leg:last-child {{ border-bottom: none; }}
        .note {{ color: #6B7280; font-size: .85rem; }}
        div.stButton > button {{
            background: {ACCENT}; color: #fff; border: none; width: 100%;
            padding: .6rem 1rem; border-radius: 10px; font-weight: 600;
        }}
        div.stButton > button:hover {{ background: {BLUE}; color: #fff; }}
        @media (max-width: 640px) {{
            .hero {{ padding: 20px; }}
            .hero h1 {{ font-size: 1.4rem; }}
            .card .value {{ font-size: 1.1rem; }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header():
    st.markdown(
        """
        <div class="hero">
            <h1>🗺️ Shortest Path Between Two Cities on Java Island</h1>
            <p>Find the shortest route between two cities on Java Island based on
            real road distance, calculated with Dijkstra's algorithm and drawn
            along the actual roads.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def card(label, value, accent=False):
    cls = "card accent" if accent else "card"
    return f'<div class="{cls}"><div class="label">{label}</div><div class="value">{value}</div></div>'


def render_results(graph, start, end, km, path):
    st.markdown("### 📊 Results")
    c1, c2, c3 = st.columns(3)
    c1.markdown(card("📍 Starting City", start), unsafe_allow_html=True)
    c2.markdown(card("🏁 Destination City", end), unsafe_allow_html=True)
    c3.markdown(card("📏 Total Distance", f"{km:,.1f} km", accent=True),
                unsafe_allow_html=True)

    st.markdown(
        f'<div class="route-box">🛣️ Shortest Route: {" → ".join(path)}</div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns(2)
    with left:
        st.markdown("**Cities passed through**")
        for i, city in enumerate(path, 1):
            tag = " (start)" if i == 1 else " (destination)" if i == len(path) else ""
            st.markdown(f"{i}. {city}{tag}")
    with right:
        st.markdown("**Distance per segment**")
        legs_html = "".join(
            f'<div class="leg"><span>{a} → {b}</span><span><b>{d:,.1f} km</b></span></div>'
            for a, b, d in route_legs(graph, path)
        )
        st.markdown(f'<div class="card">{legs_html}</div>', unsafe_allow_html=True)


def render_data_source(edge_km):
    with st.expander("ℹ️ Data source & method"):
        st.markdown(
            """
**Method.** The road network is modeled as an undirected graph: cities are
nodes, and direct road connections between neighboring cities are edges weighted
by driving distance (km). The shortest route is found with Dijkstra's algorithm
(priority queue / `heapq`) and then drawn along the real roads.

**Data source.** Driving distances and route geometry are retrieved live from
the OSRM routing engine (Open Source Routing Machine, car profile), which uses
OpenStreetMap road data. The distances are not typed in manually. Only the list
of which neighboring cities are connected is defined in the code. Values are
rounded to 0.1 km and may differ slightly from other map services.

**References**

1. Luxen, D., & Vetter, C. (2011). Real-time routing with OpenStreetMap data. Proceedings of the 19th ACM SIGSPATIAL International Conference on Advances in Geographic Information Systems, 513-516.
2. Project OSRM. Open Source Routing Machine. https://project-osrm.org
3. OpenStreetMap contributors. OpenStreetMap. https://www.openstreetmap.org/copyright
4. Awalloedin, N., Gata, W., & Qomariyah, N. (2022). Algoritma Dijkstra dalam Penentuan Rute Terpendek pada Jalan Raya Antar Kota Jakarta-Tangerang. JUST IT: Jurnal Sistem Informasi, Teknologi Informatika dan Komputer, 13(1), 8-13. https://jurnal.umj.ac.id/index.php/just-it/article/download/8327/7937
5. Universitas Jember (2023). Implementasi Algoritma Dijkstra dalam Menentukan Rute Terpendek Jalan Antar Kota di Wilayah Jawa Timur Berbasis Website (Skripsi). https://repository.unej.ac.id/handle/123456789/122755
            """
        )
        rows = [
            {"City A": a, "City B": b, "Distance (km)": km}
            for (a, b), km in edge_km.items()
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# 6. TEAM
# ---------------------------------------------------------------------------
TEAM_MEMBERS = [
    {"name": "Mochamad Lutfi", "nim": "004202500104", "role": "Web Developer"},
    {"name": "Hammam Mujahid", "nim": "004202500013", "role": "Reporter"},
]


def render_team():
    st.markdown("### 👥 Our Team — Group 5 · Class 1")
    cols = st.columns(len(TEAM_MEMBERS))
    for col, m in zip(cols, TEAM_MEMBERS):
        col.markdown(
            f'<div class="card"><div class="label">{m["role"]}</div>'
            f'<div class="value" style="font-size:1.1rem;">{m["name"]}</div>'
            f'<div class="note">NIM {m["nim"]}</div></div>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# 7. MAIN
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(
        page_title="Shortest Path – Java Island",
        page_icon="🗺️",
        layout="wide",
    )
    inject_css()
    render_team()
    render_header()

    try:
        edge_km = load_edge_distances()
    except Exception:
        st.error(
            "The road routing service (OSRM) could not be reached right now. "
            "Please wait a moment and refresh the page."
        )
        st.stop()

    graph = build_graph(edge_km)
    city_list = list(CITIES.keys())

    col_form, col_map = st.columns([1, 2], gap="large")

    with col_form:
        st.markdown("### 🧭 Select Cities")
        start = st.selectbox("Starting City", city_list,
                             index=city_list.index("Jakarta"), key="start")
        # Destination options exclude the starting city, so both can never be the same.
        dest_options = [c for c in city_list if c != start]
        default_idx = dest_options.index("Surabaya") if "Surabaya" in dest_options else 0
        end = st.selectbox("Destination City", dest_options, index=default_idx, key="end")

        show_network = st.checkbox("Show network connections (schematic)", value=False)
        run = st.button("🔍 Find Shortest Route")

        if run:
            if start == end:
                st.error("The starting city and destination must be different.")
                st.session_state.pop("result", None)
            else:
                km, path = dijkstra(graph, start, end)
                if not path:
                    st.error(f"No route from {start} to {end} was found in the network.")
                    st.session_state.pop("result", None)
                else:
                    st.session_state["result"] = (start, end, km, path)

        st.markdown(
            f'<p class="note">{len(CITIES)} cities and {len(EDGES)} road connections. '
            "The thick blue line is the shortest route, drawn along the real roads.</p>",
            unsafe_allow_html=True,
        )

    # Show results only if they match the current selection
    result = st.session_state.get("result")
    if result and (result[0], result[1]) != (start, end):
        result = None

    path = result[3] if result else None
    geometry = None
    if path:
        try:
            geometry = load_route_geometry(tuple(path))
        except Exception:
            geometry = None

    with col_map:
        st_folium(
            build_map(edge_km, path, geometry, show_network),
            use_container_width=True,
            height=560,
            returned_objects=[],
            key=f"map_{show_network}_{'-'.join(path) if path else 'none'}",
        )
        if path and not geometry:
            st.warning("The road geometry could not be loaded, so only the cities are shown.")

    if result:
        render_results(graph, *result)

    render_data_source(edge_km)
    st.markdown(
        '<p class="note" style="text-align:center;margin-top:24px;">'
        "Industrial Engineering · Linear Algebra Project</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
