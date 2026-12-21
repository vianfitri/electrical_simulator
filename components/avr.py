class AVR:
    def __init__(self, v_nom: float = 440.0, kp: float = 0.8, ki: float = 2.0):
        self.v_nom = v_nom
        self.kp = kp
        self.ki = ki
        self.setpoint_v = v_nom
        self.integral = 0.0
        self.excitation = 0.0

    def update(self, actual_v: float, q_load_pu: float, dt: float) -> float:
        error = self.setpoint_v - actual_v
        self.integral += error * dt
        self.integral = max(0.0, min(200.0, self.integral))

        output = (self.kp * error + self.ki * self.integral) / self.v_nom + (1.0 + 0.1 * q_load_pu)
        self.excitation = max(0.0, min(1.8, output))
        return self.excitation