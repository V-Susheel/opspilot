"""Day 6 tests: the ML code, trained on small in-memory data. No MLflow, no Azure, a few seconds."""
import mlmodels
import simulate
import train_anomaly
import train_triage


def test_simulated_data_is_the_same_every_run():
    assert simulate.simulate_tickets()[:5] == simulate.simulate_tickets()[:5]
    assert simulate.simulate_metrics(days=2)[:5] == simulate.simulate_metrics(days=2)[:5]


def test_triage_model_beats_its_quality_bar():
    rows = simulate.simulate_tickets()
    model, result = train_triage.train([r["text"] for r in rows], [r["category"] for r in rows])
    assert result["metrics"]["test_macro_f1"] >= train_triage.MIN_TEST_MACRO_F1
    assert set(model.classes_) == set(mlmodels.TEAMS)   # every category has an owning team


def test_anomaly_model_finds_the_incidents():
    nodes = train_anomaly.group_by_node(simulate.simulate_metrics())
    _, metrics = train_anomaly.train(nodes=nodes)
    assert metrics["incident_recall"] >= train_anomaly.MIN_INCIDENT_RECALL
    assert metrics["precision"] >= train_anomaly.MIN_PRECISION


def test_quality_gate_fails_when_any_metric_is_below_its_minimum():
    import tracking
    assert tracking.gate("demo", [("a", 0.9, 0.8), ("b", 0.7, 0.6)]) is True
    assert tracking.gate("demo", [("a", 0.9, 0.8), ("b", 0.5, 0.6)]) is False
