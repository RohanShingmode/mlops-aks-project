"""
Train iris classifier and log everything to MLflow.
Run: python model/train.py
"""

import os
import joblib
import mlflow
import mlflow.sklearn
import numpy as np
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

# MLflow tracking URI — use local folder or set MLFLOW_TRACKING_URI env var
MLFLOW_URI = os.getenv("MLFLOW_TRACKING_URI", "mlruns")
mlflow.set_tracking_uri(MLFLOW_URI)
mlflow.set_experiment("iris-classifier")

MODEL_OUTPUT = "model/iris_model.joblib"


def train():
    iris = load_iris()
    X, y = iris.data, iris.target

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    # Hyperparameters
    params = {
        "n_estimators": int(os.getenv("N_ESTIMATORS", 100)),
        "max_depth": int(os.getenv("MAX_DEPTH", 5)),
        "random_state": 42,
    }

    with mlflow.start_run():
        # Log params
        mlflow.log_params(params)

        # Train
        clf = RandomForestClassifier(**params)
        clf.fit(X_train, y_train)

        # Evaluate
        y_pred = clf.predict(X_test)
        acc = accuracy_score(y_test, y_pred)
        report = classification_report(y_test, y_pred, output_dict=True)

        # Log metrics
        mlflow.log_metric("accuracy", acc)
        mlflow.log_metric("precision_macro", report["macro avg"]["precision"])
        mlflow.log_metric("recall_macro", report["macro avg"]["recall"])
        mlflow.log_metric("f1_macro", report["macro avg"]["f1-score"])

        # Log model to registry
        mlflow.sklearn.log_model(
            clf,
            artifact_path="model",
            registered_model_name="iris-classifier",
        )

        # Also save locally for Docker
        os.makedirs("model", exist_ok=True)
        joblib.dump(clf, MODEL_OUTPUT)
        mlflow.log_artifact(MODEL_OUTPUT)

        print(f"✅ Training complete. Accuracy: {acc:.4f}")
        print(f"   Model saved to: {MODEL_OUTPUT}")
        print(f"   MLflow run ID: {mlflow.active_run().info.run_id}")

    return clf


if __name__ == "__main__":
    train()
