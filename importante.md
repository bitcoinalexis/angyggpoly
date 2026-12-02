1° Deberas crear tu cuenta de polymarket si eres nuevo y habilitar al iniciar sesión en polymarket los permisos para empezar a operar. 

Importante en el archivo:
AngyggpolyGIthub\polybot\config.py

viene lo siguiente , las horas estan en horario CDMX, utiliza un conversor de horas de localidad para configurar las horas donde el bot no debe operar.
BLOCKED_TRADING_WINDOWS = _windows(
    "BLOCKED_TRADING_WINDOWS",
    "09:30-09:45,10:00-10:15,13:00-13:15,15:45-16:00,20:15-20:30,00:00-00:15",
)
