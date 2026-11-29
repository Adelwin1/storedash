from app.services.pricing import (
    calculate_pricing,
    estimate_driver_market_cost,
)


def test_customer_procured_order_has_no_service_fee():
    result = calculate_pricing(
        goods_total=0,
        distance_km=6.28,
        duration_minutes=15.7,
        supplier_count=1,
        total_load_units=160.28,
        total_weight_kg=537.0,
        total_volume_l=691.8,
        total_handling_score=0.0,
        total_fragility_score=0.0,
        item_count=25,
    )

    assert result["service_fee"] == 0.0


def test_heavier_commercial_load_costs_more_on_same_route():
    lighter = estimate_driver_market_cost(
        distance_km=6.28,
        duration_minutes=15.7,
        supplier_count=1,
        total_load_units=80.0,
        total_weight_kg=252.0,
        total_volume_l=375.0,
        total_handling_score=0.0,
        total_fragility_score=0.0,
    )

    heavier = estimate_driver_market_cost(
        distance_km=6.28,
        duration_minutes=15.7,
        supplier_count=1,
        total_load_units=160.28,
        total_weight_kg=537.0,
        total_volume_l=691.8,
        total_handling_score=0.0,
        total_fragility_score=0.0,
    )

    assert heavier > lighter
    assert heavier - lighter >= 8.0


def test_537kg_launch_case_prices_as_freight_not_parcel():
    result = calculate_pricing(
        goods_total=0,
        distance_km=6.28,
        duration_minutes=15.7,
        supplier_count=1,
        total_load_units=160.28,
        total_weight_kg=537.0,
        total_volume_l=691.8,
        total_handling_score=0.0,
        total_fragility_score=0.0,
        item_count=25,
    )

    assert 70.0 <= result["delivery_fee"] <= 90.0
    assert 50.0 <= result["driver_target"] <= 70.0
    assert result["driver_target"] <= result["delivery_fee"] * 0.75


def test_small_load_stays_materially_below_heavy_load():
    small = calculate_pricing(
        goods_total=0,
        distance_km=6.28,
        duration_minutes=15.7,
        supplier_count=1,
        total_load_units=15.0,
        total_weight_kg=50.0,
        total_volume_l=100.0,
        total_handling_score=0.0,
        total_fragility_score=0.0,
        item_count=3,
    )

    heavy = calculate_pricing(
        goods_total=0,
        distance_km=6.28,
        duration_minutes=15.7,
        supplier_count=1,
        total_load_units=160.28,
        total_weight_kg=537.0,
        total_volume_l=691.8,
        total_handling_score=0.0,
        total_fragility_score=0.0,
        item_count=25,
    )

    assert small["delivery_fee"] < heavy["delivery_fee"]
    assert small["delivery_fee"] <= 45.0
