"""
Tests for restocking API endpoints.
"""
import pytest


class TestRestockingEndpoints:
    """Test suite for restocking-related endpoints."""

    def test_get_recommendations_default_budget(self, client):
        """Test getting restock recommendations with the default budget."""
        response = client.get("/api/restocking/recommendations?budget=10000")
        assert response.status_code == 200

        data = response.json()
        assert "budget" in data
        assert "total_cost" in data
        assert "items" in data
        assert isinstance(data["items"], list)
        assert len(data["items"]) > 0
        assert data["total_cost"] <= data["budget"]

        for item in data["items"]:
            assert item["suggested_quantity"] > 0
            assert item["quantity_on_hand"] <= item["reorder_point"]

    def test_get_recommendations_zero_budget(self, client):
        """Test that a zero budget returns no recommendations."""
        response = client.get("/api/restocking/recommendations?budget=0")
        assert response.status_code == 200

        data = response.json()
        assert data["items"] == []
        assert data["total_cost"] == 0

    def test_get_recommendations_negative_budget(self, client):
        """Test that a negative budget is rejected."""
        response = client.get("/api/restocking/recommendations?budget=-5")
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data

    def test_get_recommendations_small_budget_fits_cheapest(self, client):
        """Test that a small budget only includes items that fit (greedy-with-skip)."""
        response = client.get("/api/restocking/recommendations?budget=1500")
        assert response.status_code == 200

        data = response.json()
        assert data["total_cost"] <= 1500

        # SRV-302 has a known cost of $1,450 and should fit within this budget
        skus = [item["sku"] for item in data["items"]]
        assert "SRV-302" in skus

    def test_get_recommendations_estimated_cost_calculation(self, client):
        """Test that estimated_cost matches suggested_quantity * unit_cost."""
        response = client.get("/api/restocking/recommendations?budget=25000")
        data = response.json()

        for item in data["items"]:
            expected_cost = round(item["suggested_quantity"] * item["unit_cost"], 2)
            assert abs(item["estimated_cost"] - expected_cost) < 0.01

    def test_submit_restock_order(self, client):
        """Test submitting a restock order with valid items."""
        payload = {
            "budget": 5000,
            "items": [
                {"sku": "SRV-302", "name": "Test Item A", "quantity": 2, "unit_cost": 725.0, "line_cost": 1450.0},
                {"sku": "TMP-201", "name": "Test Item B", "quantity": 25, "unit_cost": 89.5, "line_cost": 2237.5}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        data = response.json()
        assert data["lead_time_days"] == 14
        assert data["status"] == "Processing"
        assert data["order_number"].startswith("RST-")
        assert abs(data["total_cost"] - 3687.5) < 0.01

        from datetime import datetime
        order_date = datetime.fromisoformat(data["order_date"])
        expected_delivery = datetime.fromisoformat(data["expected_delivery"])
        assert (expected_delivery - order_date).days == 14

    def test_submit_restock_order_empty_items(self, client):
        """Test that submitting an order with no items is rejected."""
        response = client.post("/api/restocking/orders", json={"budget": 1000, "items": []})
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data

    def test_get_submitted_orders_after_submit(self, client):
        """Test that a submitted order appears in the submitted orders list."""
        payload = {
            "budget": 2000,
            "items": [
                {"sku": "SRV-302", "name": "Test Item", "quantity": 2, "unit_cost": 725.0, "line_cost": 1450.0}
            ]
        }
        submit_response = client.post("/api/restocking/orders", json=payload)
        assert submit_response.status_code == 201
        submitted_order_number = submit_response.json()["order_number"]

        list_response = client.get("/api/restocking/orders")
        assert list_response.status_code == 200

        data = list_response.json()
        assert isinstance(data, list)
        order_numbers = [order["order_number"] for order in data]
        assert submitted_order_number in order_numbers
