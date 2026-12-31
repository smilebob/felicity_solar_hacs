from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfPower
from homeassistant.helpers.update_coordinator import CoordinatorEntity

PLANT_DESCRIPTIONS: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="pvPower",
        name="Plant PV Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="gridPower",
        name="Plant Grid Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="emsPower",
        name="Plant Battery Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="emsSoc",
        name="Plant Battery SOC",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="ctPower",
        name="Plant CT Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="meterPower",
        name="Plant Meter Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="smartLoadPower",
        name="Plant Smart Load Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="genPower",
        name="Plant Generator Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    SensorEntityDescription(
        key="backupLoadPower",
        name="Plant Backup Load Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="inverterPower",
        name="Plant Inverter Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key="microInvPower",
        name="Plant Micro Inverter Power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
)


def create_plant_sensors(coordinator, plant_id: str) -> list["FelicityPlantSensor"]:
    """Create all aggregated power sensors for a discovered Felicity Solar plant."""
    return [FelicityPlantSensor(coordinator, plant_id, desc) for desc in PLANT_DESCRIPTIONS]


class FelicityPlantSensor(CoordinatorEntity, SensorEntity):
    """Sensor entity exposing plant-level aggregated power telemetry."""

    def __init__(self, coordinator, plant_id: str, description: SensorEntityDescription):
        super().__init__(coordinator)
        self.entity_description = description
        self.plant_id = str(plant_id)
        self._attr_unique_id = f"plant_{self.plant_id}_{description.key}"

        plants = getattr(coordinator, "plants", {}) or {}
        plant_entry = plants.get(self.plant_id, {})
        plant_name = plant_entry.get("plantName") or f"Felicity Plant {self.plant_id}"

        self._attr_device_info = {
            "identifiers": {("felicity_solar", f"plant_{self.plant_id}")},
            "name": plant_name,
            "manufacturer": "Felicity Solar",
            "model": "Solar Plant",
        }

    @property
    def native_value(self):
        """Return the current plant telemetry value from coordinator.plants."""
        plants = getattr(self.coordinator, "plants", {}) or {}
        plant_data = plants.get(self.plant_id, {}).get("data", {})
        return plant_data.get(self.entity_description.key)
