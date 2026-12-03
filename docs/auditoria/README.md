# Auditoría de PolyBot para el mantenedor

Revisé los 22 archivos del commit `bd76d71`, contrasté los contratos del SDK de Polymarket 1.2.2 y probé los recorridos de señal, orden y persistencia con datos ficticios. Recomiendo mantener el trading desactivado hasta que una compra se pueda identificar, conciliar y recuperar de forma fiable. La revisión encontró tres situaciones distintas que conviene resolver primero.

1. **Dos instancias pueden comprar dos veces para la misma cuenta y ronda.** Con dos conexiones al mismo archivo SQLite, ambas pasaron la comprobación previa y enviaron una compra simulada de 5. Quedaron dos órdenes y un total de 10. El caso secuencial de control sí bloqueó la segunda compra cuando la primera ya estaba guardada. Una restricción única al final del flujo llegaría tarde para impedir el segundo envío. Evidencia en `polybot/trader.py:230–252` y `polybot/database.py:44–45,83–100`.
2. **El historial puede afirmar un gasto que no ocurrió.** Para una solicitud de 5, el cliente simulado confirmó 4 shares a 0,50. El bot guardó 5 como gasto. Un acuse pendiente con ID y sin cantidades quedó como ejecutado, con 10 shares estimadas. Además, una zona horaria local inválida provocó un error después del envío y antes de guardar el ID. Repetir la llamada produjo un segundo envío y cero filas. Evidencia en `polybot/trader.py:215–258`, `polybot/database.py:90–101` y `polybot/utils.py:61–65`.
3. **La compra puede basarse en una señal vencida o inválida.** Una demora simulada de 75 segundos entre el midpoint y la decisión produjo un despacho sin releer la cotización. En otro ensayo, la lectura de saldo atravesó el fin de la ronda y el bot intentó enviar a los 901 segundos. Midpoints de 1,30 y −0,10 también generaron señales. Las pruebas acreditan qué acepta el programa y dejan abierta la frecuencia con que los servicios entregan esos datos. Evidencia en `polybot/monitor.py:72–90` y `polybot/trader.py:234–245,273–286`.

### Seguridad y funcionamiento

- **Configuración de cuenta.** Git rastrea `.env` aunque figura en `.gitignore`. Los campos sensibles revisados están vacíos. Un `TRADING_ENABLED=true` heredado por el proceso puede prevalecer sobre el `false` del archivo. El destino CLOB admite HTTP también en la ruta con autenticación. Los valores predeterminados usan HTTPS. Propongo separar explícitamente el modo de solo señales, validar el destino antes de construir el cliente y dejar únicamente la plantilla bajo control de versiones.
- **Integridad de la estrategia.** La selección admite rondas futuras, un número ajeno al precio puede quedar en caché como strike y el bot presupone que el primer token es UP. Faltan comprobaciones de identidad, apertura exacta, procedencia del precio, vigencia y correspondencia entre etiquetas y tokens.
- **Disponibilidad.** Ejecuté el punto de entrada `discover` con ocho timeouts simulados. Terminó normalmente mostrando «Sin mercados», aunque la guía lo propone como prueba de conexión. Un precio ilegible puede interrumpir `discover` y `monitor`. Cambiar de slug puede guardar «ROUND CLOSED» sin confirmación del mercado.
- **SDK y dependencias.** La preparación de la orden usa FOK por defecto mientras la publicación solicita FAK. Las versiones de dependencias están abiertas. La resolución probada en Python 3.14.7 contiene paquetes que requieren una versión posterior a 3.10, mínimo anunciado. La primera revisión consultó OSV para 52 paquetes instalados sin avisos asociados. La segunda verificó 1.806 hashes contra los manifiestos instalados de las ocho distribuciones directas.

### Criterios para aceptar una corrección

Primero reservar una intención durable por cuenta y ronda antes de enviar y conciliar cualquier resultado incierto. Después separar el importe solicitado del gasto confirmado y cubrir acuses, parciales, reinicios y fallos de escritura. Antes de operar, volver a validar ronda, token, referencia, cotización y precio máximo. Probar cada paso con dos instancias concurrentes y al menos un caso de control donde la compra se completa correctamente.

La auditoría cubrió el código y la configuración del commit, el historial alcanzable para las comprobaciones documentadas y el entorno de dependencias instalado. Las órdenes y los relojes se simularon, SQLite se ejecutó localmente y las comprobaciones de seguridad usaron datos ficticios. Quedan pendientes de validación externa la ejecución y liquidación reales, los formatos efectivos de cada proveedor, la custodia del operador y la rentabilidad.

### Material de revisión

- [Órdenes, cuentas y persistencia](revision-ordenes.md)
- [Datos, señales y modos de monitorización](revision-senales.md)
- [Seguridad, configuración y dependencias](revision-seguridad.md)

Con las dependencias del proyecto instaladas, ejecutar desde la raíz del repositorio `python -B docs/auditoria/pruebas_integracion.py`. Los cinco casos documentan lo observado en esta revisión. Dos comprueban barreras que funcionan y tres reproducen fallos. Cuando se corrija un fallo habrá que actualizar la expectativa del caso correspondiente.
