import pandas as pd
import numpy as np
import joblib
import os
import sys
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.utils import resample
from sklearn.metrics import classification_report, accuracy_score, confusion_matrix

# --- ALGORITHMS ---
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
try:
    from xgboost import XGBClassifier
except ImportError:
    print("Error: XGBoost not installed.")
    sys.exit()

# --- CONFIGURATION ---
DATASET_FILE = "final_dataset.csv"
MODELS_DIR = "models"
TARGET_COUNT = 5000 

if not os.path.exists(MODELS_DIR): os.makedirs(MODELS_DIR)

print("--- LOADING DATASET ---")
df = pd.read_csv(DATASET_FILE)

# 1. CLEANUP
df.replace([np.inf, -np.inf], np.nan, inplace=True)
df.dropna(inplace=True)

# 2. ENCODE LABELS
le = LabelEncoder()
df['Label_Encoded'] = le.fit_transform(df['Attack_Type'])
joblib.dump(le, os.path.join(MODELS_DIR, "label_encoder.pkl"))
print(f"Classes: {list(le.classes_)}")

# 3. SPLIT RAW DATA (CRITICAL STEP: Split BEFORE Upsampling)
# This prevents "Data Leakage" where test data is a duplicate of training data
X = df.drop(columns=['Label', 'Attack_Type', 'Label_Encoded'])
y = df['Label_Encoded']
X_train_raw, X_test, y_train_raw, y_test = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)

print(f"\n--- SPLIT COMPLETE ---")
print(f"Training Samples (Raw): {len(X_train_raw)}")
print(f"Testing Samples (Pure): {len(X_test)}")

# 4. BALANCE ONLY THE TRAINING DATA
print(f"\n--- BALANCING TRAINING DATA (Target: {TARGET_COUNT}) ---")
train_df = pd.concat([X_train_raw, y_train_raw], axis=1)
dfs_balanced = []

for class_code in train_df['Label_Encoded'].unique():
    df_class = train_df[train_df['Label_Encoded'] == class_code]
    
    if len(df_class) > TARGET_COUNT:
        # Downsample majority
        df_resampled = resample(df_class, replace=False, n_samples=TARGET_COUNT, random_state=42)
    else:
        # Upsample minority
        df_resampled = resample(df_class, replace=True, n_samples=TARGET_COUNT, random_state=42)
    dfs_balanced.append(df_resampled)

train_balanced = pd.concat(dfs_balanced)
X_train = train_balanced.drop(columns=['Label_Encoded'])
y_train = train_balanced['Label_Encoded']

print(f"Balanced Training Size: {len(X_train)} ({TARGET_COUNT} per class)")

# --- TRAINING LOOP ---
models = {
    "RandomForest": RandomForestClassifier(n_estimators=100, random_state=42),
    "DecisionTree": DecisionTreeClassifier(random_state=42),
    "XGBoost": XGBClassifier(use_label_encoder=False, eval_metric='mlogloss', random_state=42),
    "KNN": KNeighborsClassifier(n_neighbors=5)
}

results = {}

print("\n--- STARTING TRAINING & VALIDATION ---")

for name, model in models.items():
    print(f"\n🔵 MODEL: {name}")
    
    # A. Train
    model.fit(X_train, y_train)
    
    # B. Predict on PURE Test Set
    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test) # Get confidence scores
    
    # C. Calculate Metrics
    acc = accuracy_score(y_test, y_pred)
    avg_confidence = np.mean(np.max(y_prob, axis=1)) # Average confidence of predictions
    
    results[name] = acc
    
    print(f" -> Accuracy on Pure Test Set: {acc:.4f}")
    print(f" -> Avg. Prediction Confidence: {avg_confidence:.4f}")
    
    # ADDED: Full Classification Report
    print(" -> Detailed Report:")
    print(classification_report(y_test, y_pred, target_names=le.classes_))
    
    # D. Cross Validation (Double Check)
    # Checks if the model is stable across different chunks of data
    cv_scores = cross_val_score(model, X_train, y_train, cv=3)
    print(f" -> Validation Stability: {cv_scores.mean():.4f} (+/- {cv_scores.std() * 2:.4f})")

    # Save
    save_path = os.path.join(MODELS_DIR, f"{name.lower()}_model.pkl")
    joblib.dump(model, save_path)

print("\n--- FINAL VERDICT ---")
best_model = max(results, key=results.get)
print(f"🏆 Winner: {best_model}")
print(f"   Accuracy: {results[best_model]:.4f}")
print("   (This is a REAL performance score, not a synthetic one)")