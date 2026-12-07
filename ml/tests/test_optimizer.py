import unittest
from ml.api.services.optimize import solve


class OptimizerTests(unittest.TestCase):
    def test_scarce_supply_is_shared(self):
        result = solve("GASOLINA", 50000, use_priorities=True, use_capacity=True)
        allocations = result["department_allocations"]
        self.assertEqual(len(allocations), 9)
        self.assertAlmostEqual(result["total_allocated"], 50000, delta=0.05)
        self.assertTrue(all(row["allocated"] > 0 for row in allocations))
        self.assertLessEqual(result["total_allocated"], result["availability"] + 0.01)

    def test_capacity_is_respected(self):
        result = solve("DIESEL", 999999999, use_capacity=True)
        for row in result["department_allocations"]:
            self.assertLessEqual(row["allocated"], row["capacity"] + 0.01)

    def test_station_breakdown_reconciles(self):
        result = solve("GLP", 25000)
        for dept in result["department_allocations"]:
            station_sum = sum(
                row["allocated"] for row in result["station_allocations"]
                if row["department"] == dept["department"]
            )
            self.assertAlmostEqual(station_sum, dept["allocated"], delta=0.05)


    def test_imported_station_capacities_are_enforced(self):
        departments = [name for name, _ in __import__("ml.api.services.optimize", fromlist=["DEPARTMENTS"]).DEPARTMENTS]
        demand = {name: 1000 for name in departments}
        stations = [{"department": name, "station": f"{i:02d}-001", "demand": 1000,
                     "capacity": 400 if name == "La Paz" else 1000} for i, name in enumerate(departments)]
        capacities = {name: item["capacity"] for name, item in zip(departments, stations)}
        result = solve("GASOLINA", 20000, demand_by_department=demand,
                       station_demand=stations, capacity_by_department=capacities)
        self.assertEqual(result["capacity_source"], "IMPORTADA_CAPACIDAD")
        la_paz = next(x for x in result["department_allocations"] if x["department"] == "La Paz")
        self.assertLessEqual(la_paz["allocated"], 400.01)
        la_paz_station = next(x for x in result["station_allocations"] if x["department"] == "La Paz")
        self.assertLessEqual(la_paz_station["allocated"], 400.01)

    def test_real_station_breakdown_uses_imported_stations(self):
        stations = [
            {"department": "La Paz", "station": "LPZ-001", "demand": 700},
            {"department": "La Paz", "station": "LPZ-002", "demand": 300},
        ]
        result = solve("GASOLINA", 5000, demand_by_department={"La Paz": 1000}, station_demand=stations)
        la_paz = [x for x in result["station_allocations"] if x["department"] == "La Paz"]
        self.assertEqual(result["station_source"], "MIXTA_IMPORTADA_Y_DEMO")
        self.assertEqual({x["station"] for x in la_paz}, {"LPZ-001", "LPZ-002"})
        dept_allocated = next(x["allocated"] for x in result["department_allocations"] if x["department"] == "La Paz")
        self.assertAlmostEqual(sum(x["allocated"] for x in la_paz), dept_allocated, delta=.02)

    def test_imported_demand_is_used_when_supplied(self):
        observed = {"La Paz": 7000, "Cochabamba": 5000, "Santa Cruz": 9000}
        result = solve("GASOLINA", 5000, demand_by_department=observed)
        # Un conjunto nacional parcial no se presenta como cobertura nacional completa.
        self.assertEqual(result["demand_source"], "SINTETICA_DEMO_NACIONAL")
        rows = {row["department"]: row for row in result["department_allocations"]}
        self.assertGreater(rows["La Paz"]["demand"], 0)
        self.assertGreater(rows["Pando"]["demand"], 0)


if __name__ == "__main__":
    unittest.main()
