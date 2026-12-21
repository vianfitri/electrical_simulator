from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from components.circuit_breaker import CircuitBreaker
from components.generator import Generator
from components.electrical_load import Load


@dataclass
class Node:
    name: str
    voltage_v: float = 0.0
    frequency_hz: float = 0.0
    phase_angle_deg: float = 0.0
    is_energized: bool = False


@dataclass
class Terminal:
    name: str
    owner_name: str
    node: Optional[Node] = None


@dataclass
class Wire:
    name: str
    t_from: Terminal
    t_to: Terminal
    resistance_ohm: float = 0.001
    is_broken: bool = False  # Untuk simulasi kabel putus / open-circuit fault

    @property
    def is_conducting(self) -> bool:
        return (
            not self.is_broken
            and self.t_from.node is not None
            and self.t_to.node is not None
        )


@dataclass
class BreakerEdge:
    name: str
    breaker: CircuitBreaker
    t_from: Terminal
    t_to: Terminal

    @property
    def is_conducting(self) -> bool:
        return (
            self.breaker.is_closed
            and self.t_from.node is not None
            and self.t_to.node is not None
        )


@dataclass
class ElectricalIsland:
    nodes: Set[str] = field(default_factory=set)
    generators: List[Tuple[Generator, Terminal]] = field(default_factory=list)
    loads: List[Tuple[Load, Terminal]] = field(default_factory=list)


class ElectricalNetwork:
    def __init__(self):
        self.nodes: Dict[str, Node] = {}
        self.terminals: Dict[str, Terminal] = {}
        self.wires: List[Wire] = []
        self.breakers: List[BreakerEdge] = []
        self._attached_generators: List[Tuple[Generator, Terminal]] = []
        self._attached_loads: List[Tuple[Load, Terminal]] = []

    def add_node(self, name: str) -> Node:
        if name not in self.nodes:
            self.nodes[name] = Node(name=name)
        return self.nodes[name]

    def add_terminal(self, owner_name: str, pin_name: str, node: Optional[Node] = None) -> Terminal:
        full_name = f"{owner_name}.{pin_name}"
        t = Terminal(name=full_name, owner_name=owner_name, node=node)
        self.terminals[full_name] = t
        return t

    def connect_wire(self, name: str, t_from: Terminal, t_to: Terminal, resistance_ohm: float = 0.001) -> Wire:
        w = Wire(name=name, t_from=t_from, t_to=t_to, resistance_ohm=resistance_ohm)
        self.wires.append(w)
        return w

    def connect_breaker(self, breaker: CircuitBreaker, t_from: Terminal, t_to: Terminal) -> BreakerEdge:
        be = BreakerEdge(name=breaker.name, breaker=breaker, t_from=t_from, t_to=t_to)
        self.breakers.append(be)
        return be

    def attach_generator(self, gen: Generator, terminal: Terminal):
        self._attached_generators.append((gen, terminal))

    def attach_load(self, load: Load, terminal: Terminal):
        self._attached_loads.append((load, terminal))

    def _build_adjacency(self) -> Dict[str, Set[str]]:
        adj: Dict[str, Set[str]] = {n: set() for n in self.nodes}
        for w in self.wires:
            if w.is_conducting:
                u, v = w.t_from.node.name, w.t_to.node.name
                adj[u].add(v)
                adj[v].add(u)
        for b in self.breakers:
            if b.is_conducting:
                u, v = b.t_from.node.name, b.t_to.node.name
                adj[u].add(v)
                adj[v].add(u)
        return adj

    def find_islands(self) -> List[ElectricalIsland]:
        """Temukan seluruh kelompok node yang terhubung secara elektrik (BFS)."""
        adj = self._build_adjacency()
        visited: Set[str] = set()
        islands: List[ElectricalIsland] = []

        for node_name in self.nodes:
            if node_name in visited:
                continue
            q = deque([node_name])
            visited.add(node_name)
            island = ElectricalIsland()
            while q:
                cur = q.popleft()
                island.nodes.add(cur)
                for nxt in adj[cur]:
                    if nxt not in visited:
                        visited.add(nxt)
                        q.append(nxt)
            islands.append(island)

        # Petakan generator dan beban ke masing-masing island berdasarkan node terminalnya
        for island in islands:
            for gen, term in self._attached_generators:
                if term.node and term.node.name in island.nodes:
                    island.generators.append((gen, term))
            for load, term in self._attached_loads:
                if term.node and term.node.name in island.nodes:
                    island.loads.append((load, term))

        return islands

    def reset_node_states(self):
        for n in self.nodes.values():
            n.voltage_v = 0.0
            n.frequency_hz = 0.0
            n.is_energized = False