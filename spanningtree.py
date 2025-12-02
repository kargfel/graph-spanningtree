import random
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

# Konstanten
MAX_ROUNDS = 10_000
STABILITY_THRESHOLD = 100  # Runden ohne Änderung bis Konvergenz


@dataclass
class Node:
    """Repräsentiert einen Knoten. Nutzt dataclasses für weniger Boilerplate."""
    id: int
    name: str
    neighbors: Dict[int, int] = field(default_factory=dict)
    distance: float = float("inf")
    next_hop: Optional[int] = None

    def receive_pdu(self, sender_id: int, sender_dist: float, link_cost: int) -> bool:
        """Verarbeitet eine PDU. Gibt True zurück, wenn sich der Zustand geändert hat."""
        new_dist = sender_dist + link_cost
        if new_dist < self.distance:
            self.distance = new_dist
            self.next_hop = sender_id
            return True
        return False


class DistributedSpanningTree:
    def __init__(self, name: str = "Unknown"):
        self.graph_name = name
        self.nodes: Dict[int, Node] = {}
        self.root_id: Optional[int] = None

    def add_edge(self, u_id: int, v_id: int, cost: int):
        self.nodes[u_id].neighbors[v_id] = cost
        self.nodes[v_id].neighbors[u_id] = cost

    def initialize(self):
        """Reset für Simulation. Kleinste ID wird (statisch) als Ziel/Root angenommen."""
        if not self.nodes: return
        self.root_id = min(self.nodes.keys())

        for node in self.nodes.values():
            node.distance = 0 if node.id == self.root_id else float("inf")
            node.next_hop = node.id if node.id == self.root_id else None

    def run_simulation(self, seed: int = 42) -> int:
        """Führt den verteilten Algorithmus aus."""
        random.seed(seed)
        self.initialize()

        node_ids = list(self.nodes.keys())
        stable_rounds = 0
        total_rounds = 0

        while stable_rounds < STABILITY_THRESHOLD and total_rounds < MAX_ROUNDS:
            total_rounds += 1
            sender = self.nodes[random.choice(node_ids)]
            change_occurred = False

            # Broadcast an alle Nachbarn (Asynchrone Simulation)
            for neighbor_id, cost in sender.neighbors.items():
                neighbor = self.nodes[neighbor_id]
                if neighbor.receive_pdu(sender.id, sender.distance, cost):
                    change_occurred = True

            stable_rounds = 0 if change_occurred else (stable_rounds + 1)

        return total_rounds

    @classmethod
    def from_file(cls, path: Path) -> 'DistributedSpanningTree':
        """Robuster Parser mit Regex."""
        text = path.read_text(encoding='utf-8')

        # Graph Name extrahieren
        name_match = re.search(r'Graph\s+(\w+)', text)
        graph = cls(name_match.group(1) if name_match else "MyGraph")

        # Name-Mapping für Kanten-Definition
        name_to_id = {}

        # Zeilenweise parsen (ignoriert Kommentare und leere Zeilen)
        for line in text.splitlines():
            line = line.split('//')[0].strip()
            if not line: continue

            # Knoten: A=5;
            if (m := re.match(r'^(\w+)\s*=\s*(\d+);$', line)):
                name, nid = m.groups()
                nid = int(nid)
                name_to_id[name] = nid
                graph.nodes[nid] = Node(nid, name)

            # Kanten: A-B: 10;
            elif (m := re.match(r'^(\w+)\s*-\s*(\w+)\s*:\s*(\d+);$', line)):
                n1, n2, cost = m.groups()
                if n1 in name_to_id and n2 in name_to_id:
                    graph.add_edge(name_to_id[n1], name_to_id[n2], int(cost))
                else:
                    raise ValueError(f"Unbekannte Knoten in Kante: {line}")

        return graph

    def export_results(self, out_path: Path):
        """Generiert Output und Routing-Tabelle."""
        edges = []
        nodes_sorted = sorted(self.nodes.values(), key=lambda x: x.name)

        # 1. Konsolen-Output (Routing Table)
        print(f"\nSpanning-Tree ({self.graph_name})\n// Node: Next Hop -> Root")
        for node in nodes_sorted:
            hop_name = self.nodes[node.next_hop].name if node.next_hop else "None"
            dest = "Root" if node.id == self.root_id else hop_name
            print(f"{node.name}: -> {dest}")

        # 2. Kanten für Datei sammeln
        for node in self.nodes.values():
            if node.id != self.root_id and node.next_hop:
                # Kante speichern: (Child, Parent)
                # Sortierlogik: Sortiere basierend auf dem Namen des Knotens, der weiter weg ist (Child)
                edges.append((node.name, self.nodes[node.next_hop].name))

        # Sortieren nach dem ersten Element (Child-Name), wie im Original gewünscht
        edges.sort(key=lambda x: x[0])

        # 3. Datei schreiben
        content = [f"Spanning-Tree of {self.graph_name} {{", f"Root: {self.root_id};"]
        content += [f"{u} - {v};" for u, v in edges]
        content.append("}")

        out_path.write_text("\n".join(content), encoding="utf-8")
        print(f"\nErgebnis gespeichert in: {out_path.absolute()}")


def main():
    input_file = Path("graph_input.txt")
    output_file = Path("spanning_tree_result.txt")

    if not input_file.exists():
        print(f"Fehler: {input_file} nicht gefunden.")
        return

    try:
        st = DistributedSpanningTree.from_file(input_file)
        rounds = st.run_simulation()
        print(f"Simulation stabil nach {rounds} Runden.")
        st.export_results(output_file)

    except ValueError as e:
        print(f"Parsing Fehler: {e}")


if __name__ == "__main__":
    main()