from core.components import Generator, CircuitBreaker, Busbar, Feeder, Load


class MarinePowerSystem:
    def __init__(self):
        # Dua Diesel Generator identik (500 kW, 440 V, 60 Hz)
        self.gen1 = Generator("DG-1", rated_kw=500.0, rated_v=440.0, rated_freq=60.0)
        self.gen1_cb = CircuitBreaker("GCB-1")

        self.gen2 = Generator("DG-2", rated_kw=500.0, rated_v=440.0, rated_freq=60.0)
        self.gen2_cb = CircuitBreaker("GCB-2")

        self.busbar = Busbar("MSB-440V")

        # Feeders & Loads
        self.feeder_pump = Feeder("F-PUMP", Load("Ballast Pump", rated_kw=120.0, power_factor=0.85))
        self.cb_pump = CircuitBreaker("CB-PUMP")

        self.feeder_hvac = Feeder("F-HVAC", Load("HVAC Chiller", rated_kw=90.0, power_factor=0.88))
        self.cb_hvac = CircuitBreaker("CB-HVAC")

        self.feeder_bow = Feeder("F-BOW", Load("Bow Thruster", rated_kw=220.0, power_factor=0.80))
        self.cb_bow = CircuitBreaker("CB-BOW")

        self.feeder_winch = Feeder("F-WINCH", Load("Deck Winch", rated_kw=160.0, power_factor=0.82))
        self.cb_winch = CircuitBreaker("CB-WINCH")

        self.busbar.add_feeder(self.cb_pump, self.feeder_pump)
        self.busbar.add_feeder(self.cb_hvac, self.feeder_hvac)
        self.busbar.add_feeder(self.cb_bow, self.feeder_bow)
        self.busbar.add_feeder(self.cb_winch, self.feeder_winch)

        # Status sinkronisasi terakhir (untuk indikator UI)
        self.sync_dv = 0.0
        self.sync_df = 0.0
        self.sync_angle_deg = 0.0  # -180 .. +180
        self.sync_target = "DG-2"  # Generator yang sedang disinkronkan

    def get_sync_status(self, gen: Generator) -> tuple[float, float, float, bool]:
        """Kembalikan (dV, dF, dAngle_deg [-180..180], is_safe_to_close)."""
        # Jika busbar mati -> dead bus (jarum diam di 0°)
        if self.busbar.voltage_v < 100.0:
            return 0.0, 0.0, 0.0, gen.is_running and gen.voltage_v > 300.0

        # Jika generator target belum menyala -> synchroscope tidak aktif (diam)
        if not gen.is_running:
            return 0.0, 0.0, 0.0, False

        dv = gen.voltage_v - self.busbar.voltage_v
        df = gen.frequency_hz - self.busbar.frequency_hz
        ang = self.sync_angle_deg

        # Syarat sinkronisasi standar: dV <= 20V, dF <= 0.25Hz, |angle| <= 12 deg
        is_ok = (abs(dv) <= 20.0) and (abs(df) <= 0.25) and (abs(ang) <= 12.0)
        return dv, df, ang, is_ok

    def try_close_gcb(self, gen_index: int) -> tuple[bool, str]:
        gen = self.gen1 if gen_index == 1 else self.gen2
        cb = self.gen1_cb if gen_index == 1 else self.gen2_cb

        if not gen.is_running:
            return False, f"{gen.name} belum menyala."

        if self.busbar.voltage_v < 100.0:
            cb.close()
            return True, f"{cb.name} CLOSED (Dead Bus)."

        dv, df, ang, is_ok = self.get_sync_status(gen)
        if is_ok:
            cb.close()
            return True, f"{cb.name} SYNCHRONIZED & CLOSED!"
        return False, f"SYNC FAIL! dV={dv:+.1f}V, dF={df:+.2f}Hz, Ang={ang:+.1f}°"

    def step(self, dt: float):
        # 1. Hitung total beban aktif/reaktif di busbar
        total_kw = 0.0
        total_kvar = 0.0
        for cb, feeder in self.busbar.feeders:
            if cb.is_closed:
                p, q = feeder.get_demand()
                total_kw += p
                total_kvar += q

        g1_on = self.gen1.is_running and self.gen1_cb.is_closed
        g2_on = self.gen2.is_running and self.gen2_cb.is_closed

        # 2. Distribusi beban ke generator yang terhubung ke busbar
        if g1_on and g2_on:
            # Load sharing berdasarkan selisih setpoint Governor (P) dan AVR (Q)
            bias_p = (self.gen1.governor.setpoint_hz - self.gen2.governor.setpoint_hz) / 2.4
            share1 = max(0.0, min(1.0, 0.5 + bias_p))
            p1, p2 = total_kw * share1, total_kw * (1.0 - share1)

            bias_q = (self.gen1.avr.setpoint_v - self.gen2.avr.setpoint_v) / 40.0
            share_q1 = max(0.0, min(1.0, 0.5 + bias_q))
            q1, q2 = total_kvar * share_q1, total_kvar * (1.0 - share_q1)

            self.gen1.update(p1, q1, dt)
            self.gen2.update(p2, q2, dt)

            # Busbar dikunci ke frekuensi/tegangan rata-rata tertimbang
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

        # 3. Update data synchroscope (integrasi langsung dari delta frekuensi)
        target = self.gen2 if (g1_on and not g2_on) else self.gen1
        self.sync_target = target.name

        if self.busbar.voltage_v >= 100.0 and target.is_running:
            self.sync_dv = target.voltage_v - self.busbar.voltage_v
            self.sync_df = target.frequency_hz - self.busbar.frequency_hz
            # Integrasi sudut fasa relatif: bebas aliasing pada dt=0.05s
            self.sync_angle_deg = (
                self.sync_angle_deg + self.sync_df * 360.0 * dt + 180.0
            ) % 360.0 - 180.0
        else:
            # Busbar mati atau target generator mati -> jarum diam di 0°
            self.sync_dv = 0.0
            self.sync_df = 0.0
            self.sync_angle_deg = 0.0