import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.model_selection import TimeSeriesSplit
import joblib
import os

class LightGBMSignalModel:
    """
    Directional signal generation model using LightGBM.
    Uses TimeSeriesSplit to prevent lookahead bias in financial time series.
    """
    
    def __init__(self, objective='binary', **kwargs):
        self.objective = objective
        self.params = {
            'objective': objective,
            'metric': 'binary_logloss' if objective == 'binary' else 'rmse',
            'boosting_type': 'gbdt',
            'learning_rate': kwargs.get('learning_rate', 0.05),
            'num_leaves': kwargs.get('num_leaves', 31),
            'max_depth': kwargs.get('max_depth', -1),
            'feature_fraction': kwargs.get('feature_fraction', 0.8),
            'bagging_fraction': kwargs.get('bagging_fraction', 0.8),
            'bagging_freq': 5,
            'verbose': -1,
            'random_state': 42
        }
        self.model = None
        self.feature_names = None
    
    def train(self, X: pd.DataFrame, y: pd.Series, n_splits=5):
        """
        Train the LightGBM model utilizing TimeSeriesSplit for CV to find the best early stopping point.
        """
        self.feature_names = X.columns.tolist()
        
        tscv = TimeSeriesSplit(n_splits=n_splits)
        
        best_iteration = None
        best_models = []
        
        print(f"Training LightGBM on {len(X)} samples with {X.shape[1]} features...")
        
        for fold, (train_idx, val_idx) in enumerate(tscv.split(X)):
            X_train, y_train = X.iloc[train_idx], y.iloc[train_idx]
            X_val, y_val = X.iloc[val_idx], y.iloc[val_idx]
            
            train_data = lgb.Dataset(X_train, label=y_train)
            val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
            
            callbacks = [lgb.early_stopping(stopping_rounds=50, verbose=False)]
            
            gbm = lgb.train(
                self.params,
                train_data,
                num_boost_round=1000,
                valid_sets=[train_data, val_data],
                callbacks=callbacks
            )
            
            best_models.append(gbm)
        
        # Choose the model from the last fold as the final representative model for live trading
        # (It has seen the most recent data)
        self.model = best_models[-1]
        print(f"Training complete. Best iteration for final fold: {self.model.best_iteration}")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """
        Generate predictions/probabilities for incoming feature data.
        """
        if self.model is None:
            raise ValueError("Model is not trained yet. Call train() or load() first.")
        
        # Ensure correct column order
        X = X[self.feature_names]
        
        preds = self.model.predict(X, num_iteration=self.model.best_iteration)
        return preds

    def get_feature_importance(self) -> pd.DataFrame:
        """
        Returns a DataFrame of features sorted by importance (split count).
        """
        if self.model is None:
            raise ValueError("Model is not trained yet. Call train() or load() first.")
            
        importance = self.model.feature_importance(importance_type='split')
        df_imp = pd.DataFrame({
            'Feature': self.feature_names,
            'Importance': importance
        }).sort_values(by='Importance', ascending=False).reset_index(drop=True)
        
        return df_imp
        
    def save(self, filepath: str):
        """Saves the model using lightgbm native txt format and joblib for metadata."""
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        self.model.save_model(filepath)
        
        # Save feature names separately
        joblib.dump(self.feature_names, f"{filepath}_features.pkl")
        print(f"Model saved to {filepath}")
        
    def load(self, filepath: str):
        """Loads a saved model."""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Model file not found: {filepath}")
            
        self.model = lgb.Booster(model_file=filepath)
        
        feat_file = f"{filepath}_features.pkl"
        if os.path.exists(feat_file):
            self.feature_names = joblib.load(feat_file)
        else:
            self.feature_names = self.model.feature_name()
        print(f"Model loaded from {filepath}")
