"""Forecast a fact-table measure per quarter. Owner: Member 2 (Part D, bonus).

Idea: the value of the next quarter depends on the recent quarters (trend and level).
We train on the past and test on the most recent years the model has never seen."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score

# Measures that can be forecast: name shown to the user -> (fact column, aggregation)
MEASURES = {
    "Valeur totale": ("prix_commande", "sum"),
    "Nombre de commandes": ("id_commande", "count"),
    "Quantité totale": ("qte", "sum"),
}
MODELS = {
    "Régression linéaire": lambda: LinearRegression(),
    "Random Forest": lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=0),
}
FEATURES = ["t", "trimestre", "lag1", "lag2", "lag3", "moyenne_3"]


def quarterly_series(orders: pd.DataFrame, measure: str) -> pd.DataFrame:
    """One row per quarter, with the value and the features the model learns from."""
    column, agg = MEASURES[measure]
    s = (orders.groupby(["annee", "trimestre"])[column].agg(agg)
               .reset_index().rename(columns={column: "valeur"}))
    s["periode"] = s["annee"].astype(str) + "-T" + s["trimestre"].astype(str)
    s["t"] = range(len(s))                      # time index: captures the trend
    for k in (1, 2, 3):                          # the 3 previous quarters
        s[f"lag{k}"] = s["valeur"].shift(k)
    s["moyenne_3"] = s["valeur"].shift(1).rolling(3).mean()
    return s.dropna().reset_index(drop=True)


def train(orders: pd.DataFrame, measure: str, model_name: str = "Régression linéaire",
          test_from: int = 2004) -> dict:
    """Train on quarters before `test_from`, test on the rest, forecast the next quarter."""
    s = quarterly_series(orders, measure)
    is_test = s["annee"] >= test_from
    if is_test.sum() < 2 or (~is_test).sum() < 8:
        raise ValueError("Pas assez de trimestres pour entraîner et tester le modèle.")

    model = MODELS[model_name]()
    model.fit(s.loc[~is_test, FEATURES], s.loc[~is_test, "valeur"])
    s["prevision"] = np.where(is_test, model.predict(s[FEATURES]), np.nan)

    y_true, y_pred = s.loc[is_test, "valeur"], s.loc[is_test, "prevision"]
    naive = s.loc[is_test, "lag1"]               # baseline: "same as last quarter"
    metrics = {
        "R2": r2_score(y_true, y_pred),
        "MAE": mean_absolute_error(y_true, y_pred),
        "MAPE": mean_absolute_percentage_error(y_true, y_pred),
        "MAPE_naif": mean_absolute_percentage_error(y_true, naive),
        "n_train": int((~is_test).sum()),
        "n_test": int(is_test.sum()),
    }

    # Next quarter, built from the last known quarters
    last = s.iloc[-1]
    next_year, next_q = (last["annee"] + 1, 1) if last["trimestre"] == 4 else (last["annee"], last["trimestre"] + 1)
    next_row = pd.DataFrame([{
        "t": last["t"] + 1, "trimestre": next_q,
        "lag1": last["valeur"], "lag2": last["lag1"], "lag3": last["lag2"],
        "moyenne_3": np.mean([last["valeur"], last["lag1"], last["lag2"]]),
    }])[FEATURES]
    forecast = {"periode": f"{int(next_year)}-T{int(next_q)}", "valeur": float(model.predict(next_row)[0])}

    return {"series": s, "metrics": metrics, "forecast": forecast, "model": model}