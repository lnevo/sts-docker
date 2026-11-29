"""Edit and retire master data: shipments, locations, commodities, stations.

Fixture: stations 1 Alpha Yard and 2 Beta Siding; locations 1 ALPHA-1, 2 ALPHA-2,
3 BETA-1, 4 BETA-2; commodity 1 WIDGETS; shipment 1 WIDGETS-OUT (ALPHA-1 to
BETA-1, last_ship_date 0); cars at and homed at ALPHA-1.
"""
import helpers as h
from helpers import api

OFF = 1000000


def new_shipment(case, code):
    body = {
        "code": code, "description": "retire test", "commodity_id": 1, "car_code_id": 1,
        "loading_location": "ALPHA-2", "unloading_location": "BETA-2",
        "min_interval": 1, "max_interval": 2, "min_amount": 1, "max_amount": 1,
    }
    r = api("POST", "/shipments", body, token=case.editor)
    case.assertOk(r, 201)
    return r.data["id"]


def new_location(case, code):
    r = api("POST", "/locations", {"code": code, "station_id": 2}, token=case.editor)
    case.assertOk(r, 201)
    return r.data["id"]


class RetireShipment(h.ApiTestCase):
    needs_fixture = True

    @h.needs_route("POST", "/shipments/{id}/retire")
    def test_retire_of_a_never_shipped_shipment_stores_1000001_once(self):
        sid = new_shipment(self, "RET-ZERO")
        self.assertEqual(api("GET", "/shipments/%d" % sid).data["last_ship_date"], 0)
        r = self.post("/shipments/%d/retire" % sid, token=self.admin)
        self.assertOk(r)
        self.assertEqual(r.data["last_ship_date"], OFF + 1)  # 0 + 1,000,000 would read as on
        self.assertEqual(r.data["code"], "RET-ZERO")
        again = self.post("/shipments/%d/retire" % sid, token=self.admin)
        self.assertOk(again)
        self.assertEqual(again.data["last_ship_date"], OFF + 1)

    @h.needs_route("POST", "/shipments/{id}/retire")
    def test_patch_of_last_ship_date_turns_it_back_on(self):
        sid = new_shipment(self, "RET-ON")
        self.assertOk(self.post("/shipments/%d/retire" % sid, token=self.admin))
        on = api("PATCH", "/shipments/%d" % sid, {"last_ship_date": 1}, token=self.editor)
        self.assertOk(on)
        self.assertEqual(on.data["last_ship_date"], 1)

    @h.needs_route("POST", "/shipments/{id}/retire")
    def test_retire_keeps_the_last_ship_date_recoverable(self):
        sid = new_shipment(self, "RET-FIVE")
        self.assertOk(api("PATCH", "/shipments/%d" % sid, {"last_ship_date": 5}, token=self.editor))
        r = self.post("/shipments/%d/retire" % sid, {}, token=self.admin)
        self.assertOk(r)
        self.assertEqual(r.data["last_ship_date"], OFF + 5)
        self.assertEqual(api("GET", "/shipments/%d" % sid).data["last_ship_date"], OFF + 5)

    @h.needs_route("POST", "/shipments/{id}/retire")
    def test_refusals(self):
        self.assertError(self.post("/shipments/999999/retire", token=self.admin), 404, "not_found")
        self.assertError(self.post("/shipments/abc/retire", token=self.admin), 404, "not_found")
        self.assertError(self.post("/shipments/1/retire", {"now": True}, token=self.admin), 422, "invalid")
        self.assertError(self.post("/shipments/1/retire", token=self.operator), 403, "forbidden")
        self.assertError(self.post("/shipments/1/retire", token=self.editor), 403, "forbidden")
        self.assertEqual(api("GET", "/shipments/1").data["last_ship_date"], 0)


