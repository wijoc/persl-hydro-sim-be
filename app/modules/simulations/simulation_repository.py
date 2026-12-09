import math
import uuid
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_

from app.models.simulation import Simulation
from app.modules.simulations.schemas.simulation_create import SimulationCreate

import logging

logger = logging.getLogger(__name__)

class SimulationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_simulation_by_project_uid(self, project_uid: uuid.UUID) -> Simulation | None:
        stmt = (
            select(Simulation)
            .where(Simulation.project_uid == project_uid, Simulation.calibration_uid.is_(None), Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.desc())
        )
        
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def select_simulations_by_project_uid(self, project_uid: uuid.UUID) -> list[Simulation]:
        stmt = (
            select(Simulation)
            .where(Simulation.project_uid == project_uid, Simulation.calibration_uid.is_(None), Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_simulation_by_project_and_dataset_uid(self, project_uid: uuid.UUID, dataset_uid: uuid.UUID) -> Simulation | None:
        stmt = (
            select(Simulation)
            .where(Simulation.project_uid == project_uid, Simulation.dataset_uid == dataset_uid, Simulation.calibration_uid.is_(None), Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.desc())
        )
        
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def get_simulation_by_calibration_uid(self, calibration_uid: uuid.UUID) -> Simulation | None:
        stmt = (
            select(Simulation)
            .where(Simulation.calibration_uid == calibration_uid, Simulation.deleted_at.is_(None))
            .order_by(Simulation.created_at.desc())
        )

        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def create(self, data: SimulationCreate) -> Simulation:
        simulation = Simulation(
            uid = data.uid,
            project_uid = data.project_uid,
            calibration_uid = data.calibration_uid,
            dataset_uid = data.dataset_uid,
            name = data.name,
            methods = data.methods,
            status = data.status,
            scheduled_at = data.scheduled_at
        )
        self.db.add(simulation)
        await self.db.commit()
        await self.db.refresh(simulation)
        return simulation

    async def update(self, uid: uuid.UUID, **kwargs) -> Simulation | None:
        result = await self.db.execute(select(Simulation).where(Simulation.uid == uid))
        simulation = result.scalars().first()
        if not simulation:
            return None
            
        for key, value in kwargs.items():
            if hasattr(simulation, key):
                if key == 'status' and hasattr(value, 'value'):
                    setattr(simulation, key, value.value)
                else:
                    setattr(simulation, key, value)
            
        await self.db.commit()
        await self.db.refresh(simulation)
        return simulation

    async def insert_history(
        self,
        simulation_uid: uuid.UUID,
        mode: str,
        old_status: str,
        process_status: str,
        system_version: str,
        started_at = None,
        comment: str | None = None
    ) -> None:
        from app.models.simulation_history import SimulationHistory

        self.db.add(SimulationHistory(
            simulation_uid = simulation_uid,
            mode = mode,
            old_status = old_status,
            process_status = process_status,
            system_version = system_version,
            started_at = started_at,
            comment = comment
        ))
        await self.db.commit()

    async def store_calculation_results(
        self,
        simulation_uid: uuid.UUID,
        project_uid: uuid.UUID,
        parameters: dict,
        normalized_datasets: list,
        calculation_results: dict
    ):
        from app.models.simulation_parameter import SimulationParameter
        from app.models.simulation_result import SimulationResult
        from app.models.simulation_result_fj_mock import SimulationResultFjMock
        from app.models.simulation_result_nreca import SimulationResultNreca
        from app.modules.projects.schemas.project_data import MethodFilter
        import uuid
        
        # Create SimulationParameter
        sim_param_uid = uuid.uuid7()
        sim_param = SimulationParameter(
            uid = sim_param_uid,
            project_uid = project_uid,
            infiltration_coefficient = parameters.get("infiltration_coefficient", 0),
            soil_moisture_capacity_mm = parameters.get("soil_moisture_capacity", 0),
            baseflow_factor = parameters.get("baseflow_factor", 0),
            exposed_surface_factor = parameters.get("exposed_surface_factor", 0),
            runoff_coefficient = parameters.get("runoff_coefficient", 0),
            initial_soil_moisture = parameters.get("initial_soil_moisture", 0),
            initial_groundwater_storage = parameters.get("initial_groundwater_storage", 0),
        )
        self.db.add(sim_param)

        for index, normalized_dataset in normalized_datasets:
            date = normalized_dataset.get('date')
            period_index = normalized_dataset.get('period_index')
            if not date or period_index is None:
                continue

            # Create SimulationResult
            sim_result_uid = uuid.uuid7()
            sim_result = SimulationResult(
                uid = sim_result_uid,
                simulation_uid = simulation_uid,
                simulation_parameter_uid = sim_param_uid,
                result_date = date,
                period_index = period_index,
                rainy_days = normalized_dataset.get('raindays', normalized_dataset.get('rainyday', 0)),
                rainfall_in_mm = normalized_dataset.get('rainfall_in_mm'),
                evapotranspiration_in_mm = normalized_dataset.get('evapotranspiration_in_mm'),
                observed_discharge_q = normalized_dataset.get('observed_discharge_q', normalized_dataset.get('observed_discharge_avg'))
            )
            self.db.add(sim_result)

            # Extract specific method results from the dictionary
            fj_mock_data = None
            if MethodFilter.FJ_MOCK in calculation_results:
                fj_mock_data = calculation_results[MethodFilter.FJ_MOCK].get(date, {}).get(period_index)
            elif 'fj_mock' in calculation_results:
                fj_mock_data = calculation_results['fj_mock'].get(date, {}).get(period_index)
            elif 'fj-mock' in calculation_results:
                fj_mock_data = calculation_results['fj-mock'].get(date, {}).get(period_index)

            nreca_data = None
            if MethodFilter.NRECA in calculation_results:
                nreca_data = calculation_results[MethodFilter.NRECA].get(date, {}).get(period_index)
            elif 'nreca' in calculation_results:
                nreca_data = calculation_results['nreca'].get(date, {}).get(period_index)

            if fj_mock_data:
                fj_mock = SimulationResultFjMock(
                    uid = uuid.uuid7(),
                    result_uid = sim_result_uid,
                    **fj_mock_data
                )
                self.db.add(fj_mock)
                
            if nreca_data:
                nreca = SimulationResultNreca(
                    uid = uuid.uuid7(),
                    result_uid = sim_result_uid,
                    **nreca_data
                )
                self.db.add(nreca)
                
        await self.db.commit()
        

    async def get_simulation_discharge_by_method(self, simulation_uid: uuid.UUID, method: str):
        from app.models.simulation_result import SimulationResult
        from app.models.simulation_result_fj_mock import SimulationResultFjMock
        from app.models.simulation_result_nreca import SimulationResultNreca
        from app.modules.projects.schemas.project_data import MethodFilter

        is_fj = method in (MethodFilter.FJ_MOCK, MethodFilter.FJ_MOCK.value) or "fj" in str(method).lower()
        method_model = SimulationResultFjMock if is_fj else SimulationResultNreca

        stmt = (
            # Total run-off only (m3/s, same unit as observed), total discharge is mm/period
            select(
                SimulationResult.observed_discharge_q,
                method_model.total_run_off
            )
            .join(method_model, SimulationResult.uid == method_model.result_uid)
            .where(
                SimulationResult.simulation_uid == simulation_uid,
                SimulationResult.deleted_at.is_(None)
            )
            .order_by(SimulationResult.result_date.asc(), SimulationResult.period_index.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.all())

    def _discharge_context_stmt(self):
        """ Simulation + project resolution + project basin + display name (calibration name, falls back to project name) """
        from app.models.project import Project
        from app.models.calibration import Calibration

        return (
            select(
                Simulation,
                Project.simulation_resolution.label("resolution"),
                Project.basin_uid.label("basin_uid"),
                func.coalesce(Calibration.name, Project.name).label("display_name")
            )
            .join(Project, Simulation.project_uid == Project.uid)
            .outerjoin(Calibration, Simulation.calibration_uid == Calibration.uid)
            .where(
                Simulation.deleted_at.is_(None),
                Project.deleted_at.is_(None),
                # Baseline has no calibration, calibration runs are hidden once their calibration is deleted
                or_(Simulation.calibration_uid.is_(None), Calibration.deleted_at.is_(None))
            )
        )

    async def get_discharge_context_by_simulation_uid(self, simulation_uid: uuid.UUID):
        stmt = self._discharge_context_stmt().where(Simulation.uid == simulation_uid)
        result = await self.db.execute(stmt)
        return result.first()

    async def select_discharge_contexts_by_simulation_uids(self, simulation_uids: list[uuid.UUID]) -> list:
        stmt = self._discharge_context_stmt().where(Simulation.uid.in_(simulation_uids))
        result = await self.db.execute(stmt)
        return list(result.all())

    """ Baseline = simulation owned directly by the project (not a calibration run, not a child scenario).
        Re-run project simulation to create new baseline rows, so the most recently completed one is used.
    """
    async def get_baseline_discharge_context(self, project_uid: uuid.UUID):
        from app.modules.simulations.schemas.simulation_data import SimulationStatus

        stmt = (
            self._discharge_context_stmt()
            .where(
                Simulation.project_uid == project_uid,
                Simulation.calibration_uid.is_(None),
                Simulation.status == SimulationStatus.COMPLETED.value
            )
            .order_by(Simulation.completed_at.desc().nulls_last(), Simulation.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return result.first()

    async def get_baseline_discharge_context_by_method(self, project_uid: uuid.UUID, method: str):
        """ Latest completed baseline simulation that ran the given method """
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import JSONB
        from app.modules.simulations.schemas.simulation_data import SimulationStatus

        stmt = (
            self._discharge_context_stmt()
            .where(
                Simulation.project_uid == project_uid,
                Simulation.calibration_uid.is_(None),
                Simulation.status == SimulationStatus.COMPLETED.value,
                cast(Simulation.methods, JSONB).contains([method])
            )
            .order_by(Simulation.completed_at.desc().nulls_last(), Simulation.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return result.first()

    async def get_calibration_discharge_context(self, project_uid: uuid.UUID, calibration_uid: uuid.UUID):
        from app.modules.simulations.schemas.simulation_data import SimulationStatus

        stmt = (
            self._discharge_context_stmt()
            .where(
                Simulation.project_uid == project_uid,
                Simulation.calibration_uid == calibration_uid,
                Simulation.status == SimulationStatus.COMPLETED.value
            )
            .order_by(Simulation.completed_at.desc().nulls_last(), Simulation.created_at.desc())
        )
        result = await self.db.execute(stmt)
        return result.first()

    async def select_discharges_by_simulation_uid(self, simulation_uid: uuid.UUID) -> list:
        from app.models.simulation_result import SimulationResult
        from app.models.simulation_result_fj_mock import SimulationResultFjMock
        from app.models.simulation_result_nreca import SimulationResultNreca

        stmt = (
            select(SimulationResult, SimulationResultNreca, SimulationResultFjMock)
            .outerjoin(
                SimulationResultNreca,
                (SimulationResult.uid == SimulationResultNreca.result_uid) & SimulationResultNreca.deleted_at.is_(None)
            )
            .outerjoin(
                SimulationResultFjMock,
                (SimulationResult.uid == SimulationResultFjMock.result_uid) & SimulationResultFjMock.deleted_at.is_(None)
            )
            .where(
                SimulationResult.simulation_uid == simulation_uid,
                SimulationResult.deleted_at.is_(None)
            )
            .order_by(SimulationResult.result_date.asc(), SimulationResult.period_index.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.all())

    async def select_metrics_by_simulation_uid(self, simulation_uid: uuid.UUID) -> list:
        from app.models.simulation_metric import SimulationMetric

        stmt = (
            select(SimulationMetric)
            .where(SimulationMetric.simulation_uid == simulation_uid)
            .order_by(SimulationMetric.method.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    def _to_decimal(self, val: object) -> Decimal | None:
        if val is None:
            return None
        try:
            float_val = float(val)
            if math.isnan(float_val) or math.isinf(float_val):
                return None
            return Decimal(str(round(float_val, 4)))
        except (ValueError, TypeError):
            return None

    async def store_simulation_metrics(
        self,
        simulation_uid: uuid.UUID,
        metrics: dict
    ) -> list:
        from app.models.simulation_metric import SimulationMetric
        from app.modules.projects.schemas.project_data import MethodFilter

        method_keys = [
            MethodFilter.NRECA.value if hasattr(MethodFilter.NRECA, "value") else "nreca",
            MethodFilter.FJ_MOCK.value if hasattr(MethodFilter.FJ_MOCK, "value") else "fj-mock",
        ]

        stored_metrics = []
        for method in method_keys:
            method_data = metrics.get(method)
            if not method_data and "nse" in metrics and len([k for k in method_keys if k in metrics]) == 0:
                method_data = metrics
            if method_data and isinstance(method_data, dict):
                sim_metric = SimulationMetric(
                    uid = uuid.uuid7(),
                    simulation_uid = simulation_uid,
                    method = method,
                    nse = self._to_decimal(method_data.get("nse")),
                    rmse = self._to_decimal(method_data.get("rmse")),
                    pbias = self._to_decimal(method_data.get("pbias")),
                    coefficient_of_determination = self._to_decimal(method_data.get("coefficient_of_determination")),
                )
                self.db.add(sim_metric)
                stored_metrics.append(sim_metric)

        await self.db.commit()
        return stored_metrics