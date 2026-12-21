from datetime import date
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score

from features import member_year_table

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "cost_model.joblib"
TRAIN_YEARS = range(2015, 2020)


def make_model():
    return HistGradientBoostingRegressor(loss="poisson", max_iter=300, learning_rate=0.05, random_state=42)


def main():
    df = member_year_table(TRAIN_YEARS)
    features = [c for c in df.columns if c not in ("patient", "year", "cost_next")]

    backtest_train, backtest_test = df[df.year < 2019], df[df.year == 2019]
    check = make_model().fit(backtest_train[features], backtest_train.cost_next)
    pred = check.predict(backtest_test[features])
    mae = mean_absolute_error(backtest_test.cost_next, pred)
    r2 = r2_score(backtest_test.cost_next, pred)

    model = make_model().fit(df[features], df.cost_next)
    train_pred = model.predict(df[features])

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({
        "model": model,
        "features": features,
        "high_risk_threshold": float(np.quantile(train_pred, 0.9)),
        "backtest": {"mae": round(mae, 2), "r2": round(r2, 3), "test_year": 2019},
        "trained_on": f"{min(TRAIN_YEARS)}-{max(TRAIN_YEARS)}",
        "version": date.today().isoformat(),
    }, MODEL_PATH)
    print(f"backtest MAE ${mae:,.0f}  R2 {r2:.3f}")
    print(f"saved {MODEL_PATH}")


if __name__ == "__main__":
    main()
