class Governor:
    def __init__(self, f_nom: float = 60.0, droop: float = 0.04, kp: float = 15.0, ki: float = 8.0):
        self.f_nom = f_nom
        self.droop = droop
        self.kp = kp
        self.ki = ki
        self.setpoint_hz = f_nom
        self.integral = 0.0
        self.throttle = 0.0

    def update(self, actual_freq: float, p_load_pu: float, dt: float) -> float:
        f_ref = self.setpoint_hz - (self.droop * self.f_nom * p_load_pu)
        error = f_ref - actual_freq
        self.integral += error * dt
        self.integral = max(-0.5, min(1.5 / max(self.ki, 0.01), self.integral))

        output = self.kp * error + self.ki * self.integral + p_load_pu
        self.throttle = max(0.0, min(1.2, output))
        return self.throttle