class PatchLocation(h.ApiTestCase):
    needs_fixture = True

    @h.needs_route("PATCH", "/locations/{location}")
    def test_patch_by_code_and_id(self):
        r = api("PATCH", "/locations/BETA-2", {"track": "Spur", "color": "orange", "station": "Beta Siding"}, token=self.admin)
        self.assertOk(r)
        self.assertEqual((r.data["id"], r.data["track"], r.data["color"]), (4, "Spur", "orange"))
        self.assertIn("cars", r.data)
        r = api("PATCH", "/locations/4", {"spot": None, "rpt_station": "Beta Co"}, token=self.admin)
        self.assertOk(r)
        self.assertEqual((r.data["spot"], r.data["rpt_station"], r.data["track"]), ("", "Beta Co", "Spur"))

    @h.needs_route("PATCH", "/locations/{location}")
    def test_rename_and_move(self):
        lid = new_location(self, "PL-OLD")
        r = api("PATCH", "/locations/PL-OLD", {"code": " PL-NEW ", "station_id": 1}, token=self.admin)
        self.assertOk(r)
        self.assertEqual((r.data["id"], r.data["code"], r.data["station"]), (lid, "PL-NEW", "Alpha Yard"))
        self.assertError(api("GET", "/locations/PL-OLD"), 404)
        self.assertOk(api("PATCH", "/locations/PL-NEW", {"code": "PL-NEW"}, token=self.admin))  # its own code

    @h.needs_route("PATCH", "/locations/{location}")
    def test_refusals(self):
        self.assertError(api("PATCH", "/locations/BETA-2", {"code": "ALPHA-1"}, token=self.admin), 409, "conflict")
        self.assertError(api("PATCH", "/locations/BETA-2", {"code": "42"}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/locations/BETA-2", {"code": ""}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/locations/BETA-2", {"name": "x"}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/locations/BETA-2", {"station": "Nowhere"}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/locations/BETA-2", {"station": 1, "station_id": 1}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/locations/BETA-2", {}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/locations/NOPE-9", {"track": "1"}, token=self.admin), 404, "not_found")
        self.assertError(api("PATCH", "/locations/BETA-2", {"track": "1"}, token=self.operator), 403, "forbidden")
        self.assertError(api("PATCH", "/locations/BETA-2", {"track": "1"}, token=self.editor), 403, "forbidden")
        self.assertEqual(api("GET", "/locations/BETA-2").data["station_id"], 2)


class RetireLocation(h.ApiTestCase):
    needs_fixture = True

    @h.needs_route("POST", "/locations/{location}/retire")
    def test_unreferenced_location_is_deleted(self):
        lid = new_location(self, "RL-FREE")
        r = self.post("/locations/RL-FREE/retire", token=self.admin)
        self.assertOk(r)
        self.assertEqual(r.data, {"id": lid, "code": "RL-FREE", "deleted": True})
        self.assertError(api("GET", "/locations/%d" % lid), 404)
        self.assertError(self.post("/locations/%d/retire" % lid, token=self.admin), 404, "not_found")

    @h.needs_route("POST", "/locations/{location}/retire")
    def test_referenced_location_is_refused(self):
        r = self.post("/locations/ALPHA-1/retire", token=self.admin)
        self.assertError(r, 409, "conflict")
        self.assertIn("cars at it", r.error["message"])
        self.assertIn("shipments loading at it", r.error["message"])
        self.assertError(self.post("/locations/BETA-1/retire", token=self.admin), 409, "conflict")
        self.assertOk(api("GET", "/locations/ALPHA-1"))

    @h.needs_route("POST", "/locations/{location}/retire")
    def test_a_retired_shipment_still_holds_its_locations(self):
        lid = new_location(self, "RL-SHIP")
        sid = new_shipment(self, "RL-SHIP-LANE")
        self.assertOk(api("PATCH", "/shipments/%d" % sid, {"unloading_location": lid}, token=self.editor))
        self.assertOk(self.post("/shipments/%d/retire" % sid, token=self.admin))
        r = self.post("/locations/%d/retire" % lid, token=self.admin)
        self.assertError(r, 409, "conflict")
        self.assertIn("1 shipments unloading at it", r.error["message"])

    @h.needs_route("POST", "/locations/{location}/retire")
    def test_refusals(self):
        self.assertError(self.post("/locations/NOPE-9/retire", token=self.admin), 404, "not_found")
        self.assertError(self.post("/locations/BETA-2/retire", {"force": True}, token=self.admin), 422, "invalid")
        self.assertError(self.post("/locations/BETA-2/retire", token=self.operator), 403, "forbidden")
        self.assertError(self.post("/locations/BETA-2/retire", token=self.editor), 403, "forbidden")
        self.assertOk(api("GET", "/locations/BETA-2"))


