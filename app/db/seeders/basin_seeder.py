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
                    "name": "Upper Citarum Basin",
                    "description": "Sample watershed representing mixed urban and agricultural catchment.",
                    "country": "Indonesia",
                    "region": "West Java",
                    "riverName": "Citarum River",
                    "riverLength": 297.0,
                    "centerLatitude": -6.9147,
                    "centerLongitude": 107.6098,
                    "area": 1820.5,
                    "avgElevation": 725,
                    "slopePercent": 12.8,
                    "polygons": [
                        {
                            "latitude": -6.85,
                            "longitude": 107.50
                        },
                        {
                            "latitude": -6.85,
                            "longitude": 107.72
                        },
                        {
                            "latitude": -6.98,
                            "longitude": 107.72
                        },
                        {
                            "latitude": -6.98,
                            "longitude": 107.50
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.40
                        },
                        {
                            "soilTypeName": "Sand",
                            "percentage": 0.30
                        },
                        {
                            "soilTypeName": "Silt",
                            "percentage": 0.20
                        },
                        {
                            "soilTypeName": "Loam",
                            "percentage": 0.10
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.30
                        },
                        {
                            "landUsageName": "Plantation",
                            "percentage": 0.35
                        },
                        {
                            "landUsageName": "Forest",
                            "percentage": 0.20
                        },
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.15
                        }
                    ],
                    "baseParameters": {
                    "infiltrationCoefficient": 0.62,
                    "runoffCoefficient": 0.41,
                    "soilMoistureCapacity": 185,
                    "baseflowFactor": 0.36,
                    "exposedSurfaceFactor": 0.22
                    },
                    "status": "active"
                },
                {
                    "name": "Brantas Highland Catchment",
                    "description": "Mountainous basin dominated by forest and plantations.",
                    "country": "Indonesia",
                    "region": "East Java",
                    "riverName": "Brantas River",
                    "riverLength": 320.0,
                    "centerLatitude": -7.9797,
                    "centerLongitude": 112.6304,
                    "area": 1265.7,
                    "avgElevation": 980,
                    "slopePercent": 18.4,
                    "polygons": [
                    {
                        "latitude": -7.90,
                        "longitude": 112.55
                    },
                    {
                        "latitude": -7.90,
                        "longitude": 112.75
                    },
                    {
                        "latitude": -8.05,
                        "longitude": 112.75
                    },
                    {
                        "latitude": -8.05,
                        "longitude": 112.55
                    }
                    ],
                    "soilTypes": [
                    {
                        "soilTypeName": "Peat",
                        "percentage": 0.35
                    },
                    {
                        "soilTypeName": "Alluvial",
                        "percentage": 0.25
                    },
                    {
                        "soilTypeName": "Laterite",
                        "percentage": 0.25
                    },
                    {
                        "soilTypeName": "Clay",
                        "percentage": 0.15
                    }
                    ],
                    "landUsages": [
                    {
                        "landUsageName": "Forest",
                        "percentage": 0.50
                    },
                    {
                        "landUsageName": "Plantation",
                        "percentage": 0.25
                    },
                    {
                        "landUsageName": "Water Body",
                        "percentage": 0.15
                    },
                    {
                        "landUsageName": "Urban",
                        "percentage": 0.10
                    }
                    ],
                    "baseParameters": {
                    "infiltrationCoefficient": 0.74,
                    "runoffCoefficient": 0.28,
                    "soilMoistureCapacity": 245,
                    "baseflowFactor": 0.48,
                    "exposedSurfaceFactor": 0.11
                    },
                    "status": "active"
                },
                {
                    "name": "Bengawan Solo Middle Basin",
                    "description": "Large agricultural watershed with low gradient.",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Bengawan Solo",
                    "riverLength": 600.0,
                    "centerLatitude": -7.5686,
                    "centerLongitude": 110.8295,
                    "area": 3850.2,
                    "avgElevation": 235,
                    "slopePercent": 4.9,
                    "polygons": [
                    {
                        "latitude": -7.48,
                        "longitude": 110.70
                    },
                    {
                        "latitude": -7.48,
                        "longitude": 110.95
                    },
                    {
                        "latitude": -7.67,
                        "longitude": 110.95
                    },
                    {
                        "latitude": -7.67,
                        "longitude": 110.70
                    }
                    ],
                    "soilTypes": [
                    {
                        "soilTypeName": "Alluvial",
                        "percentage": 0.45
                    },
                    {
                        "soilTypeName": "Silt",
                        "percentage": 0.25
                    },
                    {
                        "soilTypeName": "Clay",
                        "percentage": 0.20
                    },
                    {
                        "soilTypeName": "Sand",
                        "percentage": 0.10
                    }
                    ],
                    "landUsages": [
                    {
                        "landUsageName": "Rice Fields",
                        "percentage": 0.55
                    },
                    {
                        "landUsageName": "Plantation",
                        "percentage": 0.20
                    },
                    {
                        "landUsageName": "Urban",
                        "percentage": 0.15
                    },
                    {
                        "landUsageName": "Water Body",
                        "percentage": 0.10
                    }
                    ],
                    "baseParameters": {
                    "infiltrationCoefficient": 0.58,
                    "runoffCoefficient": 0.46,
                    "soilMoistureCapacity": 160,
                    "baseflowFactor": 0.29,
                    "exposedSurfaceFactor": 0.26
                    },
                    "status": "draft"
                },
                {
                    "name": "Kapuas Upper Watershed",
                    "description": "Humid tropical forest watershed with extensive river network.",
                    "country": "Indonesia",
                    "region": "West Kalimantan",
                    "riverName": "Kapuas River",
                    "riverLength": 1143.0,
                    "centerLatitude": 0.1322,
                    "centerLongitude": 111.0965,
                    "area": 7215.4,
                    "avgElevation": 420,
                    "slopePercent": 7.6,
                    "polygons": [
                    {
                        "latitude": 0.20,
                        "longitude": 111.00
                    },
                    {
                        "latitude": 0.20,
                        "longitude": 111.20
                    },
                    {
                        "latitude": 0.05,
                        "longitude": 111.20
                    },
                    {
                        "latitude": 0.05,
                        "longitude": 111.00
                    }
                    ],
                    "soilTypes": [
                    {
                        "soilTypeName": "Peat",
                        "percentage": 0.40
                    },
                    {
                        "soilTypeName": "Alluvial",
                        "percentage": 0.30
                    },
                    {
                        "soilTypeName": "Laterite",
                        "percentage": 0.20
                    },
                    {
                        "soilTypeName": "Clay",
                        "percentage": 0.10
                    }
                    ],
                    "landUsages": [
                    {
                        "landUsageName": "Forest",
                        "percentage": 0.65
                    },
                    {
                        "landUsageName": "Water Body",
                        "percentage": 0.15
                    },
                    {
                        "landUsageName": "Plantation",
                        "percentage": 0.15
                    },
                    {
                        "landUsageName": "Urban",
                        "percentage": 0.05
                    }
                    ],
                    "baseParameters": {
                    "infiltrationCoefficient": 0.79,
                    "runoffCoefficient": 0.21,
                    "soilMoistureCapacity": 285,
                    "baseflowFactor": 0.57,
                    "exposedSurfaceFactor": 0.08
                    },
                    "status": "inactive"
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
                    polygon_geojson = [[p["longitude"], p["latitude"]] for p in item["polygons"]]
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
                    soil_heat_flux_density = Decimal("0.00"),
                    shortcut_constant = Decimal("0.66"),
                    correction_factor = Decimal("1.00"),
                    aerodynamic_roughness_multiplier = Decimal("1.00"),
                    static_buoyancy_constant = Decimal("9.00"),
                    wind_sensitivity_scaling_factor = Decimal("0.34"),
                    angstrom_regression_constant = Decimal("0.25"),
                    albedo = Decimal("0.23")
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
