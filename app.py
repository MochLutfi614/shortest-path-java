"""
Shortest Path Between Two Cities on Java Island
Streamlit + Dijkstra (own implementation) + Folium
"""

import heapq
import math

import folium
import streamlit as st
from streamlit_folium import st_folium

# ---------------------------------------------------------------------------
# 1. NETWORK DATA
# ---------------------------------------------------------------------------
# City center coordinates (latitude, longitude).
CITIES = {
    "Jakarta": (-6.2088, 106.8456),
    "Bogor": (-6.5971, 106.8060),
    "Bandung": (-6.9175, 107.6191),
    "Cirebon": (-6.7063, 108.5570),
    "Semarang": (-6.9667, 110.4167),
    "Yogyakarta": (-7.7956, 110.3695),
    "Solo": (-7.5755, 110.8243),
    "Surabaya": (-7.2575, 112.7521),
    "Malang": (-7.9666, 112.6326),
    "Banyuwangi": (-8.2192, 114.3691),
}

# Road distances (km) between cities for direct road segments, rounded to the
# nearest km. Most segments were checked against driving-distance estimates on
# Rome2rio (accessed 11 Dec 2026). Segments Bandung-Cirebon, Bandung-Yogyakarta,
# Cirebon-Yogyakarta, Solo-Malang and Malang-Banyuwangi are still estimates and
# should be verified on Google Maps.
ROAD_DISTANCES_KM = [
    ("Jakarta", "Bogor", 60),
    ("Jakarta", "Bandung", 150),
    ("Jakarta", "Cirebon", 211),
    ("Bogor", "Bandung", 120),
    ("Bandung", "Cirebon", 130),
    ("Bandung", "Yogyakarta", 430),
    ("Cirebon", "Semarang", 229),
    ("Cirebon", "Yogyakarta", 340),
    ("Semarang", "Yogyakarta", 120),
    ("Semarang", "Solo", 100),
    ("Semarang", "Surabaya", 294),
    ("Yogyakarta", "Solo", 65),
    ("Solo", "Surabaya", 260),
    ("Solo", "Malang", 290),
    ("Surabaya", "Malang", 86),
    ("Surabaya", "Banyuwangi", 300),
    ("Malang", "Banyuwangi", 285),
]

NAVY = "#0B2545"
BLUE = "#13315C"
ACCENT = "#1F6FEB"
GREY = "#8D99AE"


def build_graph(edges):
    """Build an undirected adjacency list: {city: {neighbor: distance}}."""
    graph = {city: {} for city in CITIES}
    for a, b, km in edges:
        graph[a][b] = km
        graph[b][a] = km
    return graph


# ---------------------------------------------------------------------------
# 2. DIJKSTRA'S ALGORITHM
# ---------------------------------------------------------------------------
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
    return dist[target], path


def route_legs(graph, path):
    """Split a route into legs (city A, city B, distance)."""
    return [(a, b, graph[a][b]) for a, b in zip(path, path[1:])]


# ---------------------------------------------------------------------------
# 3. MAP
# ---------------------------------------------------------------------------
def build_map(graph, path=None):
    m = folium.Map(
        location=[-7.45, 110.2],
        zoom_start=7,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    # All network segments (grey)
    for a, b, km in ROAD_DISTANCES_KM:
        folium.PolyLine(
            [CITIES[a], CITIES[b]],
            color=GREY,
            weight=2,
            opacity=0.7,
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
                radius=6,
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

    # Shortest route (thick blue line)
    if path and len(path) > 1:
        coords = [CITIES[c] for c in path]
        folium.PolyLine(
            coords, color=ACCENT, weight=6, opacity=0.95,
            tooltip="Shortest route",
        ).add_to(m)
        m.fit_bounds(coords, padding=(40, 40))

    return m


# ---------------------------------------------------------------------------
# 4. UI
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
            <p>Find the shortest route between two major cities on Java Island based on
            road distance, calculated with Dijkstra's algorithm.</p>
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
    c3.markdown(card("📏 Total Distance", f"{km:,} km", accent=True),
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
            f'<div class="leg"><span>{a} → {b}</span><span><b>{d} km</b></span></div>'
            for a, b, d in route_legs(graph, path)
        )
        st.markdown(f'<div class="card">{legs_html}</div>', unsafe_allow_html=True)


def render_data_source(graph):
    with st.expander("ℹ️ Data source & method"):
        st.markdown(
            """
**Method.** The road network is modeled as an undirected graph: cities are
nodes, and direct inter-city road segments are edges weighted by distance (km).
Routes are found with Dijkstra's algorithm (priority queue / `heapq`).

**Data source.** Segment distances are road (driving) distances between city
centers, rounded to the nearest km. Most were checked against driving-distance
estimates on Rome2rio (accessed 11 December 2026). Five segments are still
estimates pending verification on Google Maps. Values may differ by a few km
depending on the exact start point and path.

**References**

1. Rome2rio. Driving distance between cities in Java. https://www.rome2rio.com (accessed 11 December 2026).
2. Trip.com. Surabaya ke Banyuwangi: Panduan Rute, Transportasi, dan Tips Perjalanan. https://id.trip.com/guide/transport/surabaya-ke-banyuwangi.html (accessed 11 December 2026).
3. Awalloedin, N., Gata, W., & Qomariyah, N. (2022). Algoritma Dijkstra dalam Penentuan Rute Terpendek pada Jalan Raya Antar Kota Jakarta–Tangerang. JUST IT: Jurnal Sistem Informasi, Teknologi Informatika dan Komputer, 13(1), 8–13. https://jurnal.umj.ac.id/index.php/just-it/article/download/8327/7937
4. Universitas Jember (2023). Implementasi Algoritma Dijkstra dalam Menentukan Rute Terpendek Jalan Antar Kota di Wilayah Jawa Timur Berbasis Website (Skripsi). https://repository.unej.ac.id/handle/123456789/122755
            """
        )
        rows = [
            {"City A": a, "City B": b, "Distance (km)": km}
            for a, b, km in ROAD_DISTANCES_KM
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)


# ---------------------------------------------------------------------------
# 5. MAIN
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# TEAM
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
def main():
    st.set_page_config(
        page_title="Shortest Path – Java Island",
        page_icon="🗺️",
        layout="wide",
    )
    inject_css()
    render_header()

    graph = build_graph(ROAD_DISTANCES_KM)
    city_list = list(CITIES.keys())

    col_form, col_map = st.columns([1, 2], gap="large")

    with col_form:
        st.markdown("### 🧭 Select Cities")
        start = st.selectbox("Starting City", city_list, index=0, key="start")
        # Destination options exclude the starting city, so both can never be the same.
        dest_options = [c for c in city_list if c != start]
        default_idx = dest_options.index("Surabaya") if "Surabaya" in dest_options else 0
        end = st.selectbox("Destination City", dest_options, index=default_idx, key="end")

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
            '<p class="note">Dashed grey lines are the road network, '
            'the thick blue line is the shortest route.</p>',
            unsafe_allow_html=True,
        )

    # Show results only if they match the current selection
    result = st.session_state.get("result")
    if result and (result[0], result[1]) != (start, end):
        result = None

    with col_map:
        path = result[3] if result else None
        st_folium(
            build_map(graph, path),
            use_container_width=True,
            height=520,
            returned_objects=[],
            key="map",
        )

    if result:
        render_results(graph, *result)

    render_data_source(graph)
    render_team()
    st.markdown(
        '<p class="note" style="text-align:center;margin-top:24px;">'
        "Industrial Engineering · Linear Algebra Project</p>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