class Commodities(h.ApiTestCase):
    needs_fixture = True

    def find(self, code):
        rows = api("GET", "/commodities?limit=1000").data
        return [c for c in rows if c["code"] == code]

    @h.needs_route("POST", "/commodities")
    def test_create_then_duplicate_is_409(self):
        r = api("POST", "/commodities", {"code": " COAL ", "description": "Bituminous coal"}, token=self.admin)
        self.assertOk(r, 201)
        self.assertEqual((r.data["code"], r.data["description"], r.data["remarks"]), ("COAL", "Bituminous coal", ""))
        self.assertEqual(len(self.find("COAL")), 1)
        self.assertError(api("POST", "/commodities", {"code": "COAL"}, token=self.admin), 409, "conflict")

    @h.needs_route("POST", "/commodities")
    def test_create_validation(self):
        self.assertError(api("POST", "/commodities", {"description": "no code"}, token=self.admin), 422, "invalid")
        self.assertError(api("POST", "/commodities", {"code": "123"}, token=self.admin), 422, "invalid")
        self.assertError(api("POST", "/commodities", {"code": "X", "id": 9}, token=self.admin), 422, "invalid")
        self.assertError(api("POST", "/commodities", {"code": "X" * 256}, token=self.admin), 422, "invalid")
        self.assertError(api("POST", "/commodities", {}, token=self.admin), 422, "invalid")
        self.assertError(api("POST", "/commodities", {"code": "ROLE"}, token=self.operator), 403, "forbidden")
        self.assertError(api("POST", "/commodities", {"code": "ROLE"}, token=self.editor), 403, "forbidden")
        self.assertEqual(self.find("ROLE"), [])

    @h.needs_route("PATCH", "/commodities/{commodity}")
    def test_patch(self):
        self.assertOk(api("POST", "/commodities", {"code": "SAND"}, token=self.admin), 201)
        r = api("PATCH", "/commodities/SAND", {"description": "Frac sand", "remarks": None}, token=self.admin)
        self.assertOk(r)
        self.assertEqual((r.data["description"], r.data["remarks"]), ("Frac sand", ""))
        r = api("PATCH", "/commodities/%d" % r.data["id"], {"code": "SAND-FRAC"}, token=self.admin)
        self.assertOk(r)
        self.assertEqual(r.data["code"], "SAND-FRAC")
        self.assertError(api("PATCH", "/commodities/SAND-FRAC", {"code": "WIDGETS"}, token=self.admin), 409, "conflict")
        self.assertError(api("PATCH", "/commodities/SAND-FRAC", {"Code": "X"}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/commodities/NOPE-9", {"description": "x"}, token=self.admin), 404, "not_found")
        self.assertError(api("PATCH", "/commodities/WIDGETS", {"description": "x"}, token=self.operator), 403, "forbidden")
        self.assertError(api("PATCH", "/commodities/WIDGETS", {"description": "x"}, token=self.editor), 403, "forbidden")
        self.assertEqual(api("GET", "/shipments/1").data["commodity"], "WIDGETS")


class PatchStation(h.ApiTestCase):
    needs_fixture = True

    @h.needs_route("PATCH", "/stations/{id}")
    def test_set_and_clear_instructions(self):
        r = api("PATCH", "/stations/2", {"instructions": "Pull the siding first"}, token=self.admin)
        self.assertOk(r)
        self.assertEqual((r.data["name"], r.data["instructions"]), ("Beta Siding", "Pull the siding first"))
        self.assertIn("locations", r.data)
        self.assertEqual(api("GET", "/stations/2").data["instructions"], "Pull the siding first")
        self.assertEqual(api("PATCH", "/stations/2", {"instructions": None}, token=self.admin).data["instructions"], "")

    @h.needs_route("PATCH", "/stations/{id}")
    def test_refusals(self):
        self.assertError(api("PATCH", "/stations/1", {"name": "Renamed"}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/stations/1", {"instructions": 5}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/stations/1", {}, token=self.admin), 422, "invalid")
        self.assertError(api("PATCH", "/stations/999999", {"instructions": "x"}, token=self.admin), 404, "not_found")
        self.assertError(api("PATCH", "/stations/Alpha", {"instructions": "x"}, token=self.admin), 404, "not_found")
        self.assertError(api("PATCH", "/stations/1", {"instructions": "x"}, token=self.operator), 403, "forbidden")
        self.assertError(api("PATCH", "/stations/1", {"instructions": "x"}, token=self.editor), 403, "forbidden")
        self.assertEqual(api("GET", "/stations/1").data["instructions"], "Main yard")
