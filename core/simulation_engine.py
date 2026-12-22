from components.generator import Generator
from components.circuit_breaker import CircuitBreaker
from components.busbar import Busbar
from components.feeder import Feeder
from components.electrical_load import Load
from components.protection_relay import ProtectionRelay
from config.equipment_config import DEFAULT_GENERATORS, DEFAULT_FEEDERS
from config.system_config import SYNC_TOLERANCE, BUSBAR_LIVE_THRESHOLD_V
from core.event_manager import EventManager
from core.electrical_network import ElectricalNetwork


class MarinePowerSystem:
    def __init__(self, event_manager: EventManager | None = None):
        self.events = event_manager or EventManager()

        # 1. Inisialisasi komponen fisik
        g1_cfg, g2_cfg = DEFAULT_GENERATORS[0], DEFAULT_GENERATORS[1]
        self.gen1 = Generator(**g1_cfg)
        self.gen1_cb = CircuitBreaker("GCB-1")
        self.gen1_relay = ProtectionRelay("REL-DG1")

        self.gen2 = Generator(**g2_cfg)
        self.gen2_cb = CircuitBreaker("GCB-2")
        self.gen2_relay = ProtectionRelay("REL-DG2")

        self.busbar = Busbar("MSB-440V")

        for f_cfg in DEFAULT_FEEDERS:
            load = Load(f_cfg["load_name"], rated_kw=f_cfg["rated_kw"], power_factor=f_cfg["pf"])
            feeder = Feeder(f_cfg["feeder"], load)
            cb = CircuitBreaker(f_cfg["cb"])
            self.busbar.add_feeder(cb, feeder)

        # 2. Bangun topologi jaringan berbasis Node, Terminal, Wire, dan BreakerEdge
        self.net = ElectricalNetwork()
        self._build_network_topology()

        # 3. Status sinkronisasi untuk UI
        self.sync_dv = 0.0
        self.sync_df = 0.0
        self.sync_angle_deg = 0.0
        self.sync_target = self.gen2.name

        self._prev_overload = False
        self.events.info("SYS", "Marine Power System initialized (node-based network).")

    def _build_network_topology(self):
        # Node utama busbar
        self.node_msb = self.net.add_node("MSB-440V")

        # Generator 1 -> GCB-1 -> MSB-440V
        n_dg1 = self.net.add_node("N-DG1")
        t_g1_out = self.net.add_terminal(self.gen1.name, "OUT", n_dg1)
        t_gcb1_in = self.net.add_terminal(self.gen1_cb.name, "IN", n_dg1)
        t_gcb1_out = self.net.add_terminal(self.gen1_cb.name, "OUT", self.node_msb)
        self.net.connect_wire("W-DG1-GCB1", t_g1_out, t_gcb1_in, resistance_ohm=0.001)
        self.net.connect_breaker(self.gen1_cb, t_gcb1_in, t_gcb1_out)
        self.net.attach_generator(self.gen1, t_g1_out)

        # Generator 2 -> GCB-2 -> MSB-440V
        n_dg2 = self.net.add_node("N-DG2")
        t_g2_out = self.net.add_terminal(self.gen2.name, "OUT", n_dg2)
        t_gcb2_in = self.net.add_terminal(self.gen2_cb.name, "IN", n_dg2)
        t_gcb2_out = self.net.add_terminal(self.gen2_cb.name, "OUT", self.node_msb)
        self.net.connect_wire("W-DG2-GCB2", t_g2_out, t_gcb2_in, resistance_ohm=0.001)
        self.net.connect_breaker(self.gen2_cb, t_gcb2_in, t_gcb2_out)
        self.net.attach_generator(self.gen2, t_g2_out)

        # Feeders & Loads: MSB-440V -> CB-Feeder -> Wire -> Load
        for cb, feeder in self.busbar.feeders:
            n_load = self.net.add_node(f"N-{feeder.name}")
            t_cb_in = self.net.add_terminal(cb.name, "IN", self.node_msb)
            t_cb_out = self.net.add_terminal(cb.name, "OUT", n_load)
            t_load_in = self.net.add_terminal(feeder.load.name, "IN", n_load)
            self.net.connect_breaker(cb, t_cb_in, t_cb_out)
            self.net.connect_wire(f"W-{feeder.name}", t_cb_out, t_load_in, feeder.resistance_ohm)
            self.net.attach_load(feeder.load, t_load_in)

    def get_sync_status(self, gen: Generator) -> tuple[float, float, float, bool]:
        if self.busbar.voltage_v < BUSBAR_LIVE_THRESHOLD_V:
            return 0.0, 0.0, 0.0, gen.is_running and gen.voltage_v > 300.0

        if not gen.is_running:
            return 0.0, 0.0, 0.0, False

        dv = gen.voltage_v - self.busbar.voltage_v
        df = gen.frequency_hz - self.busbar.frequency_hz
        ang = self.sync_angle_deg

        is_ok = (
            abs(dv) <= SYNC_TOLERANCE["max_dv"]
            and abs(df) <= SYNC_TOLERANCE["max_df"]
            and abs(ang) <= SYNC_TOLERANCE["max_angle_deg"]
        )
        return dv, df, ang, is_ok

    def try_close_gcb(self, gen_index: int) -> tuple[bool, str]:
        gen = self.gen1 if gen_index == 1 else self.gen2
        cb = self.gen1_cb if gen_index == 1 else self.gen2_cb

        if not gen.is_running:
            msg = f"{gen.name} belum menyala."
            self.events.warning(cb.name, msg)
            return False, msg

        if self.busbar.voltage_v < BUSBAR_LIVE_THRESHOLD_V:
            cb.close()
            msg = f"{cb.name} CLOSED (Dead Bus)."
            self.events.info(cb.name, msg)
            return True, msg

        dv, df, ang, is_ok = self.get_sync_status(gen)
        if is_ok:
            cb.close()
            msg = f"{cb.name} SYNCHRONIZED & CLOSED (dV={dv:+.1f}V, dF={df:+.2f}Hz, Ang={ang:+.1f}°)"
            self.events.info(cb.name, msg)
            return True, msg

        msg = f"SYNC FAIL! dV={dv:+.1f}V, dF={df:+.2f}Hz, Ang={ang:+.1f}°"
        self.events.alarm(cb.name, msg)
        return False, msg

    def reset_gcb_trip(self, gen_index: int):
        cb = self.gen1_cb if gen_index == 1 else self.gen2_cb
        relay = self.gen1_relay if gen_index == 1 else self.gen2_relay
        if cb.is_tripped:
            cb.reset()
            relay.reset()
            self.events.info(cb.name, f"{cb.name} trip reset by operator.")

    def step(self, dt: float):
        # 1. Reset status node lalu temukan seluruh electrical island (BFS)
        self.net.reset_node_states()
        islands = self.net.find_islands()

        # 2. Selesaikan setiap island secara independen
        for island in islands:
            total_kw = sum(ld.active_kw for ld, _ in island.loads)
            total_kvar = sum(ld.reactive_kvar for ld, _ in island.loads)

            running_gens = [g for g, _ in island.generators if g.is_running]
            stopped_gens = [g for g, _ in island.generators if not g.is_running]

            for g in stopped_gens:
                g.update(0.0, 0.0, dt)

            if not running_gens:
                continue

            if len(running_gens) == 1:
                g = running_gens[0]
                g.update(total_kw, total_kvar, dt)
                island_v = g.voltage_v
                island_f = g.frequency_hz
                island_ang = g.phase_angle_deg
            else:
                # Simplified droop/bias sharing untuk N generator paralel dalam 1 island
                n = len(running_gens)
                avg_sp_f = sum(g.governor.setpoint_hz for g in running_gens) / n
                avg_sp_v = sum(g.avr.setpoint_v for g in running_gens) / n

                for g in running_gens:
                    # Izinkan sedikit nilai negatif (-0.2 .. 1.2) agar Reverse Power (ANSI 32) bisa diuji
                    share_p = max(-0.2, min(1.2, (1.0 / n) + (g.governor.setpoint_hz - avg_sp_f) / 2.4))
                    share_q = max(-0.2, min(1.2, (1.0 / n) + (g.avr.setpoint_v - avg_sp_v) / 40.0))
                    g.update(total_kw * share_p, total_kvar * share_q, dt)

                island_v = sum(g.voltage_v for g in running_gens) / n
                island_f = sum(g.frequency_hz for g in running_gens) / n
                island_ang = running_gens[0].phase_angle_deg

                for g in running_gens:
                    g.voltage_v = island_v
                    g.frequency_hz = island_f
                    g.phase_angle_deg = island_ang

            # Sebarkan tegangan, frekuensi, dan sudut fasa ke seluruh node dalam island
            for node_name in island.nodes:
                node = self.net.nodes[node_name]
                node.voltage_v = island_v
                node.frequency_hz = island_f
                node.phase_angle_deg = island_ang
                node.is_energized = island_v > 10.0

        # 3. Sinkronkan state busbar utama (MSB-440V) untuk SLD & UI
        self.busbar.voltage_v = self.node_msb.voltage_v
        self.busbar.frequency_hz = self.node_msb.frequency_hz
        self.busbar.phase_angle_deg = self.node_msb.phase_angle_deg
        self.busbar.total_kw = sum(
            feeder.load.active_kw
            for cb, feeder in self.busbar.feeders
            if cb.is_closed and self.node_msb.is_energized
        )
        self.busbar.total_kvar = sum(
            feeder.load.reactive_kvar
            for cb, feeder in self.busbar.feeders
            if cb.is_closed and self.node_msb.is_energized
        )

        # 4. Update data synchroscope
        g1_on = self.gen1.is_running and self.gen1_cb.is_closed
        g2_on = self.gen2.is_running and self.gen2_cb.is_closed
        target = self.gen2 if (g1_on and not g2_on) else self.gen1
        self.sync_target = target.name

        if self.busbar.voltage_v >= BUSBAR_LIVE_THRESHOLD_V and target.is_running:
            self.sync_dv = target.voltage_v - self.busbar.voltage_v
            self.sync_df = target.frequency_hz - self.busbar.frequency_hz
            self.sync_angle_deg = (
                self.sync_angle_deg + self.sync_df * 360.0 * dt + 180.0
            ) % 360.0 - 180.0
        else:
            self.sync_dv = 0.0
            self.sync_df = 0.0
            self.sync_angle_deg = 0.0

        # 5. Evaluasi alarm overload busbar
        online_cap = (
            (self.gen1.rated_kw if g1_on else 0.0)
            + (self.gen2.rated_kw if g2_on else 0.0)
        )
        is_overload = online_cap > 0.0 and self.busbar.total_kw > (0.95 * online_cap)
        if is_overload and not self._prev_overload:
            self.events.alarm("MSB-440V", f"Busbar high load: {self.busbar.total_kw:.0f} / {online_cap:.0f} kW")
        elif not is_overload and self._prev_overload:
            self.events.info("MSB-440V", "Busbar load returned to normal.")
        self._prev_overload = is_overload

        # 6. Evaluasi relay proteksi (Overload & Reverse Power)
        for gen, cb, relay in (
            (self.gen1, self.gen1_cb, self.gen1_relay),
            (self.gen2, self.gen2_cb, self.gen2_relay),
        ):
            reason = relay.evaluate(gen.active_kw, gen.rated_kw, cb.is_closed, dt)
            if reason:
                cb.trip()
                self.events.trip(cb.name, f"{cb.name} TRIPPED: {reason}")