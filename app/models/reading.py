class Reading:
    def __init__(self, pollen, dust, humidity, temperature, risk_level, user_id=None):
        self.pollen = pollen
        self.dust = dust
        self.humidity = humidity
        self.temperature = temperature
        self.risk_level = risk_level
        self.user_id = user_id
