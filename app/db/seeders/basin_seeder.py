import uuid
import asyncio
from decimal import Decimal
from sqlalchemy import select, func

from app.db.database import async_session
from app.models.basin import Basin
from app.models.basin_polygon import BasinPolygon
from app.models.basin_parameter import BasinParameters
from app.models.basin_land_usage_relation import BasinLandUsageRelation
from app.models.basin_soil_type_relation import BasinSoilTypeRelation
from app.models.basin_land_usage import BasinLandUsage
from app.models.basin_soil_type import BasinSoilType

async def seed_basins() -> None:
    """Insert sample basins and related tables if the table is empty."""
    async with async_session() as session:
        basin_count = await session.scalar(select(func.count()).select_from(Basin))
        if basin_count == 0:
            basins_data = [
                {
                    "name": "DAS Plumbon",
                    "description": "Basin in Kota Semarang, River: Sungai Plumbon",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Plumbon",
                    "riverLength": 18.5,
                    "centerLatitude": -7.005,
                    "centerLongitude": 110.335,
                    "area": 20360000.0,
                    "avgElevation": 150.0,
                    "slopePercent": 12.5,
                    "polygons": [
                        {
                            "latitude": -6.96,
                            "longitude": 110.34
                        },
                        {
                            "latitude": -6.98,
                            "longitude": 110.33
                        },
                        {
                            "latitude": -7.02,
                            "longitude": 110.32
                        },
                        {
                            "latitude": -7.04,
                            "longitude": 110.325
                        },
                        {
                            "latitude": -7.05,
                            "longitude": 110.34
                        },
                        {
                            "latitude": -7.03,
                            "longitude": 110.35
                        },
                        {
                            "latitude": -6.99,
                            "longitude": 110.345
                        },
                        {
                            "latitude": -6.96,
                            "longitude": 110.34
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Alluvial",
                            "percentage": 0.5
                        },
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.3
                        },
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.2
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.4
                        },
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.3
                        },
                        {
                            "landUsageName": "Plantation",
                            "percentage": 0.2
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.1
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.45,
                        "runoffCoefficient": 0.55,
                        "soilMoistureCapacity": 200.0,
                        "baseflowFactor": 0.4,
                        "exposedSurfaceFactor": 0.3,
                        "soilHeatFluxDensity": 0.1,
                        "shortcutConstant": 0.05,
                        "correctionFactor": 1.1,
                        "aerodynamicRoughnessMultiplier": 1.2,
                        "staticBuoyancyConstant": 0.03,
                        "windSensitivityScalingFactor": 1.5,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.23
                    },
                    "status": "active"
                },
                {
                    "name": "DAS Bringin",
                    "description": "Basin in Kota Semarang, River: Sungai Bringin",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Bringin",
                    "riverLength": 16.2,
                    "centerLatitude": -7.01,
                    "centerLongitude": 110.315,
                    "area": 33841000.0,
                    "avgElevation": 180.0,
                    "slopePercent": 15.0,
                    "polygons": [
                        {
                            "latitude": -6.965,
                            "longitude": 110.32
                        },
                        {
                            "latitude": -6.98,
                            "longitude": 110.31
                        },
                        {
                            "latitude": -7.01,
                            "longitude": 110.3
                        },
                        {
                            "latitude": -7.04,
                            "longitude": 110.305
                        },
                        {
                            "latitude": -7.055,
                            "longitude": 110.32
                        },
                        {
                            "latitude": -7.025,
                            "longitude": 110.33
                        },
                        {
                            "latitude": -6.99,
                            "longitude": 110.325
                        },
                        {
                            "latitude": -6.965,
                            "longitude": 110.32
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.6
                        },
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.4
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.5
                        },
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.2
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.3
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.35,
                        "runoffCoefficient": 0.65,
                        "soilMoistureCapacity": 150.0,
                        "baseflowFactor": 0.3,
                        "exposedSurfaceFactor": 0.4,
                        "soilHeatFluxDensity": 0.12,
                        "shortcutConstant": 0.06,
                        "correctionFactor": 1.15,
                        "aerodynamicRoughnessMultiplier": 1.1,
                        "staticBuoyancyConstant": 0.04,
                        "windSensitivityScalingFactor": 1.6,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.2
                    },
                    "status": "active"
                },
                {
                    "name": "Embung Ngadirgo",
                    "description": "Basin in Kota Semarang, River: Saluran Ngadirgo",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Saluran Ngadirgo",
                    "riverLength": 3.5,
                    "centerLatitude": -7.035,
                    "centerLongitude": 110.315,
                    "area": 890000.0,
                    "avgElevation": 120.0,
                    "slopePercent": 8.0,
                    "polygons": [
                        {
                            "latitude": -7.03,
                            "longitude": 110.315
                        },
                        {
                            "latitude": -7.035,
                            "longitude": 110.31
                        },
                        {
                            "latitude": -7.04,
                            "longitude": 110.312
                        },
                        {
                            "latitude": -7.042,
                            "longitude": 110.318
                        },
                        {
                            "latitude": -7.035,
                            "longitude": 110.32
                        },
                        {
                            "latitude": -7.03,
                            "longitude": 110.315
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Alluvial",
                            "percentage": 0.7
                        },
                        {
                            "soilTypeName": "Silt",
                            "percentage": 0.3
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.4
                        },
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.3
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.2
                        },
                        {
                            "landUsageName": "Water Body",
                            "percentage": 0.1
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.6,
                        "runoffCoefficient": 0.4,
                        "soilMoistureCapacity": 250.0,
                        "baseflowFactor": 0.6,
                        "exposedSurfaceFactor": 0.2,
                        "soilHeatFluxDensity": 0.08,
                        "shortcutConstant": 0.04,
                        "correctionFactor": 1.05,
                        "aerodynamicRoughnessMultiplier": 1.3,
                        "staticBuoyancyConstant": 0.02,
                        "windSensitivityScalingFactor": 1.4,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.18
                    },
                    "status": "active"
                },
                {
                    "name": "STA Mangkang Waduk",
                    "description": "Basin in Kota Semarang, River: Sungai Mangkang",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Mangkang",
                    "riverLength": 12.0,
                    "centerLatitude": -6.975,
                    "centerLongitude": 110.295,
                    "area": 2320000.0,
                    "avgElevation": 110.0,
                    "slopePercent": 10.5,
                    "polygons": [
                        {
                            "latitude": -6.97,
                            "longitude": 110.298
                        },
                        {
                            "latitude": -6.975,
                            "longitude": 110.29
                        },
                        {
                            "latitude": -6.98,
                            "longitude": 110.285
                        },
                        {
                            "latitude": -6.985,
                            "longitude": 110.29
                        },
                        {
                            "latitude": -6.99,
                            "longitude": 110.295
                        },
                        {
                            "latitude": -6.985,
                            "longitude": 110.3
                        },
                        {
                            "latitude": -6.975,
                            "longitude": 110.302
                        },
                        {
                            "latitude": -6.97,
                            "longitude": 110.298
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.5
                        },
                        {
                            "soilTypeName": "Alluvial",
                            "percentage": 0.3
                        },
                        {
                            "soilTypeName": "Silt",
                            "percentage": 0.2
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.6
                        },
                        {
                            "landUsageName": "Plantation",
                            "percentage": 0.2
                        },
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.2
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.3,
                        "runoffCoefficient": 0.7,
                        "soilMoistureCapacity": 180.0,
                        "baseflowFactor": 0.35,
                        "exposedSurfaceFactor": 0.5,
                        "soilHeatFluxDensity": 0.15,
                        "shortcutConstant": 0.07,
                        "correctionFactor": 1.2,
                        "aerodynamicRoughnessMultiplier": 1.05,
                        "staticBuoyancyConstant": 0.05,
                        "windSensitivityScalingFactor": 1.7,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.15
                    },
                    "status": "active"
                },
                {
                    "name": "STA Sigotek",
                    "description": "Basin in Kota Semarang, River: Sungai Sigotek",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Sigotek",
                    "riverLength": 9.8,
                    "centerLatitude": -7.055,
                    "centerLongitude": 110.355,
                    "area": 4430000.0,
                    "avgElevation": 165.0,
                    "slopePercent": 14.0,
                    "polygons": [
                        {
                            "latitude": -7.05,
                            "longitude": 110.355
                        },
                        {
                            "latitude": -7.055,
                            "longitude": 110.345
                        },
                        {
                            "latitude": -7.065,
                            "longitude": 110.34
                        },
                        {
                            "latitude": -7.07,
                            "longitude": 110.35
                        },
                        {
                            "latitude": -7.075,
                            "longitude": 110.36
                        },
                        {
                            "latitude": -7.06,
                            "longitude": 110.365
                        },
                        {
                            "latitude": -7.05,
                            "longitude": 110.355
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.5
                        },
                        {
                            "soilTypeName": "Loam",
                            "percentage": 0.5
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Forest",
                            "percentage": 0.4
                        },
                        {
                            "landUsageName": "Plantation",
                            "percentage": 0.4
                        },
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.2
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.55,
                        "runoffCoefficient": 0.45,
                        "soilMoistureCapacity": 220.0,
                        "baseflowFactor": 0.5,
                        "exposedSurfaceFactor": 0.25,
                        "soilHeatFluxDensity": 0.09,
                        "shortcutConstant": 0.03,
                        "correctionFactor": 1.0,
                        "aerodynamicRoughnessMultiplier": 1.4,
                        "staticBuoyancyConstant": 0.01,
                        "windSensitivityScalingFactor": 1.3,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.22
                    },
                    "status": "active"
                }
            ]
            
            db_land_usages = (await session.scalars(select(BasinLandUsage))).all()
            db_soil_types = (await session.scalars(select(BasinSoilType))).all()

            if len(db_land_usages) < 1 or len(db_soil_types) < 1:
                print("Error: Not enough land usages or soil types found. Please run their seeders first.")
                return

            lu_lookup = {lu.name: lu.uid for lu in db_land_usages}
            st_lookup = {st.name: st.uid for st in db_soil_types}

            basins = []
            polygons = []
            parameters = []
            land_usages = []
            soil_types = []

            for item in basins_data:
                basin_uid = uuid.uuid7()
                basin = Basin(
                    uid = basin_uid,
                    name = item["name"],
                    description = item["description"],
                    country = item["country"],
                    region = item["region"],
                    river_name = item["riverName"],
                    river_length = Decimal(str(item["riverLength"])),
                    center_latitude = Decimal(str(item["centerLatitude"])),
                    center_longitude = Decimal(str(item["centerLongitude"])),
                    area_in_m2 = Decimal(str(item["area"])),
                    avg_elevation_in_m = Decimal(str(item["avgElevation"])),
                    slope_percentage = Decimal(str(item["slopePercent"])),
                    status = item["status"]
                )
                basins.append(basin)

                polygons.append(BasinPolygon(
                    uid = uuid.uuid7(),
                    basin_uid = basin_uid,
                    polygon_geojson = [[str(p["latitude"]), str(p["longitude"])] for p in item["polygons"]]
                ))

                params = item["baseParameters"]
                parameters.append(BasinParameters(
                    uid = uuid.uuid7(),
                    basin_uid = basin_uid,
                    soil_moisture_capacity_in_mm = Decimal(str(params["soilMoistureCapacity"])),
                    infiltration_coefficient = Decimal(str(params["infiltrationCoefficient"])),
                    exposed_surface_factor = Decimal(str(params["exposedSurfaceFactor"])),
                    runoff_coefficient = Decimal(str(params["runoffCoefficient"])),
                    baseflow_factor = Decimal(str(params["baseflowFactor"])),
                    soil_heat_flux_density = Decimal(str(params.get("soilHeatFluxDensity", "0.00"))),
                    shortcut_constant = Decimal(str(params.get("shortcutConstant", "0.66"))),
                    correction_factor = Decimal(str(params.get("correctionFactor", "1.00"))),
                    aerodynamic_roughness_multiplier = Decimal(str(params.get("aerodynamicRoughnessMultiplier", "1.00"))),
                    static_buoyancy_constant = Decimal(str(params.get("staticBuoyancyConstant", "9.00"))),
                    wind_sensitivity_scaling_factor = Decimal(str(params.get("windSensitivityScalingFactor", "0.34"))),
                    angstrom_regression_constant = Decimal(str(params.get("angstromRegressionConstant", "0.25"))),
                    albedo = Decimal(str(params.get("albedo", "0.23")))
                ))

                for lu in item["landUsages"]:
                    lu_uid = lu_lookup.get(lu["landUsageName"])
                    if not lu_uid:
                        print(f"Error: Land usage '{lu['landUsageName']}' not found in database.")
                        return
                    land_usages.append(BasinLandUsageRelation(
                        basin_uid = basin_uid,
                        land_usage_uid = lu_uid,
                        percentage = Decimal(str(lu["percentage"]))
                    ))

                for st in item["soilTypes"]:
                    st_uid = st_lookup.get(st["soilTypeName"])
                    if not st_uid:
                        print(f"Error: Soil type '{st['soilTypeName']}' not found in database.")
                        return
                    soil_types.append(BasinSoilTypeRelation(
                        basin_uid = basin_uid,
                        soil_type_uid = st_uid,
                        percentage = Decimal(str(st["percentage"]))
                    ))

            session.add_all(basins)
            session.add_all(polygons)
            session.add_all(parameters)
            session.add_all(land_usages)
            session.add_all(soil_types)
            
            await session.commit()
            print("Basins and related tables seeded successfully.")
        else:
            print("Basins already exist. Skipping seeding.")

if __name__ == "__main__":
    asyncio.run(seed_basins())
