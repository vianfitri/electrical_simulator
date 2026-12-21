from components.generator import Generator
from components.circuit_breaker import CircuitBreaker
from components.busbar import Busbar
from components.feeder import Feeder
from components.electrical_load import Load
from components.protection_relay import ProtectionRelay
from config.equipment_config import DEFAULT_GENERATORS, DEFAULT_FEEDERS
from config.system_config import SYNC_TOLERANCE, BUSBAR_LIVE_THRESHOLD_V
from core.event_manager import EventManager


class MarinePowerSystem:
    def __init__(self, event_manager: EventManager | None = None):
        self.events = event_manager or EventManager()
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

        self.sync_dv = 0.0
        self.sync_df = 0.0
        self.sync_angle_deg = 0.0
        self.sync_target = self.gen2.name

        self._prev_overload = False
        self.events.info("SYS", "Marine Power System initialized.")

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

    def reset_gcb_trip(self, gen_index: int):
        cb = self.gen1_cb if gen_index == 1 else self.gen2_cb
        relay = self.gen1_relay if gen_index == 1 else self.gen2_relay
        if cb.is_tripped:
            cb.reset()
            relay.reset()
            self.events.info(cb.name, f"{cb.name} trip reset by operator.")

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
        self.events.info(cb.name, msg)
        return False, msg

    def step(self, dt: float):
        total_kw = 0.0
        total_kvar = 0.0
        for cb, feeder in self.busbar.feeders:
            if cb.is_closed:
                p, q = feeder.get_demand()
                total_kw += p
                total_kvar += q

        g1_on = self.gen1.is_running and self.gen1_cb.is_closed
        g2_on = self.gen2.is_running and self.gen2_cb.is_closed

        if g1_on and g2_on:
            bias_p = (self.gen1.governor.setpoint_hz - self.gen2.governor.setpoint_hz) / 2.4
            share1 = max(0.0, min(1.0, 0.5 + bias_p))
            p1, p2 = total_kw * share1, total_kw * (1.0 - share1)

            bias_q = (self.gen1.avr.setpoint_v - self.gen2.avr.setpoint_v) / 40.0
            share_q1 = max(0.0, min(1.0, 0.5 + bias_q))
            q1, q2 = total_kvar * share_q1, total_kvar * (1.0 - share_q1)

            self.gen1.update(p1, q1, dt)
            self.gen2.update(p2, q2, dt)

            avg_v = (self.gen1.voltage_v + self.gen2.voltage_v) * 0.5
            avg_f = (self.gen1.frequency_hz + self.gen2.frequency_hz) * 0.5
            self.gen1.voltage_v = self.gen2.voltage_v = avg_v
            self.gen1.frequency_hz = self.gen2.frequency_hz = avg_f
            self.gen2.phase_angle_deg = self.gen1.phase_angle_deg

            self.busbar.voltage_v = avg_v
            self.busbar.frequency_hz = avg_f
            self.busbar.phase_angle_deg = self.gen1.phase_angle_deg
            self.busbar.total_kw = total_kw
            self.busbar.total_kvar = total_kvar

        elif g1_on:
            self.gen1.update(total_kw, total_kvar, dt)
            self.gen2.update(0.0, 0.0, dt)
            self.busbar.voltage_v = self.gen1.voltage_v
            self.busbar.frequency_hz = self.gen1.frequency_hz
            self.busbar.phase_angle_deg = self.gen1.phase_angle_deg
            self.busbar.total_kw = total_kw
            self.busbar.total_kvar = total_kvar

        elif g2_on:
            self.gen1.update(0.0, 0.0, dt)
            self.gen2.update(total_kw, total_kvar, dt)
            self.busbar.voltage_v = self.gen2.voltage_v
            self.busbar.frequency_hz = self.gen2.frequency_hz
            self.busbar.phase_angle_deg = self.gen2.phase_angle_deg
            self.busbar.total_kw = total_kw
            self.busbar.total_kvar = total_kvar

        else:
            self.gen1.update(0.0, 0.0, dt)
            self.gen2.update(0.0, 0.0, dt)
            self.busbar.voltage_v = 0.0
            self.busbar.frequency_hz = 0.0
            self.busbar.total_kw = 0.0
            self.busbar.total_kvar = 0.0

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

        # Deteksi alarm overload busbar terhadap kapasitas generator online
        online_cap = (
            (self.gen1.rated_kw if g1_on else 0.0)
            + (self.gen2.rated_kw if g2_on else 0.0)
        )
        is_overload = online_cap > 0.0 and total_kw > (0.95 * online_cap)
        if is_overload and not self._prev_overload:
            self.events.alarm("MSB-440V", f"Busbar high load: {total_kw:.0f} / {online_cap:.0f} kW")
        elif not is_overload and self._prev_overload:
            self.events.info("MSB-440V", "Busbar load returned to normal.")
        self._prev_overload = is_overload

        # 4. Evaluasi relay proteksi (Overload & Reverse Power)
        for gen, cb, relay in (
            (self.gen1, self.gen1_cb, self.gen1_relay),
            (self.gen2, self.gen2_cb, self.gen2_relay),
        ):
            reason = relay.evaluate(gen.active_kw, gen.rated_kw, cb.is_closed, dt)
            if reason:
                cb.trip()
                self.events.trip(cb.name, f"{cb.name} TRIPPED: {reason}")