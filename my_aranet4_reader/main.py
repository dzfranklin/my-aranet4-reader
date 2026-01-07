import time
import os
import asyncio

import prometheus_client
from prometheus_client import Gauge
from aranet4.client import Aranet4
from influxdb_client_3 import InfluxDBClient3

DEVICE_MAC = "C9:3B:EC:53:D7:B9"
LOC = "balcarres_entryway"
METRICS_PORT = 8001

INFLUX_HOST = os.environ.get("INFLUX_HOST")
INFLUX_ORG = os.environ.get("INFLUX_ORG")
INFLUX_TOKEN = os.environ.get("INFLUX_TOKEN")
INFLUX_DATABASE = os.environ.get("INFLUX_DATABASE")

TEMP_GAUGE = Gauge("temperature_c", "Temperature in degrees celsius", ["location"]) 
HUMIDITY_GAUGE = Gauge("relative_humidity_pct", "Relative humidity as percentage", ["location"])
PRESSURE_GAUGE = Gauge("pressure_hpa", "Pressure in hPa", ["location"])
CO2_GAUGE = Gauge("co2_ppm", "CO2 in ppm", ["location"])
ARANET4_BATTERY_GAUGE = Gauge("aranet4_battery_pct", "Device battery level", ["location"])

influx = None

def main():
    asyncio.run(_main())

async def _main():
    if INFLUX_DATABASE is None:
        print("Disabling influx as environment variable INFLUX_DATABASE not set")
    else:
        influx = InfluxDBClient3(
                host=INFLUX_HOST,
                org=INFLUX_ORG,
                token=INFLUX_TOKEN,
                database=INFLUX_DATABASE)

    print(f"Serving metrics on :{METRICS_PORT}")
    prometheus_client.start_http_server(METRICS_PORT)

    monitor = Aranet4(address=DEVICE_MAC)

    while True:
        read_start = time.perf_counter()
        await monitor.connect()
        readings = await monitor.current_readings(details=True)
        await monitor.device.disconnect()
        read_dur = time.perf_counter() - read_start

        TEMP_GAUGE.labels(location=LOC).set(readings.temperature)
        HUMIDITY_GAUGE.labels(location=LOC).set(readings.humidity)
        PRESSURE_GAUGE.labels(location=LOC).set(readings.pressure)
        CO2_GAUGE.labels(location=LOC).set(readings.co2)
        ARANET4_BATTERY_GAUGE.labels(location=LOC).set(readings.battery)

        if influx is not None:
            influx.write(f"aranet4,loc=entryway temperature_c={readings.temperature},humidity_pct={readings.humidity},pressure_hpa={readings.pressure},co2_ppm={readings.co2},aranet4_battery_pct={readings.battery} {time.time_ns()}")

        secs_until_next = readings.interval - readings.ago + 1
        time.sleep(secs_until_next)
