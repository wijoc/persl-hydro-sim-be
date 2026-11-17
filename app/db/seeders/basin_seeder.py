import uuid
import asyncio
from decimal import Decimal
from sqlalchemy import select, func

from app.db.seeders.access_seeder import default_organization_session
from app.models.basin import Basin
from app.models.basin_polygon import BasinPolygon
from app.models.basin_parameter import BasinParameters
from app.models.basin_land_usage_relation import BasinLandUsageRelation
from app.models.basin_soil_type_relation import BasinSoilTypeRelation
from app.models.basin_land_usage import BasinLandUsage
from app.models.basin_soil_type import BasinSoilType

async def seed_basins() -> None:
    """Insert sample basins and related tables if the table is empty."""
    async with default_organization_session() as session:
        basin_count = await session.scalar(select(func.count()).select_from(Basin))
        if basin_count == 0:
            basins_data = [
                {
                    "name": "DAS Plumbon",
                    "description": "Basin in Kota Semarang, River: Sungai Plumbon",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Plumbon",
                    "riverLength": 19.97,
                    "centerLatitude": -7.023,
                    "centerLongitude": 110.30253,
                    "area": 27516000.0,
                    "avgElevation": 162.6,
                    "slopePercent": 10.7,
                    "polygons": [
                        {
                            "latitude": -6.95847,
                            "longitude": 110.30292
                        },
                        {
                            "latitude": -6.96097,
                            "longitude": 110.30181
                        },
                        {
                            "latitude": -6.96431,
                            "longitude": 110.30181
                        },
                        {
                            "latitude": -6.96458,
                            "longitude": 110.30069
                        },
                        {
                            "latitude": -6.96542,
                            "longitude": 110.30069
                        },
                        {
                            "latitude": -6.96681,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.96958,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.96986,
                            "longitude": 110.29792
                        },
                        {
                            "latitude": -6.97097,
                            "longitude": 110.29819
                        },
                        {
                            "latitude": -6.97125,
                            "longitude": 110.29569
                        },
                        {
                            "latitude": -6.97069,
                            "longitude": 110.29569
                        },
                        {
                            "latitude": -6.97069,
                            "longitude": 110.29431
                        },
                        {
                            "latitude": -6.97125,
                            "longitude": 110.29347
                        },
                        {
                            "latitude": -6.97042,
                            "longitude": 110.29347
                        },
                        {
                            "latitude": -6.97042,
                            "longitude": 110.29208
                        },
                        {
                            "latitude": -6.96875,
                            "longitude": 110.29153
                        },
                        {
                            "latitude": -6.96903,
                            "longitude": 110.28986
                        },
                        {
                            "latitude": -6.96819,
                            "longitude": 110.28819
                        },
                        {
                            "latitude": -6.97181,
                            "longitude": 110.28569
                        },
                        {
                            "latitude": -6.97153,
                            "longitude": 110.28236
                        },
                        {
                            "latitude": -6.97292,
                            "longitude": 110.28292
                        },
                        {
                            "latitude": -6.97708,
                            "longitude": 110.28292
                        },
                        {
                            "latitude": -6.97903,
                            "longitude": 110.28125
                        },
                        {
                            "latitude": -6.98208,
                            "longitude": 110.28181
                        },
                        {
                            "latitude": -6.98236,
                            "longitude": 110.28125
                        },
                        {
                            "latitude": -6.98153,
                            "longitude": 110.28097
                        },
                        {
                            "latitude": -6.98153,
                            "longitude": 110.27958
                        },
                        {
                            "latitude": -6.98236,
                            "longitude": 110.27903
                        },
                        {
                            "latitude": -6.98181,
                            "longitude": 110.27708
                        },
                        {
                            "latitude": -6.98542,
                            "longitude": 110.27542
                        },
                        {
                            "latitude": -6.98681,
                            "longitude": 110.27542
                        },
                        {
                            "latitude": -6.98708,
                            "longitude": 110.27264
                        },
                        {
                            "latitude": -6.98958,
                            "longitude": 110.27264
                        },
                        {
                            "latitude": -6.99014,
                            "longitude": 110.27097
                        },
                        {
                            "latitude": -6.99153,
                            "longitude": 110.27097
                        },
                        {
                            "latitude": -6.99181,
                            "longitude": 110.27153
                        },
                        {
                            "latitude": -6.99347,
                            "longitude": 110.27125
                        },
                        {
                            "latitude": -6.99375,
                            "longitude": 110.27264
                        },
                        {
                            "latitude": -6.99458,
                            "longitude": 110.27319
                        },
                        {
                            "latitude": -6.99764,
                            "longitude": 110.27347
                        },
                        {
                            "latitude": -6.99931,
                            "longitude": 110.27486
                        },
                        {
                            "latitude": -7.00014,
                            "longitude": 110.27486
                        },
                        {
                            "latitude": -6.99903,
                            "longitude": 110.27986
                        },
                        {
                            "latitude": -6.99931,
                            "longitude": 110.28125
                        },
                        {
                            "latitude": -7.00181,
                            "longitude": 110.28153
                        },
                        {
                            "latitude": -7.00292,
                            "longitude": 110.28236
                        },
                        {
                            "latitude": -7.00292,
                            "longitude": 110.28319
                        },
                        {
                            "latitude": -7.00653,
                            "longitude": 110.28403
                        },
                        {
                            "latitude": -7.00736,
                            "longitude": 110.28625
                        },
                        {
                            "latitude": -7.00903,
                            "longitude": 110.28681
                        },
                        {
                            "latitude": -7.00903,
                            "longitude": 110.28764
                        },
                        {
                            "latitude": -7.01153,
                            "longitude": 110.29014
                        },
                        {
                            "latitude": -7.01153,
                            "longitude": 110.29097
                        },
                        {
                            "latitude": -7.00986,
                            "longitude": 110.29208
                        },
                        {
                            "latitude": -7.00958,
                            "longitude": 110.29319
                        },
                        {
                            "latitude": -7.01014,
                            "longitude": 110.29375
                        },
                        {
                            "latitude": -7.01153,
                            "longitude": 110.29264
                        },
                        {
                            "latitude": -7.01292,
                            "longitude": 110.29292
                        },
                        {
                            "latitude": -7.01347,
                            "longitude": 110.29375
                        },
                        {
                            "latitude": -7.01653,
                            "longitude": 110.29347
                        },
                        {
                            "latitude": -7.01653,
                            "longitude": 110.29403
                        },
                        {
                            "latitude": -7.02014,
                            "longitude": 110.29292
                        },
                        {
                            "latitude": -7.02153,
                            "longitude": 110.29458
                        },
                        {
                            "latitude": -7.02347,
                            "longitude": 110.29542
                        },
                        {
                            "latitude": -7.02347,
                            "longitude": 110.29653
                        },
                        {
                            "latitude": -7.02569,
                            "longitude": 110.29819
                        },
                        {
                            "latitude": -7.02597,
                            "longitude": 110.29931
                        },
                        {
                            "latitude": -7.02903,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -7.02931,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -7.03069,
                            "longitude": 110.30042
                        },
                        {
                            "latitude": -7.03458,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -7.04014,
                            "longitude": 110.30014
                        },
                        {
                            "latitude": -7.04097,
                            "longitude": 110.29792
                        },
                        {
                            "latitude": -7.04347,
                            "longitude": 110.29819
                        },
                        {
                            "latitude": -7.04431,
                            "longitude": 110.29764
                        },
                        {
                            "latitude": -7.04569,
                            "longitude": 110.29847
                        },
                        {
                            "latitude": -7.04736,
                            "longitude": 110.29847
                        },
                        {
                            "latitude": -7.04764,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -7.04958,
                            "longitude": 110.29847
                        },
                        {
                            "latitude": -7.05153,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -7.05236,
                            "longitude": 110.29736
                        },
                        {
                            "latitude": -7.05208,
                            "longitude": 110.29625
                        },
                        {
                            "latitude": -7.05403,
                            "longitude": 110.29625
                        },
                        {
                            "latitude": -7.05458,
                            "longitude": 110.29569
                        },
                        {
                            "latitude": -7.05514,
                            "longitude": 110.29653
                        },
                        {
                            "latitude": -7.05847,
                            "longitude": 110.29819
                        },
                        {
                            "latitude": -7.05819,
                            "longitude": 110.30097
                        },
                        {
                            "latitude": -7.06042,
                            "longitude": 110.30181
                        },
                        {
                            "latitude": -7.06042,
                            "longitude": 110.30264
                        },
                        {
                            "latitude": -7.06208,
                            "longitude": 110.30264
                        },
                        {
                            "latitude": -7.06264,
                            "longitude": 110.30375
                        },
                        {
                            "latitude": -7.06514,
                            "longitude": 110.30458
                        },
                        {
                            "latitude": -7.06514,
                            "longitude": 110.30514
                        },
                        {
                            "latitude": -7.06708,
                            "longitude": 110.30542
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.30681
                        },
                        {
                            "latitude": -7.06931,
                            "longitude": 110.30681
                        },
                        {
                            "latitude": -7.07153,
                            "longitude": 110.31069
                        },
                        {
                            "latitude": -7.07486,
                            "longitude": 110.31097
                        },
                        {
                            "latitude": -7.07514,
                            "longitude": 110.31292
                        },
                        {
                            "latitude": -7.07458,
                            "longitude": 110.31319
                        },
                        {
                            "latitude": -7.07431,
                            "longitude": 110.31486
                        },
                        {
                            "latitude": -7.07542,
                            "longitude": 110.31542
                        },
                        {
                            "latitude": -7.07542,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -7.07458,
                            "longitude": 110.31958
                        },
                        {
                            "latitude": -7.07236,
                            "longitude": 110.32264
                        },
                        {
                            "latitude": -7.07264,
                            "longitude": 110.32403
                        },
                        {
                            "latitude": -7.07181,
                            "longitude": 110.32542
                        },
                        {
                            "latitude": -7.07264,
                            "longitude": 110.32792
                        },
                        {
                            "latitude": -7.06986,
                            "longitude": 110.32792
                        },
                        {
                            "latitude": -7.06958,
                            "longitude": 110.32736
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.32736
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.32625
                        },
                        {
                            "latitude": -7.06542,
                            "longitude": 110.32625
                        },
                        {
                            "latitude": -7.06458,
                            "longitude": 110.32569
                        },
                        {
                            "latitude": -7.06431,
                            "longitude": 110.32431
                        },
                        {
                            "latitude": -7.06097,
                            "longitude": 110.32458
                        },
                        {
                            "latitude": -7.06042,
                            "longitude": 110.32597
                        },
                        {
                            "latitude": -7.05958,
                            "longitude": 110.32514
                        },
                        {
                            "latitude": -7.05819,
                            "longitude": 110.32569
                        },
                        {
                            "latitude": -7.05653,
                            "longitude": 110.32458
                        },
                        {
                            "latitude": -7.05569,
                            "longitude": 110.32486
                        },
                        {
                            "latitude": -7.05542,
                            "longitude": 110.32681
                        },
                        {
                            "latitude": -7.05236,
                            "longitude": 110.32764
                        },
                        {
                            "latitude": -7.04986,
                            "longitude": 110.32319
                        },
                        {
                            "latitude": -7.04986,
                            "longitude": 110.32208
                        },
                        {
                            "latitude": -7.04875,
                            "longitude": 110.32097
                        },
                        {
                            "latitude": -7.04625,
                            "longitude": 110.32264
                        },
                        {
                            "latitude": -7.04486,
                            "longitude": 110.32236
                        },
                        {
                            "latitude": -7.04431,
                            "longitude": 110.32292
                        },
                        {
                            "latitude": -7.04431,
                            "longitude": 110.32542
                        },
                        {
                            "latitude": -7.04292,
                            "longitude": 110.32681
                        },
                        {
                            "latitude": -7.04125,
                            "longitude": 110.32347
                        },
                        {
                            "latitude": -7.04153,
                            "longitude": 110.32236
                        },
                        {
                            "latitude": -7.03681,
                            "longitude": 110.32125
                        },
                        {
                            "latitude": -7.03514,
                            "longitude": 110.31958
                        },
                        {
                            "latitude": -7.03153,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02931,
                            "longitude": 110.31875
                        },
                        {
                            "latitude": -7.02819,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02653,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02569,
                            "longitude": 110.31931
                        },
                        {
                            "latitude": -7.02542,
                            "longitude": 110.32042
                        },
                        {
                            "latitude": -7.02236,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02125,
                            "longitude": 110.32097
                        },
                        {
                            "latitude": -7.02014,
                            "longitude": 110.31986
                        },
                        {
                            "latitude": -7.02042,
                            "longitude": 110.31847
                        },
                        {
                            "latitude": -7.01875,
                            "longitude": 110.31875
                        },
                        {
                            "latitude": -7.01625,
                            "longitude": 110.31708
                        },
                        {
                            "latitude": -7.01625,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -7.01542,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -7.01542,
                            "longitude": 110.31153
                        },
                        {
                            "latitude": -7.01486,
                            "longitude": 110.31014
                        },
                        {
                            "latitude": -7.01569,
                            "longitude": 110.30986
                        },
                        {
                            "latitude": -7.01681,
                            "longitude": 110.30653
                        },
                        {
                            "latitude": -7.01458,
                            "longitude": 110.30625
                        },
                        {
                            "latitude": -7.01347,
                            "longitude": 110.30514
                        },
                        {
                            "latitude": -7.01181,
                            "longitude": 110.30542
                        },
                        {
                            "latitude": -7.01153,
                            "longitude": 110.30431
                        },
                        {
                            "latitude": -7.01042,
                            "longitude": 110.30403
                        },
                        {
                            "latitude": -7.01042,
                            "longitude": 110.30236
                        },
                        {
                            "latitude": -7.00986,
                            "longitude": 110.30236
                        },
                        {
                            "latitude": -7.01042,
                            "longitude": 110.30042
                        },
                        {
                            "latitude": -7.00931,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -7.00931,
                            "longitude": 110.29875
                        },
                        {
                            "latitude": -7.00681,
                            "longitude": 110.29847
                        },
                        {
                            "latitude": -7.00681,
                            "longitude": 110.29792
                        },
                        {
                            "latitude": -7.00514,
                            "longitude": 110.29764
                        },
                        {
                            "latitude": -7.00514,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -7.00264,
                            "longitude": 110.30097
                        },
                        {
                            "latitude": -7.00153,
                            "longitude": 110.30153
                        },
                        {
                            "latitude": -7.00069,
                            "longitude": 110.30097
                        },
                        {
                            "latitude": -7.00069,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -6.99986,
                            "longitude": 110.29958
                        },
                        {
                            "latitude": -6.99875,
                            "longitude": 110.30319
                        },
                        {
                            "latitude": -6.99792,
                            "longitude": 110.30292
                        },
                        {
                            "latitude": -6.99708,
                            "longitude": 110.30069
                        },
                        {
                            "latitude": -6.99542,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -6.99125,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.98875,
                            "longitude": 110.30014
                        },
                        {
                            "latitude": -6.98764,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.98736,
                            "longitude": 110.29764
                        },
                        {
                            "latitude": -6.98458,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.98208,
                            "longitude": 110.29681
                        },
                        {
                            "latitude": -6.97903,
                            "longitude": 110.29958
                        },
                        {
                            "latitude": -6.97597,
                            "longitude": 110.29958
                        },
                        {
                            "latitude": -6.97292,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -6.97125,
                            "longitude": 110.30097
                        },
                        {
                            "latitude": -6.97069,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -6.96792,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -6.96431,
                            "longitude": 110.30292
                        },
                        {
                            "latitude": -6.96125,
                            "longitude": 110.30292
                        },
                        {
                            "latitude": -6.95958,
                            "longitude": 110.30375
                        },
                        {
                            "latitude": -6.95847,
                            "longitude": 110.30347
                        },
                        {
                            "latitude": -6.95847,
                            "longitude": 110.30292
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.71
                        },
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.27
                        },
                        {
                            "soilTypeName": "Alluvial",
                            "percentage": 0.02
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.74
                        },
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.14
                        },
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.08
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.04
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.45,
                        "runoffCoefficient": 0.55,
                        "soilMoistureCapacity": 200.0,
                        "baseflowFactor": 0.4,
                        "exposedSurfaceFactor": 0.11,
                        "soilHeatFluxDensity": 0.0,
                        "shortcutConstant": 0.000665,
                        "correctionFactor": 1.0,
                        "aerodynamicRoughnessMultiplier": 0.27,
                        "staticBuoyancyConstant": 1.0,
                        "windSensitivityScalingFactor": 0.01,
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
                    "riverLength": 19.77,
                    "centerLatitude": -7.01264,
                    "centerLongitude": 110.32435,
                    "area": 29337000.0,
                    "avgElevation": 145.9,
                    "slopePercent": 11.0,
                    "polygons": [
                        {
                            "latitude": -6.95736,
                            "longitude": 110.31319
                        },
                        {
                            "latitude": -6.95903,
                            "longitude": 110.31125
                        },
                        {
                            "latitude": -6.96319,
                            "longitude": 110.31069
                        },
                        {
                            "latitude": -6.96653,
                            "longitude": 110.30792
                        },
                        {
                            "latitude": -6.96792,
                            "longitude": 110.30792
                        },
                        {
                            "latitude": -6.96903,
                            "longitude": 110.30681
                        },
                        {
                            "latitude": -6.96986,
                            "longitude": 110.30681
                        },
                        {
                            "latitude": -6.96986,
                            "longitude": 110.30625
                        },
                        {
                            "latitude": -6.97347,
                            "longitude": 110.30625
                        },
                        {
                            "latitude": -6.97347,
                            "longitude": 110.30458
                        },
                        {
                            "latitude": -6.97764,
                            "longitude": 110.30431
                        },
                        {
                            "latitude": -6.97847,
                            "longitude": 110.30319
                        },
                        {
                            "latitude": -6.97847,
                            "longitude": 110.30181
                        },
                        {
                            "latitude": -6.97958,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -6.97903,
                            "longitude": 110.29931
                        },
                        {
                            "latitude": -6.98042,
                            "longitude": 110.29875
                        },
                        {
                            "latitude": -6.98069,
                            "longitude": 110.29764
                        },
                        {
                            "latitude": -6.98181,
                            "longitude": 110.29681
                        },
                        {
                            "latitude": -6.98319,
                            "longitude": 110.29736
                        },
                        {
                            "latitude": -6.98458,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.98736,
                            "longitude": 110.29764
                        },
                        {
                            "latitude": -6.98764,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.98875,
                            "longitude": 110.30014
                        },
                        {
                            "latitude": -6.99125,
                            "longitude": 110.29903
                        },
                        {
                            "latitude": -6.99542,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -6.99708,
                            "longitude": 110.30069
                        },
                        {
                            "latitude": -6.99819,
                            "longitude": 110.30319
                        },
                        {
                            "latitude": -6.99875,
                            "longitude": 110.30319
                        },
                        {
                            "latitude": -6.99958,
                            "longitude": 110.30153
                        },
                        {
                            "latitude": -6.99931,
                            "longitude": 110.30014
                        },
                        {
                            "latitude": -6.99986,
                            "longitude": 110.29958
                        },
                        {
                            "latitude": -7.00069,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -7.00069,
                            "longitude": 110.30097
                        },
                        {
                            "latitude": -7.00153,
                            "longitude": 110.30153
                        },
                        {
                            "latitude": -7.00264,
                            "longitude": 110.30097
                        },
                        {
                            "latitude": -7.00514,
                            "longitude": 110.30125
                        },
                        {
                            "latitude": -7.00542,
                            "longitude": 110.29764
                        },
                        {
                            "latitude": -7.00681,
                            "longitude": 110.29792
                        },
                        {
                            "latitude": -7.00681,
                            "longitude": 110.29847
                        },
                        {
                            "latitude": -7.00931,
                            "longitude": 110.29875
                        },
                        {
                            "latitude": -7.00931,
                            "longitude": 110.29986
                        },
                        {
                            "latitude": -7.01042,
                            "longitude": 110.30042
                        },
                        {
                            "latitude": -7.00986,
                            "longitude": 110.30181
                        },
                        {
                            "latitude": -7.01042,
                            "longitude": 110.30236
                        },
                        {
                            "latitude": -7.01042,
                            "longitude": 110.30403
                        },
                        {
                            "latitude": -7.01153,
                            "longitude": 110.30431
                        },
                        {
                            "latitude": -7.01181,
                            "longitude": 110.30542
                        },
                        {
                            "latitude": -7.01347,
                            "longitude": 110.30514
                        },
                        {
                            "latitude": -7.01458,
                            "longitude": 110.30625
                        },
                        {
                            "latitude": -7.01681,
                            "longitude": 110.30653
                        },
                        {
                            "latitude": -7.01569,
                            "longitude": 110.30986
                        },
                        {
                            "latitude": -7.01486,
                            "longitude": 110.31014
                        },
                        {
                            "latitude": -7.01542,
                            "longitude": 110.31153
                        },
                        {
                            "latitude": -7.01514,
                            "longitude": 110.31569
                        },
                        {
                            "latitude": -7.01542,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -7.01625,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -7.01625,
                            "longitude": 110.31708
                        },
                        {
                            "latitude": -7.01875,
                            "longitude": 110.31875
                        },
                        {
                            "latitude": -7.02042,
                            "longitude": 110.31847
                        },
                        {
                            "latitude": -7.02014,
                            "longitude": 110.31986
                        },
                        {
                            "latitude": -7.02125,
                            "longitude": 110.32097
                        },
                        {
                            "latitude": -7.02236,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02542,
                            "longitude": 110.32042
                        },
                        {
                            "latitude": -7.02569,
                            "longitude": 110.31931
                        },
                        {
                            "latitude": -7.02653,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02819,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.02931,
                            "longitude": 110.31875
                        },
                        {
                            "latitude": -7.03153,
                            "longitude": 110.32014
                        },
                        {
                            "latitude": -7.03514,
                            "longitude": 110.31958
                        },
                        {
                            "latitude": -7.03681,
                            "longitude": 110.32125
                        },
                        {
                            "latitude": -7.04153,
                            "longitude": 110.32236
                        },
                        {
                            "latitude": -7.04125,
                            "longitude": 110.32347
                        },
                        {
                            "latitude": -7.04292,
                            "longitude": 110.32681
                        },
                        {
                            "latitude": -7.04431,
                            "longitude": 110.32542
                        },
                        {
                            "latitude": -7.04431,
                            "longitude": 110.32292
                        },
                        {
                            "latitude": -7.04486,
                            "longitude": 110.32236
                        },
                        {
                            "latitude": -7.04625,
                            "longitude": 110.32264
                        },
                        {
                            "latitude": -7.04875,
                            "longitude": 110.32097
                        },
                        {
                            "latitude": -7.04986,
                            "longitude": 110.32208
                        },
                        {
                            "latitude": -7.04986,
                            "longitude": 110.32319
                        },
                        {
                            "latitude": -7.05236,
                            "longitude": 110.32764
                        },
                        {
                            "latitude": -7.05542,
                            "longitude": 110.32681
                        },
                        {
                            "latitude": -7.05569,
                            "longitude": 110.32486
                        },
                        {
                            "latitude": -7.05653,
                            "longitude": 110.32458
                        },
                        {
                            "latitude": -7.05819,
                            "longitude": 110.32569
                        },
                        {
                            "latitude": -7.05958,
                            "longitude": 110.32514
                        },
                        {
                            "latitude": -7.06042,
                            "longitude": 110.32597
                        },
                        {
                            "latitude": -7.06097,
                            "longitude": 110.32458
                        },
                        {
                            "latitude": -7.06431,
                            "longitude": 110.32431
                        },
                        {
                            "latitude": -7.06458,
                            "longitude": 110.32569
                        },
                        {
                            "latitude": -7.06542,
                            "longitude": 110.32625
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.32625
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.32736
                        },
                        {
                            "latitude": -7.07181,
                            "longitude": 110.32792
                        },
                        {
                            "latitude": -7.07208,
                            "longitude": 110.32931
                        },
                        {
                            "latitude": -7.07014,
                            "longitude": 110.33125
                        },
                        {
                            "latitude": -7.07097,
                            "longitude": 110.33264
                        },
                        {
                            "latitude": -7.07069,
                            "longitude": 110.33375
                        },
                        {
                            "latitude": -7.06958,
                            "longitude": 110.33375
                        },
                        {
                            "latitude": -7.06958,
                            "longitude": 110.33514
                        },
                        {
                            "latitude": -7.06708,
                            "longitude": 110.33569
                        },
                        {
                            "latitude": -7.06653,
                            "longitude": 110.33653
                        },
                        {
                            "latitude": -7.06431,
                            "longitude": 110.33542
                        },
                        {
                            "latitude": -7.06236,
                            "longitude": 110.33681
                        },
                        {
                            "latitude": -7.06125,
                            "longitude": 110.33653
                        },
                        {
                            "latitude": -7.06125,
                            "longitude": 110.33597
                        },
                        {
                            "latitude": -7.05903,
                            "longitude": 110.33597
                        },
                        {
                            "latitude": -7.05875,
                            "longitude": 110.33542
                        },
                        {
                            "latitude": -7.05653,
                            "longitude": 110.33542
                        },
                        {
                            "latitude": -7.05625,
                            "longitude": 110.33486
                        },
                        {
                            "latitude": -7.05264,
                            "longitude": 110.33486
                        },
                        {
                            "latitude": -7.05236,
                            "longitude": 110.33681
                        },
                        {
                            "latitude": -7.05292,
                            "longitude": 110.33736
                        },
                        {
                            "latitude": -7.05042,
                            "longitude": 110.33736
                        },
                        {
                            "latitude": -7.04764,
                            "longitude": 110.33625
                        },
                        {
                            "latitude": -7.04375,
                            "longitude": 110.33625
                        },
                        {
                            "latitude": -7.04181,
                            "longitude": 110.33681
                        },
                        {
                            "latitude": -7.03986,
                            "longitude": 110.33875
                        },
                        {
                            "latitude": -7.03736,
                            "longitude": 110.33903
                        },
                        {
                            "latitude": -7.03736,
                            "longitude": 110.34014
                        },
                        {
                            "latitude": -7.03625,
                            "longitude": 110.34097
                        },
                        {
                            "latitude": -7.03403,
                            "longitude": 110.34042
                        },
                        {
                            "latitude": -7.03403,
                            "longitude": 110.34125
                        },
                        {
                            "latitude": -7.03236,
                            "longitude": 110.34153
                        },
                        {
                            "latitude": -7.03208,
                            "longitude": 110.34236
                        },
                        {
                            "latitude": -7.02847,
                            "longitude": 110.34292
                        },
                        {
                            "latitude": -7.02764,
                            "longitude": 110.34458
                        },
                        {
                            "latitude": -7.02653,
                            "longitude": 110.34458
                        },
                        {
                            "latitude": -7.02569,
                            "longitude": 110.34597
                        },
                        {
                            "latitude": -7.01986,
                            "longitude": 110.34625
                        },
                        {
                            "latitude": -7.01736,
                            "longitude": 110.34819
                        },
                        {
                            "latitude": -7.01736,
                            "longitude": 110.34597
                        },
                        {
                            "latitude": -7.01625,
                            "longitude": 110.34431
                        },
                        {
                            "latitude": -7.01653,
                            "longitude": 110.34319
                        },
                        {
                            "latitude": -7.01458,
                            "longitude": 110.34208
                        },
                        {
                            "latitude": -7.01264,
                            "longitude": 110.34264
                        },
                        {
                            "latitude": -7.01264,
                            "longitude": 110.34431
                        },
                        {
                            "latitude": -7.01069,
                            "longitude": 110.34375
                        },
                        {
                            "latitude": -7.01069,
                            "longitude": 110.34431
                        },
                        {
                            "latitude": -7.00903,
                            "longitude": 110.34403
                        },
                        {
                            "latitude": -7.00736,
                            "longitude": 110.34486
                        },
                        {
                            "latitude": -7.00653,
                            "longitude": 110.34625
                        },
                        {
                            "latitude": -7.00542,
                            "longitude": 110.34653
                        },
                        {
                            "latitude": -7.00431,
                            "longitude": 110.34875
                        },
                        {
                            "latitude": -7.00236,
                            "longitude": 110.34931
                        },
                        {
                            "latitude": -7.00014,
                            "longitude": 110.34736
                        },
                        {
                            "latitude": -6.99958,
                            "longitude": 110.34569
                        },
                        {
                            "latitude": -6.99625,
                            "longitude": 110.34514
                        },
                        {
                            "latitude": -6.99486,
                            "longitude": 110.34208
                        },
                        {
                            "latitude": -6.99347,
                            "longitude": 110.34153
                        },
                        {
                            "latitude": -6.99347,
                            "longitude": 110.34097
                        },
                        {
                            "latitude": -6.99208,
                            "longitude": 110.34097
                        },
                        {
                            "latitude": -6.99208,
                            "longitude": 110.34014
                        },
                        {
                            "latitude": -6.99292,
                            "longitude": 110.33986
                        },
                        {
                            "latitude": -6.99375,
                            "longitude": 110.33819
                        },
                        {
                            "latitude": -6.99181,
                            "longitude": 110.33792
                        },
                        {
                            "latitude": -6.99181,
                            "longitude": 110.33708
                        },
                        {
                            "latitude": -6.99014,
                            "longitude": 110.33653
                        },
                        {
                            "latitude": -6.99069,
                            "longitude": 110.33569
                        },
                        {
                            "latitude": -6.99042,
                            "longitude": 110.33458
                        },
                        {
                            "latitude": -6.99125,
                            "longitude": 110.33458
                        },
                        {
                            "latitude": -6.99153,
                            "longitude": 110.33375
                        },
                        {
                            "latitude": -6.99014,
                            "longitude": 110.33375
                        },
                        {
                            "latitude": -6.99014,
                            "longitude": 110.33236
                        },
                        {
                            "latitude": -6.98875,
                            "longitude": 110.33264
                        },
                        {
                            "latitude": -6.98764,
                            "longitude": 110.33153
                        },
                        {
                            "latitude": -6.98681,
                            "longitude": 110.33181
                        },
                        {
                            "latitude": -6.98625,
                            "longitude": 110.32986
                        },
                        {
                            "latitude": -6.98542,
                            "longitude": 110.32986
                        },
                        {
                            "latitude": -6.98375,
                            "longitude": 110.32736
                        },
                        {
                            "latitude": -6.98431,
                            "longitude": 110.32597
                        },
                        {
                            "latitude": -6.98236,
                            "longitude": 110.32542
                        },
                        {
                            "latitude": -6.98208,
                            "longitude": 110.32181
                        },
                        {
                            "latitude": -6.98153,
                            "longitude": 110.32125
                        },
                        {
                            "latitude": -6.97986,
                            "longitude": 110.32125
                        },
                        {
                            "latitude": -6.97958,
                            "longitude": 110.31792
                        },
                        {
                            "latitude": -6.97847,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -6.97903,
                            "longitude": 110.31486
                        },
                        {
                            "latitude": -6.97736,
                            "longitude": 110.31264
                        },
                        {
                            "latitude": -6.97792,
                            "longitude": 110.31208
                        },
                        {
                            "latitude": -6.97819,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -6.97875,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -6.97847,
                            "longitude": 110.30792
                        },
                        {
                            "latitude": -6.97736,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -6.97736,
                            "longitude": 110.31014
                        },
                        {
                            "latitude": -6.97458,
                            "longitude": 110.30986
                        },
                        {
                            "latitude": -6.97375,
                            "longitude": 110.31069
                        },
                        {
                            "latitude": -6.97208,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -6.97125,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -6.97153,
                            "longitude": 110.30792
                        },
                        {
                            "latitude": -6.96708,
                            "longitude": 110.30875
                        },
                        {
                            "latitude": -6.96653,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -6.96681,
                            "longitude": 110.30986
                        },
                        {
                            "latitude": -6.96403,
                            "longitude": 110.31181
                        },
                        {
                            "latitude": -6.96153,
                            "longitude": 110.31458
                        },
                        {
                            "latitude": -6.96097,
                            "longitude": 110.31403
                        },
                        {
                            "latitude": -6.95764,
                            "longitude": 110.31403
                        },
                        {
                            "latitude": -6.95736,
                            "longitude": 110.31319
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.69
                        },
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.3
                        },
                        {
                            "soilTypeName": "Alluvial",
                            "percentage": 0.01
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.62
                        },
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.25
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.08
                        },
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.05
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.35,
                        "runoffCoefficient": 0.65,
                        "soilMoistureCapacity": 150.0,
                        "baseflowFactor": 0.3,
                        "exposedSurfaceFactor": 0.17,
                        "soilHeatFluxDensity": 0.0,
                        "shortcutConstant": 0.000665,
                        "correctionFactor": 1.0,
                        "aerodynamicRoughnessMultiplier": 0.27,
                        "staticBuoyancyConstant": 1.0,
                        "windSensitivityScalingFactor": 0.01,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.23
                    },
                    "status": "active"
                },
                {
                    "name": "Embung Ngadirgo",
                    "description": "Basin in Kota Semarang, River: Saluran Ngadirgo",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Saluran Ngadirgo",
                    "riverLength": 6.01,
                    "centerLatitude": -7.05719,
                    "centerLongitude": 110.31847,
                    "area": 4915000.0,
                    "avgElevation": 236.4,
                    "slopePercent": 9.7,
                    "polygons": [
                        {
                            "latitude": -7.03569,
                            "longitude": 110.31042
                        },
                        {
                            "latitude": -7.03764,
                            "longitude": 110.31042
                        },
                        {
                            "latitude": -7.03764,
                            "longitude": 110.30903
                        },
                        {
                            "latitude": -7.03875,
                            "longitude": 110.30847
                        },
                        {
                            "latitude": -7.04042,
                            "longitude": 110.30986
                        },
                        {
                            "latitude": -7.04319,
                            "longitude": 110.31014
                        },
                        {
                            "latitude": -7.04486,
                            "longitude": 110.31264
                        },
                        {
                            "latitude": -7.04764,
                            "longitude": 110.31292
                        },
                        {
                            "latitude": -7.04958,
                            "longitude": 110.31236
                        },
                        {
                            "latitude": -7.05097,
                            "longitude": 110.31347
                        },
                        {
                            "latitude": -7.05347,
                            "longitude": 110.31403
                        },
                        {
                            "latitude": -7.05403,
                            "longitude": 110.31486
                        },
                        {
                            "latitude": -7.05597,
                            "longitude": 110.31431
                        },
                        {
                            "latitude": -7.05625,
                            "longitude": 110.31514
                        },
                        {
                            "latitude": -7.05792,
                            "longitude": 110.31431
                        },
                        {
                            "latitude": -7.05931,
                            "longitude": 110.31458
                        },
                        {
                            "latitude": -7.05931,
                            "longitude": 110.31403
                        },
                        {
                            "latitude": -7.06236,
                            "longitude": 110.31236
                        },
                        {
                            "latitude": -7.06375,
                            "longitude": 110.31319
                        },
                        {
                            "latitude": -7.06542,
                            "longitude": 110.31292
                        },
                        {
                            "latitude": -7.06542,
                            "longitude": 110.31236
                        },
                        {
                            "latitude": -7.06708,
                            "longitude": 110.31236
                        },
                        {
                            "latitude": -7.06792,
                            "longitude": 110.31319
                        },
                        {
                            "latitude": -7.06958,
                            "longitude": 110.31319
                        },
                        {
                            "latitude": -7.07042,
                            "longitude": 110.31458
                        },
                        {
                            "latitude": -7.07125,
                            "longitude": 110.31431
                        },
                        {
                            "latitude": -7.07181,
                            "longitude": 110.31486
                        },
                        {
                            "latitude": -7.07292,
                            "longitude": 110.31375
                        },
                        {
                            "latitude": -7.07319,
                            "longitude": 110.31431
                        },
                        {
                            "latitude": -7.07431,
                            "longitude": 110.31403
                        },
                        {
                            "latitude": -7.07431,
                            "longitude": 110.31486
                        },
                        {
                            "latitude": -7.07542,
                            "longitude": 110.31542
                        },
                        {
                            "latitude": -7.07542,
                            "longitude": 110.31653
                        },
                        {
                            "latitude": -7.07458,
                            "longitude": 110.31958
                        },
                        {
                            "latitude": -7.07236,
                            "longitude": 110.32264
                        },
                        {
                            "latitude": -7.07264,
                            "longitude": 110.32403
                        },
                        {
                            "latitude": -7.07181,
                            "longitude": 110.32542
                        },
                        {
                            "latitude": -7.07264,
                            "longitude": 110.32792
                        },
                        {
                            "latitude": -7.06986,
                            "longitude": 110.32792
                        },
                        {
                            "latitude": -7.06958,
                            "longitude": 110.32736
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.32736
                        },
                        {
                            "latitude": -7.06847,
                            "longitude": 110.32625
                        },
                        {
                            "latitude": -7.06542,
                            "longitude": 110.32625
                        },
                        {
                            "latitude": -7.06458,
                            "longitude": 110.32569
                        },
                        {
                            "latitude": -7.06431,
                            "longitude": 110.32431
                        },
                        {
                            "latitude": -7.06097,
                            "longitude": 110.32458
                        },
                        {
                            "latitude": -7.06042,
                            "longitude": 110.32597
                        },
                        {
                            "latitude": -7.05958,
                            "longitude": 110.32514
                        },
                        {
                            "latitude": -7.05819,
                            "longitude": 110.32569
                        },
                        {
                            "latitude": -7.05653,
                            "longitude": 110.32458
                        },
                        {
                            "latitude": -7.05569,
                            "longitude": 110.32486
                        },
                        {
                            "latitude": -7.05542,
                            "longitude": 110.32681
                        },
                        {
                            "latitude": -7.05236,
                            "longitude": 110.32764
                        },
                        {
                            "latitude": -7.04986,
                            "longitude": 110.32319
                        },
                        {
                            "latitude": -7.04986,
                            "longitude": 110.32208
                        },
                        {
                            "latitude": -7.04875,
                            "longitude": 110.32097
                        },
                        {
                            "latitude": -7.04542,
                            "longitude": 110.32264
                        },
                        {
                            "latitude": -7.04625,
                            "longitude": 110.32181
                        },
                        {
                            "latitude": -7.04569,
                            "longitude": 110.31903
                        },
                        {
                            "latitude": -7.04431,
                            "longitude": 110.31931
                        },
                        {
                            "latitude": -7.04153,
                            "longitude": 110.31764
                        },
                        {
                            "latitude": -7.04042,
                            "longitude": 110.31792
                        },
                        {
                            "latitude": -7.03653,
                            "longitude": 110.31569
                        },
                        {
                            "latitude": -7.03708,
                            "longitude": 110.31375
                        },
                        {
                            "latitude": -7.03569,
                            "longitude": 110.31181
                        },
                        {
                            "latitude": -7.03569,
                            "longitude": 110.31042
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.92
                        },
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.08
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.69
                        },
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.16
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.08
                        },
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.07
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.6,
                        "runoffCoefficient": 0.4,
                        "soilMoistureCapacity": 250.0,
                        "baseflowFactor": 0.6,
                        "exposedSurfaceFactor": 0.13,
                        "soilHeatFluxDensity": 0.0,
                        "shortcutConstant": 0.000665,
                        "correctionFactor": 1.0,
                        "aerodynamicRoughnessMultiplier": 0.27,
                        "staticBuoyancyConstant": 1.0,
                        "windSensitivityScalingFactor": 0.01,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.23
                    },
                    "status": "active"
                },
                {
                    "name": "STA Mangkang Waduk",
                    "description": "Basin in Kota Semarang, River: Sungai Mangkang",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Mangkang",
                    "riverLength": 3.83,
                    "centerLatitude": -6.97077,
                    "centerLongitude": 110.26788,
                    "area": 2187000.0,
                    "avgElevation": 28.3,
                    "slopePercent": 8.3,
                    "polygons": [
                        {
                            "latitude": -6.96264,
                            "longitude": 110.27931
                        },
                        {
                            "latitude": -6.96375,
                            "longitude": 110.27681
                        },
                        {
                            "latitude": -6.96542,
                            "longitude": 110.27625
                        },
                        {
                            "latitude": -6.96542,
                            "longitude": 110.27514
                        },
                        {
                            "latitude": -6.96597,
                            "longitude": 110.27486
                        },
                        {
                            "latitude": -6.96597,
                            "longitude": 110.27375
                        },
                        {
                            "latitude": -6.96542,
                            "longitude": 110.27375
                        },
                        {
                            "latitude": -6.96514,
                            "longitude": 110.27208
                        },
                        {
                            "latitude": -6.96458,
                            "longitude": 110.27181
                        },
                        {
                            "latitude": -6.96458,
                            "longitude": 110.26931
                        },
                        {
                            "latitude": -6.96403,
                            "longitude": 110.26847
                        },
                        {
                            "latitude": -6.96542,
                            "longitude": 110.26736
                        },
                        {
                            "latitude": -6.96569,
                            "longitude": 110.26486
                        },
                        {
                            "latitude": -6.96625,
                            "longitude": 110.26486
                        },
                        {
                            "latitude": -6.96569,
                            "longitude": 110.26264
                        },
                        {
                            "latitude": -6.96792,
                            "longitude": 110.26208
                        },
                        {
                            "latitude": -6.96931,
                            "longitude": 110.25986
                        },
                        {
                            "latitude": -6.96847,
                            "longitude": 110.25792
                        },
                        {
                            "latitude": -6.96958,
                            "longitude": 110.25847
                        },
                        {
                            "latitude": -6.97014,
                            "longitude": 110.25792
                        },
                        {
                            "latitude": -6.97208,
                            "longitude": 110.25819
                        },
                        {
                            "latitude": -6.97292,
                            "longitude": 110.25986
                        },
                        {
                            "latitude": -6.97542,
                            "longitude": 110.26153
                        },
                        {
                            "latitude": -6.97708,
                            "longitude": 110.26097
                        },
                        {
                            "latitude": -6.97708,
                            "longitude": 110.26319
                        },
                        {
                            "latitude": -6.97819,
                            "longitude": 110.26375
                        },
                        {
                            "latitude": -6.97875,
                            "longitude": 110.26653
                        },
                        {
                            "latitude": -6.97847,
                            "longitude": 110.26764
                        },
                        {
                            "latitude": -6.97708,
                            "longitude": 110.26819
                        },
                        {
                            "latitude": -6.97653,
                            "longitude": 110.27153
                        },
                        {
                            "latitude": -6.97514,
                            "longitude": 110.27236
                        },
                        {
                            "latitude": -6.97347,
                            "longitude": 110.27236
                        },
                        {
                            "latitude": -6.97292,
                            "longitude": 110.27347
                        },
                        {
                            "latitude": -6.97125,
                            "longitude": 110.27375
                        },
                        {
                            "latitude": -6.97069,
                            "longitude": 110.27431
                        },
                        {
                            "latitude": -6.97069,
                            "longitude": 110.27597
                        },
                        {
                            "latitude": -6.96931,
                            "longitude": 110.27736
                        },
                        {
                            "latitude": -6.96681,
                            "longitude": 110.27681
                        },
                        {
                            "latitude": -6.96597,
                            "longitude": 110.27792
                        },
                        {
                            "latitude": -6.96486,
                            "longitude": 110.27764
                        },
                        {
                            "latitude": -6.96403,
                            "longitude": 110.27819
                        },
                        {
                            "latitude": -6.96375,
                            "longitude": 110.28014
                        },
                        {
                            "latitude": -6.96292,
                            "longitude": 110.28014
                        },
                        {
                            "latitude": -6.96264,
                            "longitude": 110.27931
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 0.88
                        },
                        {
                            "soilTypeName": "Alluvial",
                            "percentage": 0.09
                        },
                        {
                            "soilTypeName": "Clay",
                            "percentage": 0.03
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.61
                        },
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.32
                        },
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.04
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.03
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.3,
                        "runoffCoefficient": 0.7,
                        "soilMoistureCapacity": 180.0,
                        "baseflowFactor": 0.35,
                        "exposedSurfaceFactor": 0.33,
                        "soilHeatFluxDensity": 0.0,
                        "shortcutConstant": 0.000665,
                        "correctionFactor": 1.0,
                        "aerodynamicRoughnessMultiplier": 0.27,
                        "staticBuoyancyConstant": 1.0,
                        "windSensitivityScalingFactor": 0.01,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.23
                    },
                    "status": "active"
                },
                {
                    "name": "STA Sigotek",
                    "description": "Basin in Kota Semarang, River: Sungai Sigotek",
                    "country": "Indonesia",
                    "region": "Central Java",
                    "riverName": "Sungai Sigotek",
                    "riverLength": 5.27,
                    "centerLatitude": -7.11794,
                    "centerLongitude": 110.38161,
                    "area": 2764000.0,
                    "avgElevation": 434.4,
                    "slopePercent": 16.7,
                    "polygons": [
                        {
                            "latitude": -7.10125,
                            "longitude": 110.38653
                        },
                        {
                            "latitude": -7.10403,
                            "longitude": 110.38486
                        },
                        {
                            "latitude": -7.10597,
                            "longitude": 110.38514
                        },
                        {
                            "latitude": -7.10764,
                            "longitude": 110.38347
                        },
                        {
                            "latitude": -7.10958,
                            "longitude": 110.38403
                        },
                        {
                            "latitude": -7.11097,
                            "longitude": 110.38292
                        },
                        {
                            "latitude": -7.11181,
                            "longitude": 110.38347
                        },
                        {
                            "latitude": -7.11347,
                            "longitude": 110.38319
                        },
                        {
                            "latitude": -7.11375,
                            "longitude": 110.38236
                        },
                        {
                            "latitude": -7.11597,
                            "longitude": 110.38181
                        },
                        {
                            "latitude": -7.11736,
                            "longitude": 110.38042
                        },
                        {
                            "latitude": -7.11931,
                            "longitude": 110.37986
                        },
                        {
                            "latitude": -7.11931,
                            "longitude": 110.37903
                        },
                        {
                            "latitude": -7.12069,
                            "longitude": 110.37847
                        },
                        {
                            "latitude": -7.12097,
                            "longitude": 110.37653
                        },
                        {
                            "latitude": -7.12208,
                            "longitude": 110.37597
                        },
                        {
                            "latitude": -7.12347,
                            "longitude": 110.37347
                        },
                        {
                            "latitude": -7.12458,
                            "longitude": 110.37347
                        },
                        {
                            "latitude": -7.12653,
                            "longitude": 110.37181
                        },
                        {
                            "latitude": -7.12847,
                            "longitude": 110.37125
                        },
                        {
                            "latitude": -7.12931,
                            "longitude": 110.36931
                        },
                        {
                            "latitude": -7.13097,
                            "longitude": 110.36764
                        },
                        {
                            "latitude": -7.13181,
                            "longitude": 110.36764
                        },
                        {
                            "latitude": -7.13319,
                            "longitude": 110.36542
                        },
                        {
                            "latitude": -7.13569,
                            "longitude": 110.36542
                        },
                        {
                            "latitude": -7.13514,
                            "longitude": 110.36931
                        },
                        {
                            "latitude": -7.13347,
                            "longitude": 110.37069
                        },
                        {
                            "latitude": -7.13264,
                            "longitude": 110.37319
                        },
                        {
                            "latitude": -7.12875,
                            "longitude": 110.37625
                        },
                        {
                            "latitude": -7.12875,
                            "longitude": 110.37736
                        },
                        {
                            "latitude": -7.12625,
                            "longitude": 110.37764
                        },
                        {
                            "latitude": -7.12569,
                            "longitude": 110.37931
                        },
                        {
                            "latitude": -7.12319,
                            "longitude": 110.38042
                        },
                        {
                            "latitude": -7.12292,
                            "longitude": 110.38181
                        },
                        {
                            "latitude": -7.12153,
                            "longitude": 110.38292
                        },
                        {
                            "latitude": -7.12042,
                            "longitude": 110.38569
                        },
                        {
                            "latitude": -7.11847,
                            "longitude": 110.38625
                        },
                        {
                            "latitude": -7.11708,
                            "longitude": 110.38792
                        },
                        {
                            "latitude": -7.11486,
                            "longitude": 110.38792
                        },
                        {
                            "latitude": -7.11319,
                            "longitude": 110.38903
                        },
                        {
                            "latitude": -7.11292,
                            "longitude": 110.39125
                        },
                        {
                            "latitude": -7.10958,
                            "longitude": 110.39181
                        },
                        {
                            "latitude": -7.10931,
                            "longitude": 110.39319
                        },
                        {
                            "latitude": -7.10736,
                            "longitude": 110.39375
                        },
                        {
                            "latitude": -7.10681,
                            "longitude": 110.39514
                        },
                        {
                            "latitude": -7.10569,
                            "longitude": 110.39486
                        },
                        {
                            "latitude": -7.10514,
                            "longitude": 110.39319
                        },
                        {
                            "latitude": -7.10431,
                            "longitude": 110.39347
                        },
                        {
                            "latitude": -7.10347,
                            "longitude": 110.39292
                        },
                        {
                            "latitude": -7.10431,
                            "longitude": 110.39125
                        },
                        {
                            "latitude": -7.10597,
                            "longitude": 110.39097
                        },
                        {
                            "latitude": -7.10458,
                            "longitude": 110.38847
                        },
                        {
                            "latitude": -7.10347,
                            "longitude": 110.38792
                        },
                        {
                            "latitude": -7.10347,
                            "longitude": 110.38958
                        },
                        {
                            "latitude": -7.10264,
                            "longitude": 110.38958
                        },
                        {
                            "latitude": -7.10264,
                            "longitude": 110.38847
                        },
                        {
                            "latitude": -7.10153,
                            "longitude": 110.38792
                        },
                        {
                            "latitude": -7.10125,
                            "longitude": 110.38653
                        }
                    ],
                    "soilTypes": [
                        {
                            "soilTypeName": "Laterite",
                            "percentage": 1.0
                        }
                    ],
                    "landUsages": [
                        {
                            "landUsageName": "Secondary Forest",
                            "percentage": 0.68
                        },
                        {
                            "landUsageName": "Urban",
                            "percentage": 0.18
                        },
                        {
                            "landUsageName": "Rice Fields",
                            "percentage": 0.1
                        },
                        {
                            "landUsageName": "Open",
                            "percentage": 0.04
                        }
                    ],
                    "baseParameters": {
                        "infiltrationCoefficient": 0.55,
                        "runoffCoefficient": 0.45,
                        "soilMoistureCapacity": 220.0,
                        "baseflowFactor": 0.5,
                        "exposedSurfaceFactor": 0.14,
                        "soilHeatFluxDensity": 0.0,
                        "shortcutConstant": 0.000665,
                        "correctionFactor": 1.0,
                        "aerodynamicRoughnessMultiplier": 0.27,
                        "staticBuoyancyConstant": 1.0,
                        "windSensitivityScalingFactor": 0.01,
                        "angstromRegressionConstant": 0.25,
                        "albedo": 0.23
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
